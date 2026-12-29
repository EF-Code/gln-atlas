import hashlib,json,tempfile,unittest
from pathlib import Path
import export_graph as eg
FIXTURE=Path(__file__).parent/'fixtures/Nat.add_succ.ndjson'
SHA='4ef6d64908b3b120c23fb383eea6a56b059efc51c87b01b39d1427e4e39bf49b'

def independent_oracle(data,target,metadata):
 """Slower in-memory tree walk, independent of disk record/bitmap reader."""
 rows=[json.loads(l) for l in data.splitlines()]
 names={0:''};expr={};decl={}
 for row in rows[1:]:
  if 'in' in row:
   k='str' if 'str' in row else 'num';v=row[k];part=str(v['str'] if k=='str' else v['i'])
   names[row['in']]=names[v['pre']]+('.' if v['pre'] else '')+part
  elif 'ie' in row:expr[row['ie']]=row
  elif 'il' in row:continue
  else:
   k,v=next(iter(row.items()))
   if k=='inductive':
    ts=v.get('types',v.get('inductiveVals'));cs=v.get('ctors',v.get('constructorVals'));rs=v.get('recs',v.get('recursorVals'))
    ds=ts+cs+rs;group=[x['name'] for x in ds]
   else:ds=v if isinstance(v,list) else [v];group=[]
   for d in ds:
    roots=[d['type']]+([d['value']] if 'value' in d else [])+[r['rhs'] for r in d.get('rules',[])]
    m=set(group+d.get('all',[])+d.get('ctors',[])+([d['induct']] if 'induct' in d else [])+[r['ctor'] for r in d.get('rules',[])])-{d['name']}
    decl[d['name']]=(roots,m)
 def expr_refs(i):
  r=expr[i]
  if 'const' in r:return {r['const']['name']}
  if 'proj' in r:return {r['proj']['typeName']}|expr_refs(r['proj']['struct'])
  for k,fields in [('app',('fn','arg')),('lam',('type','body')),('forallE',('type','body')),('letE',('type','value','body')),('mdata',('expr',))]:
   if k in r:return set().union(*(expr_refs(r[k][f]) for f in fields))
  return set()
 names_by_str={v:k for k,v in names.items()};tid=names_by_str[target]
 dref={n:set().union(*(expr_refs(i) for i in roots))|(m if metadata else set()) for n,(roots,m) in decl.items()}
 seen={tid};todo=[tid]
 while todo:
  a=todo.pop()
  for b in dref[a]-seen:seen.add(b);todo.append(b)
 return sorted(names[x] for x in dref[tid]-{tid}),sorted(names[x] for x in seen)

class ExportTests(unittest.TestCase):
 def test_official_fixture_and_oracle(self):
  self.assertEqual(hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),SHA)
  with tempfile.TemporaryDirectory() as tmp:
   idx=Path(tmp)/'index';r=eg.build_index(FIXTURE,idx,SHA)
   self.assertEqual(r['expressions'],434);self.assertEqual(r['declarations'],32);self.assertTrue(r['expected_digest_verified'])
   i=eg.Index(idx)
   try:
    for metadata in (False,True):
     a,b=independent_oracle(FIXTURE.read_text(),'Nat.add_succ',metadata)
     n=i.find('Nat.add_succ')
     self.assertEqual(i.walk([n],False,metadata)['declarations'],a)
     self.assertEqual(i.walk([n],True,metadata)['declarations'],b)
     self.assertEqual(i.walk([n],True,metadata,True)['declaration_count'],len(b))
    self.assertEqual(len(i.walk([n],False,False)['declarations']),7)
    self.assertEqual(len(i.walk([n],True,False)['declarations']),27)
   finally:i.close()
 def test_3_1_layout_and_axiom(self):
  # Minimal synthetic 3.1 data covers metadata, a definition and theorem,
  # explicit axiom closure, let, mdata and projection. Not a valid Lean proof.
  rows=[{'meta':{'format':{'version':'3.1.0'}}},
        {'in':1,'str':{'pre':0,'str':'Ax'}},{'in':2,'str':{'pre':0,'str':'Goal'}},
        {'ie':0,'sort':0},{'axiom':{'name':1,'type':0,'levelParams':[]}},
        {'ie':1,'const':{'name':1,'us':[]}},{'ie':2,'letE':{'name':2,'type':0,'value':1,'body':1,'nondep':False}},
        {'ie':3,'mdata':{'expr':2,'data':{}}},{'thm':{'name':2,'type':0,'value':3,'levelParams':[],'all':[2]}}]
  with tempfile.TemporaryDirectory() as tmp:
   src=Path(tmp)/'fixture.ndjson';src.write_text(''.join(json.dumps(r)+'\n' for r in rows))
   idx=Path(tmp)/'idx';eg.build_index(src,idx);i=eg.Index(idx)
   try:
    r=i.walk([i.find('Goal')]);self.assertEqual(r['axioms_encountered'],['Ax']);self.assertEqual(r['declarations'],['Ax','Goal'])
   finally:i.close()
 def test_corrupt_inputs_fail_closed(self):
  raw=FIXTURE.read_text()
  bad=[raw.replace('"ie":0','"ie":1',1),raw.replace('"ie":0','"ie":0,"ie":0',1),raw.replace('"format":{"version":"3.0.0"}','"format":{"version":"9.9.9"}',1),
       raw.replace('"arg":6,"fn":5','"arg":999999,"fn":5',1)]
  for b in bad:
   self.assertNotEqual(b,raw)
   with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'bad.ndjson';src.write_text(b);idx=Path(tmp)/'idx'
    with self.assertRaises(ValueError):eg.build_index(src,idx)
    self.assertFalse((idx/'COMPLETE.json').exists())
 def test_bad_digest_and_missing_target(self):
  with tempfile.TemporaryDirectory() as tmp:
   idx=Path(tmp)/'wronghash'
   with self.assertRaises(ValueError):eg.build_index(FIXTURE,idx,'0'*64)
   self.assertFalse((idx/'COMPLETE.json').exists())
   idx2=Path(tmp)/'valid';eg.build_index(FIXTURE,idx2);i=eg.Index(idx2)
   try:
    with self.assertRaises(ValueError):i.find('Not.A.Real.Target')
   finally:i.close()
if __name__=='__main__':unittest.main()
