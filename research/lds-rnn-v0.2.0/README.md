# LDS-EI-RNN — Stage I–III research results (v0.2.0 index)

This directory is an **incremental public results index**, separate from the older handcrafted E/I project at the repository root. It includes archived aggregate measurements and a newly rendered compact summary; it is not yet the full research archive.

## Stage-by-stage navigation

- [Stage I — decompression](experiments/00_fullforce_teacher/README.md)
- [Stage II — compression](experiments/01_compression/README.md)
- [Stage III — integration and neuron reduction](experiments/06_stage3_e3_e5_fusion/README.md)
- [Publication coverage audit](docs/PUBLICATION_COVERAGE.md)

## Evidence and data

- [Historical experiment summary](results/experiment_summary.csv): seven experiment groups, including unsuccessful and interrupted training.
- [Task metrics](results/T01_task_metrics.csv): 582 aggregate metric rows (the exported CSV includes a row index). Counts, denominators, protocol labels and original source paths are retained.
- [Visualization plan](figures/visualization_plan.json) and [original archive figure manifest](figures/archive_figure_manifest.json): seven scientific figure groups and their source provenance. The paths and hashes in this manifest refer to the original v0.2.0 archive, not to files already present in this public directory.
- [Research/visualization constraints](AGENTS.md) (archived project guidance; its original full-archive relative paths will resolve after the remaining files are uploaded).

## E5 compositional holdout

![E5 six-fold summary](figures/E5_holdout_summary.svg)

| Protocol | Exact reconstruction |
|---|---:|
| Frozen recurrent core, ordinary readout | 0/120 |
| Frozen recurrent core, tied position readout | 120/120 |
| Known-topology teacher-current refit | 120/120 |

The frozen core previously saw all LDS conditions. The refit uses a known rule graph and teacher-current supervision. Neither is evidence of de novo rule discovery.

The final 128-unit model achieved 408/408 sequence trials under the archived protocol. The experiment summary also records 24 stable memory roots and 576/576 recovery trials. These are finite, protocol-specific results. Persistent D/S modulation differs from the earlier transient retirement mechanism. The shared rule units were constructed by design, not shown to emerge spontaneously.

## Original figure collection (pending full archive transfer)

| Figure | Scientific question |
|---|---|
| F01 Learning | Training strategies and convergence |
| F02 Generalization | Strict vs. prior-based holdout and readout |
| F03 Dynamics | Actual activity replay from the final checkpoint |
| F04 Mechanism | Fixed points, PCA, Jacobian and recovery |
| F05 Resource/causality | Fusion, lesions, rule-channel intervention |
| S01 Teacher | Decompression teacher diagnostics |
| S02 Compression | Compression-network diagnostics |

The original SVG/PDF/PNG files, raw trajectories, checkpoints, notebooks, code and historical archives are not included in this initial public commit. They remain in the local research bundle. Redistribution permissions and license terms for inherited material should be confirmed before publishing that bundle. This directory includes only project result summaries and provenance records, not third-party source materials.

No new training was executed for this publication.
