#!/usr/bin/env python3
"""Synthetic expression-DAG throughput/space benchmark, not a real Lean proof."""
import argparse,json,resource,tempfile,time
from pathlib import Path
import export_graph as eg
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--nodes',type=int,default=1_000_000);a=p.parse_args()
 if not 10<=a.nodes<=10_000_000:p.error('nodes must be 10..10000000')
 with tempfile.TemporaryDirectory() as tmp:
  src=Path(tmp)/'input.ndjson'
  with src.open('w') as f:
   for row in [{'meta':{'format':{'version':'3.1.0'}}},{'in':1,'str':{'pre':0,'str':'Ax'}},{'in':2,'str':{'pre':0,'str':'Target'}},{'ie':0,'sort':0},{'axiom':{'name':1,'type':0,'levelParams':[]}}, {'ie':1,'const':{'name':1,'us':[]}}]:
    f.write(json.dumps(row,separators=(',',':'))+'\n')
   for i in range(2,a.nodes):f.write(f'{{"app":{{"fn":{i-1},"arg":1}},"ie":{i}}}\n')
   f.write(json.dumps({'thm':{'name':2,'type':0,'value':a.nodes-1,'all':[2],'levelParams':[]}},separators=(',',':'))+'\n')
  st=time.monotonic();idx=Path(tmp)/'index';r=eg.build_index(src,idx);index_s=time.monotonic()-st
  q=eg.Index(idx);st=time.monotonic()
  try:result=q.walk([q.find('Target')],summary=True)
  finally:q.close()
  closure_s=time.monotonic()-st
  assert result['expression_nodes_visited']==a.nodes and result['axioms_encountered']==['Ax'] and result['declaration_count']==2
  print(json.dumps({'synthetic':True,'expression_nodes':a.nodes,'source_bytes':src.stat().st_size,
   'expression_index_bytes':idx.joinpath('expr.bin').stat().st_size,'sqlite_bytes':idx.joinpath('index.sqlite').stat().st_size,
   'index_seconds':round(index_s,3),'closure_seconds':round(closure_s,3),'peak_RSS_KiB_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
   'verified_reachability':True},indent=2))
if __name__=='__main__':main()
