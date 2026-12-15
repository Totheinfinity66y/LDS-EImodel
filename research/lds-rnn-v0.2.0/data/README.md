# Canonical training data

This directory contains central, named copies of the most reused training inputs. The experiment-local copies remain in place so that historical scripts keep their original relative paths. `data/index.json` records each canonical file's source workspace and SHA-256; `results/provenance_manifest.csv` also checks these central copies.

- `compression_teacher.npz`: 56-unit compression teacher trajectory/parameters.
- `compression_students.npz`: trained 56-unit compression student parameters used by later fusion experiments.
- `decompression_teacher_weights.npz`: archived decompression teacher weights used in offline replay/fusion.
- `stage3_teacher_trajectories.npz`: aligned compression/decompression teacher trajectories for Stage III.
- `compression_teacher_perturbation_trajectories.npz`: autonomous perturbation recovery trajectories generated for B2-P.

These are copies, not transformed datasets. Check the source paths and checksums in `index.json` before using them.
