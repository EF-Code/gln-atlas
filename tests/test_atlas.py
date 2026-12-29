import json, os, unittest
from pathlib import Path
import atlas

class SourceChecks(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  path=Path(os.environ.get('GLN_SOURCE_DIR','../upstream'))
  cls.src=atlas.load_sources(path)
  cls.result=atlas.build(cls.src)
 def test_exact_manifest(self):
  a=self.result
  self.assertEqual(a['headline_count'],29)
  self.assertEqual(a['manifest_entries'],3858)
  self.assertEqual(a['source_signature_matches'],29)
  self.assertEqual(len({t['name'] for t in a['theorems']}),29)
  self.assertTrue(all(t['kernel_replay']=='not performed by atlas' for t in a['theorems']))
 def test_expected_locations_and_rh(self):
  a=self.result
  self.assertEqual([t['name'] for t in a['theorems'] if t['explicit_mathlib_rh_anchor']],['Results.riemann_hypothesis_standard_and_pairs'])
  self.assertEqual(sum(t['solution']['path']=='Results/Main.lean' for t in a['theorems']),24)
  self.assertEqual(sum(t['solution']['path']=='Results/Definitions.lean' for t in a['theorems']),3)
  self.assertEqual(sum(t['solution']['path']=='Results/Beyond.lean' for t in a['theorems']),2)
 def mutate(self,path,old,new):
  src=self.src.copy();assert old in src[path]
  src[path]=src[path].replace(old,new,1)
  with self.assertRaises(ValueError):atlas.build(src)
 def test_changed_statement_rejected(self):
  self.mutate('Results/Main.lean','theorem words : MainClauses.ArithmeticGeometry.Words','theorem words : True')
 def test_missing_placeholder_rejected(self):
  self.mutate('Challenge.lean','theorem ramanujan : type_of% @ramanujan_selberg := sorry','theorem ramanujan : type_of% @ramanujan_selberg := by trivial')
 def test_solution_placeholder_rejected(self):
  self.mutate('Results/Main.lean','theorem ramanujan : type_of% @ramanujan_selberg := @ramanujan_selberg','theorem ramanujan : type_of% @ramanujan_selberg := sorry')
 def test_duplicate_target_rejected(self):
  self.mutate('Results/Beyond.lean','end Results','theorem genericTempered : True := trivial\nend Results')
 def test_wrong_blob_rejected(self):
  self.assertNotEqual(atlas.git_blob_sha((self.src['Results/Main.lean']+'\n').encode()),atlas.SOURCES['Results/Main.lean'])
 def test_reproducible_snapshot(self):
  self.assertEqual(self.result,json.loads(Path('generated/atlas.json').read_text()))
  self.assertEqual(atlas.render(self.result),Path('generated/ATLAS.md').read_text())
if __name__=='__main__':unittest.main()
