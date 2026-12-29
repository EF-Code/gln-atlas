#!/usr/bin/env python3
"""Fetch only the exact pinned public source files required by atlas.py."""
import argparse
from pathlib import Path
from urllib.request import urlopen
from atlas import REF, SOURCES, git_blob_sha

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('destination',type=Path)
 args=parser.parse_args()
 for name,expected in SOURCES.items():
  p=args.destination/name
  if p.exists():
   if git_blob_sha(p.read_bytes()) != expected:
    raise ValueError(f'{p} exists but does not match pinned blob; refusing overwrite')
   print(f'cached {name}');continue
  url=f'https://raw.githubusercontent.com/constantterm/gln/{REF}/{name}'
  with urlopen(url,timeout=30) as response:
   b=response.read(5_000_001)
  if len(b)>5_000_000 or git_blob_sha(b)!=expected:raise ValueError(f'incorrect or oversized source: {name}')
  p.parent.mkdir(parents=True,exist_ok=True)
  with p.open('xb') as f:f.write(b)
  print(f'verified {name}')
if __name__=='__main__':main()
