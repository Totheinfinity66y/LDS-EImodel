# Agent instructions — LDS-EI-RNN

## Research invariants
- Preserve historical `experiments/`, `archive/`, canonical data and checkpoint provenance. Never overwrite archived measurements or replace failed runs with successful runs. New trials live under `runs/`; use `run.py new` and `archive-run`.
- Rate E/I dynamics; no `np.clip` or equivalent activity/weight hard clipping; no central clock or per-position external schedule. A single retrieval cue may be used only where specified. A loss mask is not a network input. Do not imply that a readout causes a transition merely because it precedes it.
- Distinguish independent compression, independent decompression, joint reconstruction, time-window accuracy, event accuracy, and internal staged decoding. Separate seen-condition trial generalization, strict combination holdout, frozen-core readout holdout and known-topology refit.
- Report actual n/N, seed, split, delay/noise protocol, failed or interrupted runs, teacher information and whether topology was given. Do not claim spontaneous OV emergence or universal 100% generalization from E3/E5.

## Scientific visualization (mandatory)
Read `skills/scientific-visualization/SKILL.md` before any figure creation. Audit → plan → render → review; write a question-led plan before drawing. Choose text/tables over charts for isolated scalars and redundant counts. Preserve negative evidence. Use the curated `visualization/plan.py` and `visualization/render.py` for historical figures; extend them with an explicit new source adapter for new research questions rather than automatically plotting every numeric column. `python run.py visualize --plan-only` previews the current plan. See `docs/VISUALIZATION.md` for commands. Every figure must have source paths, metric definitions, limits, and real-data provenance. Automated checks never replace visual inspection of rendered outputs.
