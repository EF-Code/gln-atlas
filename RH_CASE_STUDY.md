# Worked trace: the ordinary Riemann hypothesis

This is a source-reading trace of one conjunct, not an independent mathematical proof or kernel replay. All links pin the inspected revision [9924a353b78b](https://github.com/constantterm/gln/commit/9924a353b78b2920c20fdf585ae0e302d6206451).

## Statement alignment

The [challenge declaration](https://github.com/constantterm/gln/blob/9924a353b78b2920c20fdf585ae0e302d6206451/Challenge.lean#L37634-L37637) and [solution declaration](https://github.com/constantterm/gln/blob/9924a353b78b2920c20fdf585ae0e302d6206451/Results/Main.lean#L132-L137) of `Results.riemann_hypothesis_standard_and_pairs` both include the exact qualified proposition `_root_.RiemannHypothesis` as their final conjunct. This is not merely a lookalike theorem name defined locally in an unfamiliar namespace.

At the [pinned Mathlib revision](https://github.com/leanprover-community/mathlib4/blob/d13f23b723b8a846827a245b89c10fc7d3f11612/Mathlib/NumberTheory/LSeries/RiemannZeta.lean#L183-L186), this proposition says that every zero of the Riemann zeta function other than the negative even integers (and excluding the pole at 1) has real part one half. This direct reference is useful evidence of intended statement alignment for this particular conjunct. It does not align the other conjuncts or independently validate the proof.

## Source-level reading path

| Entry | Observable reduction |
|---|---|
| [Results.riemann_hypothesis_standard_and_pairs](https://github.com/constantterm/gln/blob/9924a353b78b2920c20fdf585ae0e302d6206451/Results/Main.lean#L132-L137) | Supplies the ordinary RH conjunct using `GaussianFoundations.Main.riemann`. |
| [GaussianFoundations.Main.riemann](https://github.com/constantterm/gln/blob/9924a353b78b2920c20fdf585ae0e302d6206451/GaussianModel/Foundations/RiemannHypothesisAndCodes.lean#L9) | Obtains RH from the Weil-bound statement over ℚ via the `.zeta` projection. |
| [GaussianFoundations.WeilBound.zeta](https://github.com/constantterm/gln/blob/9924a353b78b2920c20fdf585ae0e302d6206451/GaussianModel/Foundations/Hecke/Main.lean#L16-L18) | Reduces RH to the Hecke-character result for the trivial character. |
| [GaussianFoundations.Join.weilBound](https://github.com/constantterm/gln/blob/9924a353b78b2920c20fdf585ae0e302d6206451/GaussianModel/Foundations/Assembly/RiemannHypothesis.lean#L14-L18) | Obtains the Weil bound for number fields from `Theta.weilBound`. |
| [GaussianFoundations.Theta.weilBound](https://github.com/constantterm/gln/blob/9924a353b78b2920c20fdf585ae0e302d6206451/GaussianModel/Foundations/Theta/Main.lean#L46-L49) | Uses a flow existence result and the `CodesGiveWeil` interface; the ambient `ChargedBitModelsExist` and implicit instances are important next audit targets. |

A reader can now follow the short connective declarations into the deeper foundational arguments. This path includes textual references and typeclass requirements; it is not the full elaborated proof-dependency graph.

## What remains to audit

1. Obtain actual elaborated constants and axiom closure of the cited result, rather than inferring them from source text. Check the relevant typeclass instances and how their obligations are discharged.
2. Compare the definitions used for the general claims (automorphic forms, local/global correspondence, Weil bounds, motives) to the intended classical formulations, recording any assumptions or nonstandard constructions.
3. Review the mathematical bridge from the constructed codes and flows to the Weil inequality; no judgment of that bridge is made in this trace.

For independent verification results, consult [Andrew Sutherland's GLₙ verification page](https://math.mit.edu/~drew/gln/). Its results and this source-reading atlas serve different purposes.
