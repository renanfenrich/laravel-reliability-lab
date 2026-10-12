#!/usr/bin/env python3
"""Confirm the next lower observed passing rate after a failed sustained G5 run."""
from labclient import *
import importlib.util,sys
spec=importlib.util.spec_from_file_location('g3',ROOT/'scripts/g3-load.py');g3=importlib.util.module_from_spec(spec);spec.loader.exec_module(g3)
def main(previous_path):
 previous_path=Path(previous_path).resolve();assert previous_path.is_relative_to(ROOT/'evidence/g5')
 previous=json.loads(previous_path.read_text());assert previous['goal']=='g5' and previous['confirmation_passed'] is False
 lower=[s['offered_rate_rps'] for s in previous['steps'] if not s['saturation_observed'] and not s['generator_limited'] and s['offered_rate_rps']<previous['confirmation']['offered_rate_rps']]
 assert lower,'No lower passing rate observed';rps=max(lower)
 folder=ROOT/'evidence/g5'/('lower-confirmation-'+time.strftime('%Y%m%dT%H%M%SZ',time.gmtime()));folder.mkdir()
 def write(name,data):(folder/name).write_text(json.dumps(data,indent=2)+'\n')
 result={'source_sha':sha(),'start':utc(),'previous_result':str(previous_path.relative_to(ROOT)),'rate':rps,'pods_before':g3.pods(),'note':'Retain failed sustained higher-rate run. Reuse identical generator/resource configuration; lower rate chosen from observed passing steps. No capacity ceiling or monthly SLO claim.'}
 write('progress.json',result)
 try:
  deadline=time.monotonic()+300
  while True:
   result['drained_cohorts']=[g3.cohort(s['prefix']) for s in previous['steps']+[previous['confirmation']]]
   result['notification_depth_before']=g3.notification_depth()
   if all(c['unfinished']==0 for c in result['drained_cohorts']) and all(v==0 for v in result['notification_depth_before'].values()):break
   assert time.monotonic()<deadline,'Prior business/notification state did not drain within 300 seconds'
   time.sleep(3)
  print(utc(),'LOWER CONFIRM',rps,'requests/s x600 seconds',flush=True)
  with forward('gateway',8080) as base,forward('prometheus',9090) as prom:
   c=g3.g2.rate(base,rps,600);write('confirmation.json',c);result['confirmation']={k:v for k,v in c.items() if k!='samples'}
   result['confirmation_passed']=not c['saturation_observed'] and not c['generator_limited'] and c['both_replicas_used']
   expressions={'exporter_up':'up{job="lab-exporter"}','exporter_scrape_timestamp':'timestamp(up{job="lab-exporter"})','exporter_scrape_seconds':'scrape_duration_seconds{job="lab-exporter"}','report_query_seconds':'lab_report_query_seconds','report_snapshot_age':'time()-lab_report_snapshot_seconds','telemetry_alert':'ALERTS{alertname="TelemetryUnavailable"}','notifications':'lab_queue_notifications','reports':'lab_reports','cpu':'sum by(pod,container)(rate(container_cpu_usage_seconds_total{namespace="lab",container!=""}[1m]))','memory':'sum by(pod,container)(container_memory_working_set_bytes{namespace="lab",container!=""})'}
   result['resource_history']={name:g3.g2.promquery(prom,expr,c['start_epoch'],c['end_epoch'],step=5) for name,expr in expressions.items()}
   result['telemetry_summary']=g3.telemetry_summary(result['resource_history'],c['start_epoch'],c['end_epoch'])
   result['missing_resource_history']=[name for name,values in result['resource_history'].items() if not values and name!='telemetry_alert']
  result['notification_depth_after']=g3.notification_depth();result['pods_after']=g3.pods();result['end']=utc();write('result.json',result)
  assert not result['missing_resource_history'],'Missing diagnostics; retained failure'
  assert result['confirmation_passed'],'Lower confirmation failed; retained evidence'
  t=result['telemetry_summary']
  assert t['observed_evaluation_points']>0 and t['down_evaluation_points']==0 and t['max_observed_scrape_age_seconds']<=10,'Missing/down/stale passing-rate telemetry; retained failure'
 finally:
  result['end']=utc();write('progress.json',result)
 print('EXECUTED:',folder.relative_to(ROOT),flush=True)
if __name__=='__main__':main(sys.argv[1])
