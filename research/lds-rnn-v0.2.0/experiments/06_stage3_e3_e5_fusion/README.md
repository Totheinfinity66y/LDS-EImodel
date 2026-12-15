# Stage III E0–E2: weight-preserving fusion (actual experiment)

Requirements: Python 3, numpy, scipy, pandas, matplotlib, scikit-learn, threadpoolctl, IPython. Run from this directory:

1. `python fusion.py` (generates train_val.npz, E0 reference and result)
2. `python readout.py` (initial readout search)
3. `python refine.py` (native grid timing alignment)
4. `python full.py` (learn 10 cue gains from training activities; complete continuous simulation)
5. `python continuous_readout.py` (refit shared readout for the full continuous 0.2 grid)
6. `python diagnose.py` (E1 fixed points, independent LDS and perturbations)
7. `python e2.py` (restricted signed current regression, 10 decoder rows only, original compression core frozen, 5% maximum relative old weight change; independent validation/test)
8. `python verify_e2.py` (E2 memory roots, recovery, direct LDS input, timing check)

The archive includes original saved student weights and the source notebook necessary to reconstruct neuron parameters, all measured JSON results, and learned checkpoints. The large regenerated train_val.npz is omitted. All relative paths derive from the script directory or current working directory. E2 candidate and original E1 checkpoint are both retained.

Scope: 24 known LDS combinations, separate trial seeds but no held-out LDS combinations. The 192 rate states evolve together from zero during encoding and delay and are not reset at retrieval in full.py. A single externally supplied 16-unit retrieval pulse gates the C->D projection; no per-item clock, external sequence target, clipping, or label feedback in the state dynamics. E2 is constrained local synaptic-current regression at sampled teacher states, not end-to-end BPTT nor a full dual vector-field distillation. C recurrent weights are frozen; D weights only in the 10 cue rows are partially unfrozen. E2 preserves legacy decoder sign exceptions; do not describe whole system as strictly Dale. Forward interface nonzero count uses abs(weight)>1e-6. Shared readout has 6 positions plus blank, trained using stage readout labels, state-only at inference. Readout is non-feedback and does not enforce causal gating: the standard 24-condition timing test only checks readout precedes the next module reaching activity 0.2. Full continuous standard/jitter/long tests check correct event sequence and timing relative to stage decoder. Perturbations are bounded mixtures of original states, not arbitrary noise. Full continuous test time grid .2 differs from native .4/.5. No neuron merges, bidirectional sharing, or OV evidence yet. E3 is not attempted.
