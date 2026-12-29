#!/usr/bin/env python3
"""Pinned, source-only theorem index for constantterm/gln (not a Lean verifier)."""
import argparse, hashlib, json, re
from pathlib import Path

REPO='https://github.com/constantterm/gln'
REF='9924a353b78b2920c20fdf585ae0e302d6206451'
CHALLENGE='Challenge.lean'
SOLUTION=('Results/Main.lean','Results/Definitions.lean','Results/Beyond.lean')
SOURCES={
 'Challenge.lean':'5fce885445240d6c0f0cdb621c71ea8cbc56a400',
 'Results/Main.lean':'2656a8af4d243dc204415bd633aab71118518c4c',
 'Results/Definitions.lean':'538fedee4bd42961ccac35ed9d5303ee883b03bc',
 'Results/Beyond.lean':'037987e9b317d168ae7cc07abd02d4ddd1f058bc',
 'Results/All.lean':'045bd272daf70bcd20cc291c62c420de16fd23b3',
 'comparator.json':'e47fed318d4e0ae1b313a81cbad087de5677dd7e',
 'lean-toolchain':'ba8ebf2dbaf6a668cd2a0e086186d6d569b69ff5',
}
HEADLINE_COUNT=29
def git_blob_sha(data):
 return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
def load_sources(root):
 data={}
 for p,h in SOURCES.items():
  b=(root/p).read_bytes()
  if git_blob_sha(b)!=h:raise ValueError(f'{p}: unexpected source revision')
  data[p]=b.decode('utf-8')
 return data

def normalize(s):return ' '.join(s.split())
def span(text,start,end):
 return [text.count('\n',0,start)+1,text.count('\n',0,max(start,end-1))+1]
def url(path,lines):
 return f'{REPO}/blob/{REF}/{path}#L{lines[0]}-L{lines[1]}'
def starts(text,name):
 return list(re.finditer(r'^theorem[ \t]+'+re.escape(name)+r'(?=\s|:)',text,re.M))

def challenge_decl(text,name):
 matches=starts(text,name)
 if len(matches)!=1:raise ValueError(f'{name}: challenge has {len(matches)} matches')
 start=matches[0].start()
 # All 29 pinned challenge declarations end with a top-level sorry.
 # Refuse ambiguous boundary instead of inferring a proof term.
 end=re.search(r':=\s*sorry\s*(?=\n(?:\s*\n|theorem |end |namespace |/)|\Z)',text[start:])
 if not end:raise ValueError(f'{name}: expected challenge placeholder missing')
 sig=text[start:start+end.start()].strip()
 if re.search(r'^theorem ',sig[len('theorem '):],re.M):raise ValueError(f'{name}: crossed declaration boundary')
 return sig,span(text,start,start+end.start()+len(':= sorry'))

def solution_decl(text,name,sig):
 matches=starts(text,name)
 if len(matches)!=1:raise ValueError(f'{name}: solution has {len(matches)} matches')
 start=matches[0].start()
 # The statement has to match the challenge exactly up to whitespace.
 # Matching the entire challenge prefix avoids splitting on nested :=.
 pattern=r'\s+'.join(re.escape(t) for t in sig.split())+r'\s*:='
 m=re.match(pattern,text[start:])
 if not m:raise ValueError(f'{name}: source signature differs')
 bs=start+m.end()
 # The pinned entry points are top-level theorems in namespace Results.
 nxt=re.search(r'^(?:theorem|def|lemma|namespace|end|section|set_option|open|noncomputable section)\b',text[bs:],re.M)
 be=bs+nxt.start() if nxt else len(text)
 body=text[bs:be].strip()
 if not body or re.search(r'\b(?:sorry|admit)\b',body):raise ValueError(f'{name}: empty or placeholder body')
 return body,span(text,start,bs+len(text[bs:be].rstrip()))

def qualified_candidates(s):
 # Lexical qualified-name/projection candidates, NOT elaborated dependencies.
 # Numeric tuple projection suffixes are removed for a more useful reading map.
 pattern=r'(?<![\w.])(?:_root_\.)?[^\W\d][\w\u2080-\u209f\u1d00-\u1dff\u02b0-\u02ff′’\']*(?:\.(?:[^\W\d][\w\u2080-\u209f\u1d00-\u1dff\u02b0-\u02ff′’\']*|\d+))+'
 return sorted({re.sub(r'(?:\.\d+)+$','',m.group()) for m in re.finditer(pattern,s,re.UNICODE) if '.' in re.sub(r'(?:\.\d+)+$','',m.group())})

def build(src):
 cfg=json.loads(src['comparator.json'])
 if cfg.get('challenge_module')!='Challenge' or cfg.get('solution_module')!='Results.All':raise ValueError('unexpected comparator modules')
 names=cfg['theorem_names']
 headlines=names[:HEADLINE_COUNT]
 if len(headlines)!=HEADLINE_COUNT or len(set(names))!=len(names):raise ValueError('unexpected manifest')
 if not all(x.startswith('Results.') for x in headlines):raise ValueError('unexpected headline prefix')
 out=[]
 for qualified in headlines:
  name=qualified.split('.')[-1]
  sig,lines=challenge_decl(src[CHALLENGE],name)
  hits=[p for p in SOLUTION if starts(src[p],name)]
  if len(hits)!=1:raise ValueError(f'{name}: solution expected exactly one source location')
  p=hits[0];body,slines=solution_decl(src[p],name,sig)
  refs=[n for n in headlines if n!=qualified and re.search(r'(?<![\w.])'+re.escape(n.split('.')[-1])+r'(?![\w])',body)]
  out.append({'name':qualified,'challenge':{'path':CHALLENGE,'lines':lines,'url':url(CHALLENGE,lines)},
   'solution':{'path':p,'lines':slines,'url':url(p,slines)},'signature_sha256':hashlib.sha256(normalize(sig).encode()).hexdigest(),
   'signature_source_match':True,'challenge_placeholder':True,'solution_literal_placeholder':False,
   'explicit_mathlib_rh_anchor':'_root_.RiemannHypothesis' in sig,
   'signature_qualified_name_candidates':qualified_candidates(sig),
   'body_qualified_name_candidates':qualified_candidates(body),
   'headline_reference_candidates':refs,
   'semantic_alignment':'not audited','kernel_replay':'not performed by atlas'})
 return {'repository':REPO,'commit':REF,'source_blob_sha1':SOURCES,'headline_count':len(out),
  'manifest_entries':len(names),'other_manifest_entries':len(names)-len(out),'source_signature_matches':sum(x['signature_source_match'] for x in out),
  'theorems':out}

def render(a):
 lines=['# GLₙ theorem atlas', '',
 f'Pinned upstream: [{a["commit"][:12]}]({REPO}/commit/{REF}).',
 f'{a["source_signature_matches"]}/{a["headline_count"]} headline declaration signatures match their challenge text up to whitespace.',
 f'The comparator manifest contains {a["manifest_entries"]:,} entries; the remaining {a["other_manifest_entries"]:,} are outside this headline index.',
 '', '**Scope:** source inspection only. No independent Lean kernel replay; no semantic equivalence or correctness claim. Candidate references are lexical, not the elaborated declaration dependency closure.',
 '', '| Formal target | Challenge | Solution | Other headline references (candidates) |',
 '|---|---|---|---|']
 for t in a['theorems']:
  r=', '.join(x.split('.')[-1] for x in t['headline_reference_candidates']) or '—'
  lines.append(f'| `{t["name"]}` | [statement]({t["challenge"]["url"]}) | [proof entry]({t["solution"]["url"]}) | {r} |')
 return '\n'.join(lines)+'\n'

def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('source_dir',type=Path);a.add_argument('--out',type=Path,default=Path('generated'));args=a.parse_args()
 data=build(load_sources(args.source_dir))
 args.out.mkdir(parents=True,exist_ok=True);(args.out/'atlas.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');(args.out/'ATLAS.md').write_text(render(data),encoding='utf-8')
 print(f'{data["source_signature_matches"]}/{data["headline_count"]} exact whitespace-normalized source matches, {data["manifest_entries"]} manifest entries; no kernel or semantic verdict')
if __name__=='__main__':main()
