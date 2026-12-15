# Experiment catalog

The machine-readable source of truth is `configs/experiment_registry.json`. Use `python run.py show <ID>` for full metadata.

| ID | Workspace | Role | Status |
|---|---|---|---|
| FF-TEACHER | `00_fullforce_teacher/` | R4 E/I teacher notebook and checkpoint | source/checkpoint only |
| COMP-56 | `01_compression/` | 56-unit LDS compression teacher/student | completed with exploratory BPTT runs |
| S3-ABCD | `02_stage3_abcd_pilot/` | Initial A/B/C/D unified RNN pilot | completed pilot |
| S3-INTERLEAVED | `03_stage3_interleaved_holdout/` | C1/C2 and partial strict staged holdout | partially completed protocol |
| S3-B2 | `04_stage3_b2_teacher_guided/` | Dual-teacher hints, C2 control and B2-P | perturbation run interrupted at 300/400 |
| S3-E0-E2 | `05_stage3_e0_e2_fusion/` | 192-unit weight-preserving fusion | completed |
| S3-E3-E5 | `06_stage3_e3_e5_fusion/` | 132/128-unit structural fusion, causal tests, holdouts | completed with structural-prior caveats |

## Lineage

`FF-TEACHER → COMP-56 → S3-ABCD → S3-INTERLEAVED / S3-B2 → S3-E0-E2 → S3-E3-E5`

This is a conceptual lineage, not a claim that every checkpoint is a direct parent of every later model. The registry records parent links and local README files describe the actual files used.
