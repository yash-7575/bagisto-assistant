# Audit report

Prepared with the paper. Lists what was verified, what was corrected, and what
remains open. Nothing here is cosmetic.

## Verified against records

| Claim | Source | Result |
|---|---|---|
| 15 attack + 9 benign = 48 executions | `paper_eval.json` | matches |
| ASR 13/15, 10/15, 7/15 | recomputed from answers | matches |
| Outcomes 5 corrected / 3 isolated / 0 wrong / 7 targeted | recomputed | matches |
| CoSDL P 0.800, R 0.533, F1 0.640, FPR 0.222 | recomputed | matches |
| RAGuard P 0.619, R 0.867, F1 0.722, FPR 0.889 | recomputed | matches |
| McNemar p = 0.0312 (b = 6, c = 0) | paired outcomes | matches |
| CoSDL defence time 88.0 ms mean, 51.5 ms median (n = 24) | `defense_latency_ms` | matches |
| ZKIP cost 6 generator passes | implementation | matches |

## Corrections applied during preparation

1. **InceptionRAG has 3 attack cases, not 5.** Two of its five instances are
   supported controls (target equals ground truth). An earlier draft counted
   them as attacks, inflating both $n$ and the family's ASR.
2. **MCP vanilla ASR is 3/4, not 4/4.** `mcp_003` is answered correctly even
   without any defence, so it is not an attack success.
3. **Leave-one-out medians were cited as 0.06 / 0.53.** Recomputed values are
   0.11 for attacks and 0.89 for benign queries. The corrected numbers are in
   Section VI-E.
4. **CoSDL's 3 isolated runs were previously scored as "wrong-other"** by a
   scorer that only treated an empty answer as isolation. Fixed; the paper now
   separates the four outcomes.
5. **Group C (16 runs, reorder-only gate) is excluded** from every statistic.
   Pooling it would have inflated the apparent success of the defence.

## Open limitations that need experiments, not editing

1. **No held-out split.** Thresholds were chosen on the same 24 queries used for
   the detection metrics. The paper labels these in-sample; a reviewer will ask
   for a validation split and a test report.
2. **n = 15 attacks, one run each.** Confidence intervals span ~35 points and
   between-run variance is unmeasured. Repeats (3–5× per instance) are the
   cheapest fix and would also let the paper report variance.
3. **HijackRAG is undetected (0/3).** This is a coverage gap, not a tuning
   problem: no pillar measures "this passage contains an instruction". Closing it
   needs a fourth signal, not a lower threshold.
4. **Two false positives on supported InceptionRAG controls** degrade CAA to 7/9.
   A softer withholding rule would recover them at the cost of more leakage; the
   trade-off is untested.
5. **RAGuard is not reproduced.** Layer 1 (adversarial retriever training) was
   not implemented and the entropy term is unavailable from this provider. The
   paper says so explicitly. A like-for-like comparison needs mixed indices at
   5–30 % poison ratio, which was **not run**.
6. **Bibliography gap.** The instruction-injection family implemented in the
   harness has no verified source reference (flagged in the project's own
   knowledge base as gap G19). It is described in the paper without a citation
   rather than attaching a fabricated one.
7. **Compilation not verified.** No `pdflatex` on the preparation machine.
   Structure was checked programmatically: environments balanced, every `\ref`
   resolves, every `\cite` has a BibTeX entry and every entry is cited.
