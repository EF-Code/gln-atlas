import gzip, json, os, unittest
from pathlib import Path
import atlas,challenge_index as ci
class ScopeChecks(unittest.TestCase):
 def test_nested_scope_and_qualified_end(self):
  s='''section
namespace A.B
def target : Prop := True
namespace C
theorem claim : A.B.target := trivial
end A.B.C
end
'''
  d,_,m=ci.scan(s)
  self.assertEqual([x['name'] for x in d],['A.B.target','A.B.C.claim'])
  self.assertEqual(m['scope_opens'],m['scope_closes'])
 def test_partial_qualified_end(self):
  d,_,_=ci.scan('namespace A.B\nend B\ndef t := True\nend A\n')
  self.assertEqual(d[0]['name'],'A.t')
 def test_mask_comments_strings(self):
  s='namespace A\n/- namespace BAD /- end -/ -/\ndef x := "namespace Y"\nend A\n'
  d,_,m=ci.scan(s);self.assertEqual([t['name'] for t in d],['A.x'])
  self.assertEqual(m['lines'],4)
 def test_scope_corruption_rejected(self):
  for s in ['namespace A\nend B\n','end\n','namespace A\n','/- no end']:
   with self.assertRaises(ValueError):ci.scan(s)
 def test_ambiguity_not_resolved(self):
  d={'A.B':[{'name':'A.B'},{'name':'A.B'}]}
  self.assertIsNone(ci.resolve('A.B',[],d))
  self.assertIsNone(ci.resolve('other.A',[],d))
 def test_pinned_full_index(self):
  source=atlas.load_sources(Path(os.environ.get('GLN_SOURCE_DIR','../upstream')))
  d=ci.generate(source)
  self.assertEqual(d,json.loads(gzip.decompress(Path('generated/challenge-index.json.gz').read_bytes())))
  self.assertEqual(d['declaration_count'],5230)
  self.assertEqual(d['scope_opens'],3073)
  self.assertEqual(d['scope_closes'],3073)
  self.assertEqual(len(d['ambiguous_names']),0)
  self.assertEqual(len(d['headlines']),29)
  self.assertEqual(sum(h['signature_candidates'] for h in d['headlines']),298)
  self.assertEqual(sum(len(h['resolved_signature_candidates']) for h in d['headlines']),276)
  self.assertEqual(sum(len(h['unresolved_signature_candidates']) for h in d['headlines']),22)
  self.assertTrue(all(len(h['resolved_signature_candidates'])+len(h['unresolved_signature_candidates'])==h['signature_candidates'] for h in d['headlines']))
  self.assertEqual(sum(d['reference_candidate_counts'].values()),2608)

class ExplorerChecks(unittest.TestCase):
 def test_depth_and_budget(self):
  import explore
  a={'A':{'kind':'def','url':'a','reference_candidates':[{'target':'B'},{'target':'C'}]},
     'B':{'kind':'def','url':'b','reference_candidates':[{'target':'A'}]},
     'C':{'kind':'def','url':'c','reference_candidates':[]}}
  d=explore.neighborhood(a,'A',5,2)
  self.assertEqual([n['name'] for n in d['nodes']],['A','B'])
  self.assertTrue(d['truncated'])
  self.assertEqual(len(d['edges']),2)
  self.assertEqual(len(explore.neighborhood(a,'A',0,5)['nodes']),1)
 def test_real_source_neighborhood(self):
  import explore
  d=explore.load(Path('generated/challenge-index.json.gz'))
  a=explore.neighborhood(explore.lookup(d),'Results.ramanujan_selberg',2,100)
  self.assertGreater(len(a['nodes']),8)
  self.assertTrue(any(x['name']=='MainClauses.ArithmeticGeometry.Model.Ramanujan' for x in a['nodes']))

if __name__=='__main__':unittest.main()
