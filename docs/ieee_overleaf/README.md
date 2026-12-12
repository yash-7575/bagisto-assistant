# CoSDL — IEEE conference paper source

Overleaf-ready source for *CoSDL: Collaborative Signal Detection for Distributed
Knowledge Poisoning in Retrieval-Augmented Generation Systems*.

## Upload

1. Zip this folder (`ieee_overleaf/`) and upload it in Overleaf, or copy the
   folder into an existing project.
2. Set `main.tex` as the main document (Overleaf usually detects it).
3. Compiler: **pdfLaTeX**. Bibliography is handled by BibTeX.
4. Build order if you compile locally:

```bash
pdflatex main
bibtex main
pdflatex main
pdflatex main
```

## Layout

```
main.tex                      IEEEtran conference paper
references.bib                verified bibliography
tables/supplementary_tables.tex   appendix tables, \input by main.tex
figures/*.pdf                 vector figures used by main.tex
figures/*.png                 300 dpi previews of the same figures
supplementary/reproducibility_notes.md
supplementary/audit.md        discrepancies and open limitations
```

## Figures

Seven figures, all generated from the recorded experiments
(`docs/paper_eval.json`, `docs/ragguard_raw.json`) by
`cosdl/baselines/ieee_figures.py`:

| File | Content |
|---|---|
| `architecture.pdf` | decision-flow schematic (no data) |
| `asr_comparison.pdf` | overall ASR, three arms |
| `family_comparison.pdf` | ASR per attack family |
| `outcome_distribution.pdf` | corrected / isolated / wrong / still-targeted |
| `risk_distribution.pdf` | $R_\mathrm{CoSDL}$ for attack vs benign |
| `precision_recall.pdf` | threshold sweep, in-sample |
| `decision_flow.pdf` | policy action per family |

## Notes before submission

- The paper reports **preliminary** attack rates (one run per instance) and
  **in-sample** detection metrics. Do not relabel them.
- RAGuard is a **partial** baseline: ZKIP only, $\lambda=0$, untrained retriever,
  majority-poisoned regime. It is not a reproduction.
- No held-out split exists. Reviewers will ask.
- `pdflatex` is not installed on the machine where this was prepared, so
  compilation was **not verified locally**. Structure was validated
  programmatically (balanced environments, resolved references, citation keys).
