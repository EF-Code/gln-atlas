#!/usr/bin/env python3
"""Disk-backed, syntactic dependency inspection of Lean NDJSON exports (3.0/3.1).

Not a kernel or proof checker. No Lean source is executed. The expression
store is fixed-width; transitive closure uses disk-backed visited bits and
an explicit DFS stack rather than recursive expansion of shared terms.
"""
import argparse, collections, functools, gzip, hashlib, json, mmap, os, sqlite3, struct, sys, tempfile
from pathlib import Path

REC=struct.Struct('<BQQQ')
LEAF,CONST,APP,BINDER,LET,PROJ,MDATA=range(7)
FORMAT={'3.0.0','3.1.0'}
DB_SCHEMA='''
CREATE TABLE names(id INTEGER PRIMARY KEY, parent INTEGER, kind INTEGER, part TEXT);
CREATE TABLE declarations(id INTEGER PRIMARY KEY, display TEXT NOT NULL, kind TEXT NOT NULL, roots TEXT NOT NULL, metadata_refs TEXT NOT NULL);
CREATE INDEX declaration_display ON declarations(display);
CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
'''

def no_duplicates(pairs):
 d={}
 for k,v in pairs:
  if k in d:raise ValueError(f'duplicate JSON key {k}')
  d[k]=v
 return d

def require(x,msg):
 if not x:raise ValueError(msg)
def integer(x,upper=None):
 require(type(x) is int and 0<=x and (upper is None or x<upper),'invalid reference/index')
 return x
def read_lines(path):
 return gzip.open(path,'rb') if str(path).endswith('.gz') else open(path,'rb')
def pretty_component(kind,p):
 if kind==1:return p
 if p and all(c.isalnum() or c in "_'?!′" or ord(c)>=128 for c in p) and not p[0].isdigit():return p
 return '«'+p+'»'

def build_index(source,destination,expected_sha256=None):
 destination=Path(destination)
 require(not destination.exists(),'index destination already exists')
 destination.mkdir(parents=True)
 db=sqlite3.connect(destination/'index.sqlite')
 db.executescript(DB_SCHEMA)
 db.execute('INSERT INTO names VALUES(0,0,0,?)',('',))
 db.execute('PRAGMA cache_size=-8192')
 @functools.lru_cache(maxsize=65536)
 def display(n):
  parts=[];cur=n
  while cur:
   row=db.execute('SELECT parent,kind,part FROM names WHERE id=?',(cur,)).fetchone()
   require(row is not None,'missing name')
   cur,k,p=row;parts.append(pretty_component(k,p))
  return '.'.join(reversed(parts))
 ne=0;nn=1;nl=1;nd=0;line_count=0;h=hashlib.sha256();meta=None
 def nameid(n):return integer(n,nn)
 def exprid(n):return integer(n,ne)
 def levelid(n):return integer(n,nl)
 def add_decl(d,kind,group=None):
  nonlocal nd
  n=nameid(d['name']);require(n!=0,'anonymous declaration')
  roots=[exprid(d['type'])]
  for lev in d.get('levelParams',[]):nameid(lev)
  if kind in ('def','thm','opaque'):roots.append(exprid(d['value']))
  refs=[]
  if kind=='inductive' and group is not None:refs.extend(group)
  if kind=='constructor':refs.append(nameid(d['induct']));refs.extend(group or [])
  if kind=='recursor':
   refs.extend(group or [])
   for rule in d['rules']:
    refs.append(nameid(rule['ctor']));roots.append(exprid(rule['rhs']))
  # 'all' captures atomic mutual declaration membership; ctors are metadata.
  for key in ('all','ctors'):
   refs.extend(nameid(x) for x in d.get(key,[]))
  refs=sorted(set(refs)-{n})
  db.execute('INSERT INTO declarations VALUES(?,?,?,?,?)',(n,display(n),kind,json.dumps(roots,separators=(',',':')),json.dumps(refs,separators=(',',':'))))
  nd+=1
 try:
  with read_lines(source) as f,(destination/'expr.bin').open('wb') as out:
   for raw in f:
    line_count+=1;h.update(raw)
    try:
     r=json.loads(raw,object_pairs_hook=no_duplicates)
     require(isinstance(r,dict),'expected object')
     if line_count==1:
      require(set(r)=={'meta'},'metadata missing');meta=r['meta']
      require(meta['format']['version'] in FORMAT,'unsupported export format');continue
     if 'in' in r:
      require(integer(r['in'])==nn,'name IDs must be consecutive')
      if set(r)=={'in','str'}:v=r['str'];pre=nameid(v['pre']);part=v['str'];require(isinstance(part,str),'bad name part');kind=0
      elif set(r)=={'in','num'}:v=r['num'];pre=nameid(v['pre']);part=str(integer(v['i']));kind=1
      else:raise ValueError('unknown name tag')
      db.execute('INSERT INTO names VALUES(?,?,?,?)',(nn,pre,kind,part));nn+=1
     elif 'il' in r:
      require(integer(r['il'])==nl,'level IDs must be consecutive')
      ks=set(r)-{'il'};require(len(ks)==1,'malformed level')
      k=next(iter(ks));v=r[k]
      if k=='succ':levelid(v)
      elif k in ('max','imax'):require(len(v)==2,'bad level pair');[levelid(x) for x in v]
      elif k=='param':nameid(v)
      else:raise ValueError('unknown level tag')
      nl+=1
     elif 'ie' in r:
      require(integer(r['ie'])==ne,'expression IDs must be consecutive')
      ks=set(r)-{'ie'};require(len(ks)==1,'malformed expression')
      k=next(iter(ks));v=r[k]
      if k=='const':
       n=nameid(v['name']);[levelid(x) for x in v['us']];rec=(CONST,n,0,0)
      elif k=='proj':rec=(PROJ,nameid(v['typeName']),exprid(v['struct']),0);integer(v['idx'])
      elif k=='app':rec=(APP,exprid(v['fn']),exprid(v['arg']),0)
      elif k in ('lam','forallE'):nameid(v['name']);rec=(BINDER,exprid(v['type']),exprid(v['body']),0)
      elif k=='letE':nameid(v['name']);rec=(LET,exprid(v['type']),exprid(v['value']),exprid(v['body']))
      elif k=='mdata':rec=(MDATA,exprid(v['expr']),0,0)
      elif k in ('sort','bvar','natVal','strVal'):
       if k=='sort':levelid(v)
       elif k=='bvar':integer(v)
       elif k=='natVal':require(isinstance(v,str) and v.isdecimal(),'bad nat literal')
       else:require(isinstance(v,str),'bad str literal')
       rec=(LEAF,0,0,0)
      else:raise ValueError(f'unknown expression tag {k}')
      out.write(REC.pack(*rec));ne+=1
     else:
      require(len(r)==1,'malformed declaration')
      k,v=next(iter(r.items()))
      if k in ('axiom','def','thm','opaque','quot'):
       for d in v if isinstance(v,list) else [v]:add_decl(d,k)
      elif k=='inductive':
       if set(v)=={'types','ctors','recs'}:types,ctors,recs=v['types'],v['ctors'],v['recs']
       elif set(v)=={'inductiveVals','constructorVals','recursorVals'}:types,ctors,recs=v['inductiveVals'],v['constructorVals'],v['recursorVals']
       else:raise ValueError('unknown inductive package layout')
       group=[nameid(d['name']) for d in [*types,*ctors,*recs]]
       for kind,ds in [('inductive',types),('constructor',ctors),('recursor',recs)]:
        for d in ds:add_decl(d,kind,group)
      else:raise ValueError(f'unknown declaration tag {k}')
     if line_count%100000==0:db.commit()
    except (ValueError,KeyError,TypeError,OverflowError,sqlite3.IntegrityError) as ex:
     raise ValueError(f'export line {line_count}: {ex}') from ex
  require(meta is not None and nd>0 and ne>0,'empty or incomplete export')
  require(expected_sha256 is None or h.hexdigest()==expected_sha256.lower(),'export SHA256 does not match expected digest')
  report={'source_uncompressed_sha256':h.hexdigest(),'lines':line_count,'expressions':ne,'names_including_root':nn,'levels_including_zero':nl,'declarations':nd,'export_metadata':meta,'record_bytes':REC.size,'expected_digest_verified':expected_sha256 is not None}
  for k,v in report.items():db.execute('INSERT INTO metadata VALUES(?,?)',(k,json.dumps(v,ensure_ascii=False)))
  db.commit()
  require((destination/'expr.bin').stat().st_size==ne*REC.size,'expression store length mismatch')
  (destination/'COMPLETE.json').write_text(json.dumps(report,indent=2)+'\n')
  return report
 finally:db.close()

class Index:
 def __init__(self,directory):
  self.path=Path(directory);self.report=json.loads((self.path/'COMPLETE.json').read_text());self.db=sqlite3.connect((self.path/'index.sqlite').resolve().as_uri()+'?mode=ro',uri=True)
  self.file=(self.path/'expr.bin').open('rb')
  require(self.path.joinpath('expr.bin').stat().st_size==self.report['expressions']*REC.size,'expression store size mismatch')
  self.expr=mmap.mmap(self.file.fileno(),0,access=mmap.ACCESS_READ)
 def close(self):self.expr.close();self.file.close();self.db.close()
 def get(self,n):
  r=self.db.execute('SELECT id,display,kind,roots,metadata_refs FROM declarations WHERE id=?',(n,)).fetchone()
  if r is None:raise ValueError(f'constant references declaration ID {n} absent from export')
  return r[0],r[1],r[2],json.loads(r[3]),json.loads(r[4])
 def find(self,name):
  rows=self.db.execute('SELECT id FROM declarations WHERE display=?',(name,)).fetchall()
  if len(rows)!=1:raise ValueError(f'declaration {name!r} missing or ambiguous')
  return rows[0][0]
 def walk(self,start,transitive=True,metadata=True,summary=False):
  # A single visited-expression bitmap is valid for union reachability.
  # It is not a per-owner dependency-edge attribution.
  count=self.report['expressions'];bitbytes=(count+7)//8
  queued=set(start);pending=collections.deque(dict.fromkeys(start));direct=set();axioms=[];seen_nodes=0
  def schedule(n):
   if n not in queued:queued.add(n);pending.append(n)
  with tempfile.TemporaryFile(dir=self.path) as scratch:
   scratch.truncate(bitbytes)
   with mmap.mmap(scratch.fileno(),bitbytes) as seen:
    while pending:
     n=pending.popleft()
     _,name,kind,roots,refs=self.get(n)
     if kind=='axiom':axioms.append(name)
     if metadata and not transitive:direct.update(refs)
     if metadata and transitive:
      for ref in refs:schedule(ref)
     stack=list(roots)
     while stack:
      i=stack.pop();integer(i,count);ix=i>>3;mask=1<<(i&7)
      if seen[ix]&mask:continue
      seen[ix]=seen[ix]|mask;seen_nodes+=1
      k,a,b,c=REC.unpack_from(self.expr,i*REC.size)
      if k in (CONST,PROJ):
       if transitive:schedule(a)
       else:direct.add(a)
       if k==PROJ:stack.append(b)
      elif k in (APP,BINDER):stack.extend((a,b))
      elif k==LET:stack.extend((a,b,c))
      elif k==MDATA:stack.append(a)
      elif k!=LEAF:raise ValueError('unknown indexed expression tag')
    result_ids=queued if transitive else direct-set(start)
    if not transitive:
     axioms.extend(self.get(n)[1] for n in result_ids if self.get(n)[2]=='axiom')
    names=[] if summary else sorted(self.get(n)[1] for n in result_ids)
  return {'targets':[self.get(n)[1] for n in start],'mode':'transitive union' if transitive else 'direct union','include_inductive_group_metadata':metadata,
          'expression_nodes_visited':seen_nodes,'declaration_count':len(result_ids),'names_omitted':summary,'declarations':names,'axioms_encountered':sorted(set(axioms)),
          'disclaimer':'Syntactic expression reachability; not kernel checking, semantic alignment, or proof correctness.'}

def main():
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
 q=sub.add_parser('index');q.add_argument('export',type=Path);q.add_argument('destination',type=Path);q.add_argument('--expected-sha256')
 q=sub.add_parser('closure');q.add_argument('index',type=Path);q.add_argument('targets',nargs='+');q.add_argument('--direct',action='store_true');q.add_argument('--expression-only',action='store_true');q.add_argument('--summary',action='store_true')
 a=p.parse_args()
 if a.command=='index':r=build_index(a.export,a.destination,a.expected_sha256)
 else:
  i=Index(a.index)
  try:r=i.walk([i.find(n) for n in a.targets],not a.direct,not a.expression_only,a.summary)
  finally:i.close()
 print(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
