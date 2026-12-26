<?php
namespace Tests\Feature;
use App\Services\Metrics;
use Illuminate\Foundation\Testing\DatabaseMigrations;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;
use Tests\TestCase;
class MetricsTest extends TestCase {
    use DatabaseMigrations;
    private const WINDOWS=['5m'=>300,'30m'=>1800,'1h'=>3600,'2h'=>7200,'6h'=>21600,'1d'=>86400,'3d'=>259200,'30d'=>2592000];
    private function row(string $traffic,string $state,$deadline,$completed=null): string {
        $id=(string)Str::uuid();
        DB::table('reports')->insert(['id'=>$id,'idempotency_key'=>$id,'request_id'=>$id,'payload_hash'=>str_repeat('0',64),'payload'=>'{"subject":"synthetic-metrics"}',
            'traffic'=>$traffic,'state'=>$state,'dispatch_after'=>now(),'available_at'=>now(),'accepted_at'=>$deadline->copy()->subMinute(),
            'deadline_at'=>$deadline->format('Y-m-d H:i:s.uP'),'completed_at'=>$completed?->format('Y-m-d H:i:s.uP')]);
        return $id;
    }
    private function values(): array {
        $values=[]; foreach(explode("\n",Metrics::render()) as $line) if($line!=='' && $line[0]!=='#') {
            [$series,$value]=explode(' ',$line,2); $values[$series]=(float)$value;
        }
        return $values;
    }
    public function test_failed_report_query_returns_failed_scrape_without_a_fresh_heartbeat(): void {
        DB::connection()->beforeExecuting(function($sql) {
            if(str_starts_with($sql,'WITH snapshot AS')) throw new \RuntimeException('synthetic report snapshot unavailable');
        });
        $this->get('/api/metrics')->assertStatus(500)->assertDontSee('lab_telemetry_heartbeat_seconds')->assertDontSee('lab_reports{');
    }
    public function test_empty_snapshot_exports_zero_populations_with_one_report_query(): void {
        $queries=[]; DB::listen(function($q) use (&$queries) { if(preg_match('/\breports\b/',$q->sql) && !str_contains($q->sql,'pg_stat_activity')) $queries[]=$q->sql; });
        $values=$this->values();
        $this->assertCount(1,$queries);
        foreach(['normal','load','fault'] as $traffic) {
            foreach(['pending','processing','completed','failed'] as $state) $this->assertSame(0.0,$values['lab_reports{traffic="'.$traffic.'",state="'.$state.'"}']);
            $this->assertSame(0.0,$values['lab_overdue_reports{traffic="'.$traffic.'"}']);
            foreach(self::WINDOWS as $window=>$seconds) foreach(['total','met'] as $kind) $this->assertSame(0.0,$values['lab_processing_cohort_'.$kind.'{traffic="'.$traffic.'",window="'.$window.'"}']);
        }
        $this->assertGreaterThan(0,$values['lab_report_snapshot_seconds']);
        $this->assertGreaterThanOrEqual(0,$values['lab_report_query_seconds']);
    }
    public function test_snapshot_cohorts_preserve_all_windows_exact_boundaries_and_late_misses(): void {
        $this->travelTo(\Illuminate\Support\Carbon::parse('2026-10-12T01:00:00.123456Z'));
        try {
            foreach(['normal','load','fault'] as $traffic) {
                // Closed upper boundary; future microsecond is excluded. Failed and unfinished are misses.
                $this->row($traffic,'completed',now(),now());
                $this->row($traffic,'completed',now(),now()->addMicrosecond());
                $this->row($traffic,'pending',now());
                $this->row($traffic,'failed',now());
                $this->row($traffic,'processing',now()->addMicrosecond());
                foreach(self::WINDOWS as $seconds) {
                    $edge=now()->subSeconds($seconds);
                    $this->row($traffic,'completed',$edge,$edge);
                    $inside=$edge->copy()->addMicrosecond();
                    $this->row($traffic,'completed',$inside,$inside);
                }
            }
            $values=$this->values(); $expected=4; $met=1;
            foreach(self::WINDOWS as $window=>$seconds) {
                // The current lower-edge contributes only its +1us row; all shorter-window edges contribute both.
                foreach(['normal','load','fault'] as $traffic) {
                    $this->assertSame((float)($expected+1),$values['lab_processing_cohort_total{traffic="'.$traffic.'",window="'.$window.'"}']);
                    $this->assertSame((float)($met+1),$values['lab_processing_cohort_met{traffic="'.$traffic.'",window="'.$window.'"}']);
                    $this->assertSame(1.0,$values['lab_overdue_reports{traffic="'.$traffic.'"}']);
                    $this->assertSame(1.0,$values['lab_reports{traffic="'.$traffic.'",state="processing"}']);
                }
                $expected+=2; $met+=2;
            }
            // A late completion remains a miss; future work enters the denominator when due.
            DB::table('reports')->where('state','pending')->update(['state'=>'completed','completed_at'=>now()->addMicrosecond()->format('Y-m-d H:i:s.uP')]);
            $later=$this->values();
            foreach(['normal','load','fault'] as $traffic) $this->assertSame($values['lab_processing_cohort_met{traffic="'.$traffic.'",window="5m"}'],$later['lab_processing_cohort_met{traffic="'.$traffic.'",window="5m"}']);
            $this->travel(1)->microseconds();
            // At +1us one future deadline enters and the +1us lower-edge row leaves.
            $due=$this->values();
            foreach(['normal','load','fault'] as $traffic) {
                $this->assertSame(5.0,$due['lab_processing_cohort_total{traffic="'.$traffic.'",window="5m"}']);
                $this->assertSame(1.0,$due['lab_processing_cohort_met{traffic="'.$traffic.'",window="5m"}']);
                $this->assertSame(1.0,$due['lab_overdue_reports{traffic="'.$traffic.'"}']);
            }
        } finally { $this->travelBack(); }
    }
}
