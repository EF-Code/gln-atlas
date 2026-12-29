# Inspecting elaborated export dependencies

The source atlas cannot observe implicit instances, unfolding or references emitted by tactics. The second approach reads Lean's exported expressions and declaration records directly. It uses numeric name identities and the expression DAG, rather than guessing references from source text.

## Usage

```sh
# Supply a trusted copy of a complete .ndjson export; .ndjson.gz is also supported.
python export_graph.py index proof.ndjson index-dir --expected-sha256 RAW_UNCOMPRESSED_SHA256
python export_graph.py closure index-dir Results.riemann_hypothesis_standard_and_pairs --direct --expression-only
python export_graph.py closure index-dir Results.riemann_hypothesis_standard_and_pairs --summary
```

The optional expected digest covers **uncompressed NDJSON bytes**. A successful import is only marked complete after structural checks and digest comparison. Use the published verification artifact's precise digest; an export from a different revision or toolchain may have different bytes. For multiple roots, the command returns their union, not a separately attributed graph for each. Re-run a root individually for attribution.

The implementation follows [lean4export's documented format 3.1.0](https://github.com/leanprover/lean4export/blob/v4.34.0/format_ndjson.md). It also supports the previous 3.0 layout in the upstream fixture. It records explicit constants, projection type names, both type and value expressions, recursor rule bodies, and by default the atomic inductive/mutual-declaration relationships. The `--expression-only` flag excludes declaration metadata and retains the explicit expression references. Neither mode normalizes Lean terms or substitutes proof checking for dependency extraction.

## Scale and verification

The expression index uses 25 fixed-width bytes per node, randomly accessible through a read-only memory map. It stores names and declarations in SQLite, with bounded name caching. A closure uses one visited bit per expression on disk; the declaration work queue is deduplicated. Summary mode omits the potentially huge list of names. In particular, indexing does not retain each source expression as a Python object, and does not expand shared DAG nodes into repeated trees.

The tests use an unchanged [official Lean exporter fixture](https://github.com/leanprover/lean4export/blob/v4.34.0/examples/Nat.add_succ.ndjson) (format 3.0) and a documented-format synthetic 3.1 fixture. The actual fixture's 434 expressions and 32 declarations are cross-checked by an independent in-memory traversal, with exact agreement both for direct references and for the closure, with and without declaration metadata. The synthetic 3.1 fixture exercises axiom reachability, and corruption controls test duplicate keys, invalid indices, wrong versions and bad digests. These test the reader, not proof validity.

A separate [one-million-expression synthetic benchmark](benchmark-export-graph.json) verifies reachability across a shared expression chain, records disk footprint, elapsed time and peak process RSS. It is deliberately not a GLₙ export or an estimate of its total runtime. For a full-scale export, the name/declaration database, operating system page cache, visited bitmap and queue also require resources.

The GLₙ solution export is far larger than the test fixtures. We have **not** indexed it or independently checked its proof terms; the next experiment requires a verified export and sufficient disk capacity on an appropriate machine. [Sutherland's verification page](https://math.mit.edu/~drew/gln/) is the reference for actual export and independent comparator/kernel results.

## Scope

Syntactic dependency closure is useful for selecting small proof fragments, locating crucial bridges, counting reachable axioms and tracing a formal statement to its definition. It is not a replacement for independent kernel verification, and it cannot establish that a formal theorem is semantically equivalent to a mathematical conjecture. Some IDs or record layouts outside the two supported format versions may be valid exports; the reader rejects unsupported input rather than guessing. Unknown or missing reachable declarations raise an error. Literal extensions and kernel-generated declaration behavior need separate treatment for any stronger claim about the kernel's internal dependency relation.
