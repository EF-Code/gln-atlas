#!/usr/bin/env python3
"""Scope-aware lexical declaration index for the pinned GLn challenge.

This deliberately indexes source declarations, not elaborated Lean constants.
It never resolves unqualified names as if they were formal dependencies.
"""
import argparse, collections, gzip, json, re
from pathlib import Path
from atlas import REF, REPO, CHALLENGE, HEADLINE_COUNT, SOURCES, load_sources, build

SCOPE = re.compile(r'^(?:(?:noncomputable|public|private) )?(namespace|section)(?:[ \t]+([^\s]+))?[ \t]*$')
END = re.compile(r'^end(?:[ \t]+([^\s]+))?[ \t]*$')
# Handles the pinned source's ordinary named top-level declarations. Anonymous
# instances and generated projection/auxiliary names are deliberately excluded.
DECL = re.compile(r'^(?:@\[[^\]]*\][ \t]*)?(?:(?:private|protected|noncomputable|unsafe|partial|local|scoped)[ \t]+)*(def|abbrev|theorem|lemma|structure|class|inductive|coinductive|opaque|axiom)[ \t]+(«[^»]+»|[^\s:({\[=]+)')
INSTANCE = re.compile(r'^(?:@\[[^\]]*\][ \t]*)?(?:(?:private|protected|noncomputable|unsafe|local|scoped)[ \t]+)*instance(?:[ \t]+\(priority[ \t]*:=[^)]*\))?[ \t]+(«[^»]+»|[^\s:({\[=]+)(?=[ \t:{(\[])')
# Lean names with ordinary Unicode letters, apostrophes, subscripts and
# projection numbers. Exclude free local identifiers; only dotted candidates.
TOKEN = re.compile(r'(?<![\w.])(?:_root_\.)?[^\W\d][\w\u2080-\u209f\u1d00-\u1dff\u02b0-\u02ff′’\']*(?:\.(?:[^\W\d][\w\u2080-\u209f\u1d00-\u1dff\u02b0-\u02ff′’\']*|\d+))+', re.UNICODE)

def mask_comments_strings(source):
 """Replace comment/string characters with spaces, preserving lines/offsets.
 Nested Lean block comments are supported. Simple quoted names stay visible.
 """
 a=list(source); i=0; block=0; quoted=False; linecomment=False
 while i<len(a):
  c=source[i]; n=source[i:i+2]
  if linecomment:
   if c=='\n':linecomment=False
   else:a[i]=' '
  elif block:
   if n=='/-':a[i:i+2]=[' ',' '];block+=1;i+=2;continue
   if n=='-/':a[i:i+2]=[' ',' '];block-=1;i+=2;continue
   if c!='\n':a[i]=' '
  elif quoted:
   if c=='\\' and i+1<len(a):
    if c!='\n':a[i]=' '
    if source[i+1]!='\n':a[i+1]=' '
    i+=2;continue
   if c=='"':quoted=False
   if c!='\n':a[i]=' '
  elif n=='--':a[i:i+2]=[' ',' '];linecomment=True;i+=2;continue
  elif n=='/-':a[i:i+2]=[' ',' '];block=1;i+=2;continue
  elif c=='"':a[i]=' ';quoted=True
  i+=1
 if block or quoted:raise ValueError('unclosed comment/string in indexed source')
 return ''.join(a)

def qualified(namespace,name):
 if name.startswith('_root_.'):return name[7:]
 return '.'.join([*namespace,name])

def scan(source):
 masked=mask_comments_strings(source);lines=masked.splitlines();stack=[];out=[];source_lines=source.splitlines()
 if len(lines)!=len(source_lines):raise ValueError('mask changed line count')
 starts=[];boundaries=[];scope_opens=scope_closes=0
 for i,line in enumerate(lines,1):
  # Only unindented commands are recognized, deliberately excluding tactic blocks.
  s=SCOPE.fullmatch(line)
  e=END.fullmatch(line)
  if s:
   kind,name=s.groups()
   if kind=='namespace':
    if not name:raise ValueError(f'unnamed namespace at {i}')
    stack.extend((kind,v) for v in name.split('.'));scope_opens+=len(name.split('.'))
   else:stack.append((kind,name));scope_opens+=1
   boundaries.append(i);continue
  if e:
   name=e.group(1)
   if not stack:raise ValueError(f'scope underflow at line {i}')
   if name is None:stack.pop();scope_closes+=1
   else:
    names=name.split('.')
    if [x[1] for x in stack[-len(names):]]!=names:raise ValueError(f'mismatched scope end at {i}: {name}')
    del stack[-len(names):];scope_closes+=len(names)
   boundaries.append(i);continue
  m=DECL.match(line)
  if m:kind,name=m.groups()
  else:
   m=INSTANCE.match(line)
   if not m: 
    if line and line[0] not in ' \t' and re.match(r'^(?:variable|variables|open|set_option|attribute|include|omit|new_file|elab|local notation|notation|@[\[])\b',line):boundaries.append(i)
    continue
   kind,name='instance',m.group(1)
  if name in (':','where','extends','in'):continue
  namespace=[x[1] for x in stack if x[0]=='namespace']
  out.append({'name':qualified(namespace,name),'local_name':name,'kind':kind,'namespace':namespace,'start_line':i})
  boundaries.append(i)
 if stack:raise ValueError('scope stack not empty at EOF')
 import bisect
 for d in out:
  i=d['start_line'];j=bisect.bisect_right(boundaries,i)
  end=boundaries[j]-1 if j<len(boundaries) else len(lines)
  while end>i and not lines[end-1].strip():end-=1
  d['end_line']=end
  d['url']=f'{REPO}/blob/{REF}/{CHALLENGE}#L{i}-L{end}'
 return out,masked,{'scope_opens':scope_opens,'scope_closes':scope_closes,'lines':len(lines)}

def resolve(token,ns,lookup):
 exact_root=token.startswith('_root_.')
 if exact_root:token=token[7:]
 parts=token.split('.')
 # Favor exact name, then qualified namespace-local name. If a token has a
 # numerical suffix, removing it locates a source candidate for the projection.
 prefixes=[[]] if exact_root else [[],*([ns[:k] for k in range(len(ns),0,-1)])]
 matches=[]
 for k in range(len(parts),1,-1):
  for pre in prefixes:
   target='.'.join([*pre,*parts[:k]])
   if target in lookup:
    if len(lookup[target])!=1:return None
    matches.append((target,'exact-dotted' if not pre and k==len(parts) else 'namespace-or-projection-prefix'))
  if matches:break
 distinct={x[0] for x in matches}
 if len(distinct)!=1:return None
 return matches[0]

def generate(src):
 declarations,masked,meta=scan(src[CHALLENGE])
 lookup=collections.defaultdict(list)
 for d in declarations:lookup[d['name']].append(d)
 lines=masked.splitlines()
 counts=collections.Counter()
 for d in declarations:
  found={}
  for line_no in range(d['start_line'],d['end_line']+1):
   for m in TOKEN.finditer(lines[line_no-1]):
    token=m.group(); target=resolve(token,d['namespace'],lookup)
    if target is None or target[0]==d['name']:continue
    found.setdefault(target[0],{'target':target[0],'source_token':token,'kind':target[1],'first_line':line_no})
  d['reference_candidates']=list(sorted(found.values(),key=lambda x:x['target']))
  counts.update(x['kind'] for x in found.values())
 atlas=build(src);headlines=[]
 for t in atlas['theorems']:
  name=t['name']; hits=lookup[name]
  if len(hits)!=1:raise ValueError(f'headline source declaration missing/ambiguous: {name}')
  d=hits[0];sig_refs=[];unresolved=[]
  for token in t['signature_qualified_name_candidates']:
   match=resolve(token,d['namespace'],lookup)
   if match:
    r=lookup[match[0]][0]
    sig_refs.append({'token':token,'target':r['name'],'kind':match[1],'declaration_kind':r['kind'],'url':r['url']})
   else:unresolved.append(token)
  headlines.append({'name':name,'challenge_url':d['url'],'signature_candidates':len(t['signature_qualified_name_candidates']),
                   'resolved_signature_candidates':sig_refs,'unresolved_signature_candidates':unresolved,'headline_reference_candidates':t['headline_reference_candidates'],'source_reference_candidates':d['reference_candidates']})
 duplicates={k:[x['start_line'] for x in v] for k,v in lookup.items() if len(v)>1}
 return {'upstream_commit':REF,'source_blob_sha1':SOURCES[CHALLENGE],**meta,
         'declaration_count':len(declarations),'unique_names':len(lookup),'ambiguous_names':duplicates,
         'reference_candidate_counts':dict(counts),'headlines':headlines,'declarations':declarations}

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('source_dir',type=Path);p.add_argument('--out',type=Path,default=Path('generated'));a=p.parse_args()
 d=generate(load_sources(a.source_dir));a.out.mkdir(parents=True,exist_ok=True)
 raw=(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n').encode('utf-8')
 (a.out/'challenge-index.json').write_bytes(raw)
 (a.out/'challenge-index.json.gz').write_bytes(gzip.compress(raw,compresslevel=9,mtime=0))
 # Keep human-readable index focused on the review entry points rather than thousands of rows.
 rows=['# Challenge definition crosswalk','',
       f'Pinned scope scan: {d["declaration_count"]:,} named top-level source declarations; {d["unique_names"]:,} distinct names; {d["scope_opens"]:,} scope opens and {d["scope_closes"]:,} closes.',
       '', 'Every edge is a lexical source-reference candidate, not an elaborated dependency. Unresolved and ambiguous names are not guessed. Generated projection and auxiliary declarations are not exhaustively indexed.', '']
 for h in d['headlines']:
  rows += [f'## {h["name"]}',f'[Challenge declaration]({h["challenge_url"]})',f'Located {len(h["resolved_signature_candidates"])} of {h["signature_candidates"]} dotted signature candidates in the flattened challenge.','']
  for r in h['resolved_signature_candidates']:rows.append(f'- [`{r["target"]}`]({r["url"]}) ({r["declaration_kind"]}; {r["kind"]})')
  if h['unresolved_signature_candidates']:rows.append('Unresolved dotted candidates: '+', '.join('`'+x+'`' for x in h['unresolved_signature_candidates']))
  if h['headline_reference_candidates']:rows.append('Headline alias/reference candidates: '+', '.join('`'+x+'`' for x in h['headline_reference_candidates']))
  rows.append('')
 (a.out/'DEFINITION_CROSSWALK.md').write_text('\n'.join(rows)+'\n')
 print('declarations',d['declaration_count'],'distinct',d['unique_names'],'ambiguities',len(d['ambiguous_names']),'edges',d['reference_candidate_counts'])
 print('resolved signature refs',sum(len(h['resolved_signature_candidates']) for h in d['headlines']),'of',sum(h['signature_candidates'] for h in d['headlines']))
if __name__=='__main__':main()
