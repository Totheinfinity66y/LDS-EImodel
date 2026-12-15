# LDS-EI-RNN Research Repository

This repository consolidates the prior LDS compression/decompression RNN experiments, source notebooks, teacher/student weights, training scripts, logs, and evaluation JSON files. See the Chinese-first [`README.md`](README.md) for the full experiment map and scientific caveats.

Quick start: `python run.py list`, `python run.py validate --hashes`, `python run.py summary`, `python run.py plan S3-E3-E5`. The manager is standard-library only; legacy experiments require `requirements-legacy.txt`.

No license is assigned yet. Confirm redistribution rights before adding a public reuse license.

## v0.2.0 visualization layer

See [visualization guide](docs/VISUALIZATION.md), [figures and interpretation](figures/README.md), and [scientific-visualization skill](skills/scientific-visualization/SKILL.md). Install `requirements-viz.txt`, then use `python run.py visualize --plan-only`, `python run.py visualize --all`, `python run.py visualize --review`, or `python run.py visualize S3-E3-E5`. Historical assets are immutable; a checkpoint replay creates new derived arrays, not new training results.
