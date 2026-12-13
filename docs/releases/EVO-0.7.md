# EVO 0.7 — Repeatable evidence evaluation

Adds paired baseline/candidate measurement comparison with strict finite-positive inputs, equal sample counts, bounded sample sizes, configurable minimum win rate and median improvement, and explicit wins/losses/ties.

The output is descriptive, deterministic, and versioned. It does not calculate p-values, confidence intervals, or causal claims. It cannot verify that measurements are independent, representative, or collected correctly. A result is evidence about the supplied sample only.

API: `evaluate_paired_evidence(baseline, candidate, direction="lower")`.
