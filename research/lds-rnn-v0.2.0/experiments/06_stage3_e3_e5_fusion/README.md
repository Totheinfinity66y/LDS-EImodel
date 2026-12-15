# Stage III — integration and neuron fusion

E0–E2: preserve trained 56+136=192 recurrent states, train a common six-position + blank observer, adjust limited decoding and cross-population connections by current regression. Earlier ABCD, C1/C2 and B2/B2-P are retained in the original archive; task-only and teacher-guided failures are important negative evidence.

E3: same-type, same-position decoder population coalescence: 192→180→168→156→144→138→132. Further share four D/S rule units between compression and decompression to reach 128. 60 removed units are within-decoder redundancy, four are cross-stage reuse. 120/114/108 candidates fail structural screening; not evidence that smaller trained networks are impossible. The 128 model uses persistent D/S modulation instead of original transient retirement. E3 is structural fusion and readout refitting, not full from-scratch recurrent training.

[Neuron reduction data](neuron_reduction_summary.csv) · [summary figure](../../figures/stage3_neuron_reduction_summary.svg).

E4: 24 stable full-state roots and 576/576 bounded mixture recoveries. D/S projection blockade breaks recall while preserving memory; swapping rule channels yields corresponding counterfactual sequences. These are engineered shared cells, not spontaneous OV neurons.

E5: tied 17-parameter position readout. Ordinary frozen-core readout 0/120, tied readout 120/120, known-topology current refit 120/120. Per fold 20 train conditions and 4 held out; 8,160–8,400 teacher-current samples from train trajectories plus convex perturbations; local ridge 1e-7. Fitted magnitudes anew with known topology/teacher field, no E2/E3 fitted values inherited; not de novo rule learning. [Fold data](prior_holdout_summary.csv) · [holdout figure](../../figures/E5_holdout_summary.svg).

Final 128 model: 408/408 full sequence trials across standard, direct LDS, jitter, long delay and perturbation. Source checkpoints require the 56-unit compression parameters, 72-unit decoder, and persistent shared gate together. Readout has no recurrent feedback. Full per-stage training scripts, candidate weights, fold checkpoints, raw JSONs, and F01–F05 figures/replay data remain in the complete archive pending transfer.
