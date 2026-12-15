# Canonical handcrafted teacher — Current R4, 136 rate states

This is the only active handcrafted reference. It is a transcription of the **Current R4 teacher** in the archived `R4_EI_fullforce_clean.ipynb`, cells 3 and 6, not the older 132-state externally clocked model. No retraining or retuning was performed.

```sh
python -m pip install -r handcrafted_ei/requirements.txt
OPENBLAS_NUM_THREADS=1 python -m handcrafted_ei.teacher
```

Optional original checkpoint cross-check: `python -m handcrafted_ei.teacher --checkpoint R4_EI_checkpoint.npz`. To regenerate teacher trajectories, use `--output canonical_teacher_replay.npz`. The script verifies the six original array SHA-256 fingerprints before evaluating all 24 conditions and stable target roots. Hashes use little-endian float64 / int64, C-order. Standard integration uses RK4, dt=0.4, 16 model-time-unit LDS stimulus amplitude 11, end=160.

The original notebook is the authority for hint training, four student variants, perturbation and mixed-root analyses. This small implementation regenerates the fixed teacher, not the trained C student. The original notebook and binary checkpoints remain pending upload; do not claim that this script reproduces training by itself.

See [architecture](../architecture.md), [provenance audit](../docs/TEACHER_ALIGNMENT.md), and [Stage I experiment](../research/lds-rnn-v0.2.0/experiments/00_fullforce_teacher/README.md).
