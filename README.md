# GLₙ theorem atlas

A lightweight, reproducible reading companion for [constantterm/gln](https://github.com/constantterm/gln). This is an independent source-level index, not an endorsement of the results or an independent formal verification.

The upstream repository contains a challenge, a solution and a comparator manifest. The atlas identifies the 29 headline declarations at revision `9924a353b78b2920c20fdf585ae0e302d6206451`, links each challenge statement to its solution entry point, compares the two source signatures, and surfaces qualified-name and headline cross-reference candidates. It can be inspected without building millions of lines of Lean.

- [Readable theorem index](generated/ATLAS.md)
- [Machine-readable index](generated/atlas.json)
- [Definition crosswalk](generated/DEFINITION_CROSSWALK.md)
- [Compressed declaration and reference index](generated/challenge-index.json.gz)
- [Initial semantic-alignment review](SEMANTIC_AUDIT.md)
- [Disk-backed elaborated export dependency inspector](EXPORT_DEPENDENCIES.md)
- [Worked RH statement and proof-entry trace](RH_CASE_STUDY.md)
- [Independent verification by Andrew Sutherland](https://math.mit.edu/~drew/gln/)

## Initial result

All **29/29** headline declaration signatures match their challenge text after whitespace normalization. The comparator manifest lists 3,858 declarations; 3,829 are not covered by this headline index. The full flattened challenge is now indexed: **5,230 named source declarations**, 3,073 balanced scope openings/closings, 2,608 lexical reference candidates, and 276/298 dotted headline signature candidates located. The remaining 22 are explicitly listed, not guessed. Twenty regression and negative-control tests pass. A distinct disk-backed inspector reads Lean NDJSON exports, independently cross-checks the published `Nat.add_succ` fixture, and passes a one-million-expression synthetic reachability benchmark. Source files are pinned by their Git blob hashes and the upstream commit. The worked RH trace locates a direct reference to Mathlib's ordinary Riemann hypothesis and several connective Lean theorems.

## Reproduction

Python 3.10+ (standard library only). No Lean build is required. Use an existing checkout of the pinned upstream revision or acquire only the seven required files via the following commands (about 2 MB of text; no full clone):

```sh
python fetch_sources.py upstream
python atlas.py upstream --out generated
python challenge_index.py upstream --out generated
GLN_SOURCE_DIR=upstream PYTHONPATH=. python -m unittest discover -s tests -v
```

The source fetcher verifies the Git blob identity of every file; it refuses to overwrite an existing mismatched file. A network connection is needed only for the optional fetch step.

## Explore the index offline

```sh
python explore.py search Ramanujan
python explore.py show MainClauses.ArithmeticGeometry.Model.Ramanujan
python explore.py neighborhood Results.ramanujan_selberg --depth 3 --limit 100
```

The neighborhood command follows source-level qualified-name candidates with explicit depth/node limits and truncation reporting. It is not a formal dependency closure.

## Limits and next steps

- Textual signature equality is not definitional equality or semantic equivalence. The Lean comparator and independent kernel checks do the formal verification.
- Manifest membership is not itself a proof. The solution body has no literal placeholder in the inspected headline declaration; the entire transitive dependency closure is outside this tool's scope.
- Name references are **lexical candidates**. They can include projections and local qualifiers, and miss implicit instances, unfolded definitions, tactic-generated terms and unqualified constants.
- A semantic crosswalk for the non-Mathlib conjectures must identify precise classical statements and hypotheses and seek domain-expert review.
- The export inspector now computes syntactic declaration closures from supported NDJSON records. Full production testing on the actual GLₙ export and semantic alignment for its formal definitions remain open.

Upstream source: constantterm/gln, Apache-2.0. The link index includes source-derived names and locations, not redistributed upstream Lean files. This companion uses the Apache-2.0 license.
