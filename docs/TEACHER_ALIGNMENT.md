# Handcrafted reference alignment audit — 2026-12-15

## Source of truth
Research archive LDS-EI-RNN-Research-v0.2.0.zip:
- experiments/00_fullforce_teacher/R4_EI_fullforce_clean.ipynb (cells 3 and 6; Current R4 teacher)
- checkpoints/teacher/R4_EI_checkpoint.npz; archive file SHA256 3e3681555d17452a8949717d38d634af174d9113af90d14ffd06ee37860b61fc.
- experiments/05_stage3_e0_e2_fusion/compression/source/decompression_weights.npz (same exported source also in Stage II, ABCD and E3–E5); file SHA256 578d73fb2de51da1000b4c2b2728b3b5a03b3ad41be22e22b01ad2a52c9360bd.

## Comparison
| Property | Removed public model | Actual teacher |
|---|---|---|
| States | 132 (81 E, 51 I) | 136 (66 E, 66 I, 4 memory) |
| Activation | bounded ReLU / Euler | saturating sigmoid WC / RK4 |
| Timing | external phase clock | single finite LDS cue, autonomous transitions |
| Gates | E_gate_D/S/34 | direct memory-to-position projection |
| Inhibition | tonic I, relay decay I, retire I | per-module 6 I, direct R2/R3-to-memory feedback, downstream E-to-upstream I |
| Readout | 6 recurrent Y units | stage-resolved external observer |
| Dale | strict column signs | partial Dale exceptions in memory connections |
| R4 | shared generic weights | stage-specific R4 self 27.5, own inhibition 2.375 |

Prior code was inspected at commit ae25eca01ff2b6677428673155e39911c756d55f (handcrafted_ei/model/ei_network.py, model/connectivity.py, config/baseline.yaml and architecture.md). It is not the Stage I teacher. Its model-specific findings cannot be reused as this teacher's results.

## Numerical checks performed on the original notebook/checkpoint
All seven arrays W, theta, tau, gain, rho, conditions, roots are exactly equal between the Stage I checkpoint and the Stage III exported source. The trained_C array is exactly equal to A_C, the actual E0/E2 integration input in fusion.py. W has 1028 nonzero edges and SHA256 (float64 little-endian, C-order) 34291ab1a5bf53d39680501faeeb42f9230c21891f5bbe5f64ac1062e60c9497.

Executed original notebook cells 3 and 6 locally: rebuilt W, theta, tau, gain, rho exactly match checkpoint; 24/24 staged task, 24/24 terminal, 24 target stable roots. Maximum absolute difference of regenerated roots vs checkpoint: 1.0408340855860843e-17. This is source replay, not new training. The published transcription includes an executable fingerprint/behavior/root self-test. The original notebook and binary assets have not yet been transferred.

## Cleanup scope
Replaced handcrafted_ei/ and root README, architecture and AGENTS. Removed the obsolete todo and old model-specific artifacts (local_fixed_points_v2, neural_paper_figures_v1/v3, neural_representation_v2, paper2agent_reproduction, phase_portraits_v2), old audit tree, and clearly identified old protocol/figure/representation docs from the active branch. Old version remains retrievable through the parent commit. Unrelated papers, tools, and utility folders were retained. The separate private E-I-MODEL repository was not altered.

## Scientific limits
The original teacher is not strict Dale globally, has no recurrent Y, and contains additional mixed-state endpoints. Do not claim proof of exactly 24 total attractors. Stage III trained C student and later merged models are distinct from the handcrafted teacher.
