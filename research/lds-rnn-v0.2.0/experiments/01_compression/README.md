# LDS compression experiment
Run from this directory with Python 3, numpy, scipy, pandas, matplotlib, threadpoolctl, IPython; torch is only needed for BPTT pilots.

```
python train.py
python refine.py
python audit.py
python student.py
python extra.py
python bptt.py
```

The first three scripts search teacher parameters and select single-winner competition. `student.py` fits three student variants using teacher current matching; `extra.py` validates input withdrawal, order tests, mixed states and terminal factor geometry. The two source files are the prior decompression notebook and weights, used exclusively for offline neural activity replay. Paths are relative to the script directory. `results.json` contains measured results. The successful student uses fixed input mapping B, trainable J and b; the teacher current supervision includes direct W x on off-trajectory states. It is not task-only learning. The pilot `bptt.py` completed two runs (one initialization each). `bptt_balanced.py` is an additional exploratory script: the first 450-epoch task-only run finished with 0/24 LDS, 12/24 L, and 0/96 jitter LDS; the remaining runs were interrupted by execution timeout and are not reported as completed. The teacher and student contain 63 distinct stable states found from factorwise seeds including partial combinations, not an exhaustive catalog. Two-winner equal-activity challenges lose the conflicted factor rather than resolving to a single winner. Illegal sequences are not fully rejected. No integration of the compressor and decompressor into a common trained network, and no OV neuron analysis.
