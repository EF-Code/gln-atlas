#!/usr/bin/env python3
"""Query the offline scope-aware source index; no Lean build or network needed."""
import argparse,collections,gzip,json
from pathlib import Path

def load(path):
 with gzip.open(path,'rt',encoding='utf-8') as f:return json.load(f)
def lookup(d):
 counts=collections.Counter(x['name'] for x in d['declarations'])
 return {x['name']:x for x in d['declarations'] if counts[x['name']]==1}
def neighborhood(index,name,depth,limit):
 if name not in index:raise KeyError(name)
 seen={name:0};q=collections.deque([name]);edges=[];truncated=False
 while q:
  a=q.popleft()
  if seen[a]>=depth:continue
  for edge in index[a]['reference_candidates']:
   b=edge['target']
   if b not in index:continue
   if b not in seen:
    if len(seen)>=limit:truncated=True;continue
    seen[b]=seen[a]+1;q.append(b)
   edges.append({'source':a,**edge})
 return {'root':name,'max_depth':depth,'node_limit':limit,'truncated':truncated,
         'nodes':[{'name':n,'depth':dist,'kind':index[n]['kind'],'url':index[n]['url']} for n,dist in seen.items()],
         'edges':edges,'scope':'lexical source-reference candidates only'}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--index',type=Path,default=Path(__file__).resolve().parent/'generated/challenge-index.json.gz');sub=p.add_subparsers(dest='command',required=True)
 q=sub.add_parser('search');q.add_argument('query');q.add_argument('--limit',type=int,default=30)
 q=sub.add_parser('show');q.add_argument('name')
 q=sub.add_parser('neighborhood');q.add_argument('name');q.add_argument('--depth',type=int,default=2);q.add_argument('--limit',type=int,default=100)
 a=p.parse_args()
 d=load(a.index);i=lookup(d)
 if a.command=='search':
  if not 1<=a.limit<=1000:p.error('--limit must be 1..1000')
  matches=[v for k,v in i.items() if a.query.casefold() in k.casefold()]
  out=[{k:x[k] for k in ('name','kind','url')} for x in matches[:a.limit]]
 elif a.command=='show':
  if a.name not in i:p.error('declaration not found or ambiguous')
  out=i[a.name]
 else:
  if not (0<=a.depth<=20 and 1<=a.limit<=10000):p.error('--depth 0..20; --limit 1..10000')
  try:out=neighborhood(i,a.name,a.depth,a.limit)
  except KeyError:p.error('declaration not found or ambiguous')
 print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
