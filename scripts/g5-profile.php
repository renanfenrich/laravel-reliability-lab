<?php
// Execute on the dedicated API pod: php /dev/stdin <snapshot-UTC> <source-SHA>.
require '/app/vendor/autoload.php';
$app=require '/app/bootstrap/app.php'; $app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
if(isset($argv[3])) require $argv[3]; // Optional trusted baseline class copied from merged Git source.
Illuminate\Support\Carbon::setTestNow(Illuminate\Support\Carbon::parse($argv[1]));
$db=Illuminate\Support\Facades\DB::class;
$rows=$db::table('reports')->count(); $runs=[]; $queries=[];
$db::listen(function($q) use (&$queries) { $queries[]=['sql'=>$q->sql,'bindings'=>$q->bindings,'milliseconds'=>$q->time]; });
for($i=0;$i<10;$i++) {
 $queries=[]; $start=microtime(true); $text=App\Services\Metrics::render();
 $reportQueries=array_values(array_filter($queries,fn($q)=>preg_match('/\breports\b/',$q['sql']) && !str_contains($q['sql'],'pg_stat_activity')));
 $runs[]=['duration_seconds'=>microtime(true)-$start,'sql_count'=>count($queries),'reports_sql_count'=>count($reportQueries),'sql_milliseconds'=>array_sum(array_column($queries,'milliseconds')),'output_bytes'=>strlen($text)];
}
$q=$reportQueries[0]; $plan=$db::select('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) '.$q['sql'],$q['bindings']);
$metrics=array_values(array_filter(explode("\n",$text),fn($line)=>preg_match('/^lab_(reports|overdue_reports|processing_cohort_total|processing_cohort_met)\{/',$line))); sort($metrics);
echo json_encode(['utc'=>gmdate('c'),'snapshot'=>$argv[1],'source_sha'=>$argv[2],'reports'=>$rows,'runs'=>$runs,'report_metric_lines'=>$metrics,'report_query_plan'=>$plan],JSON_PRETTY_PRINT)."\n";
