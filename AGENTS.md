# Research constraints

The sole active handcrafted model is [the frozen 136-state Current R4 teacher](handcrafted_ei/teacher.py). Its numerical parameters and architecture are defined in [architecture.md](architecture.md). Do not replace this reference with the former 132-state clock-driven model.

Preserve the original notebook and historical checkpoints and results; any new architecture or training protocol must be versioned in a separate experiment. No hard clipping, central clock, per-position external schedule, or target-derived state writes. A finite LDS stimulus is part of the archived protocol. The observer is not a causal feedback controller. The teacher's partial Dale exceptions and mixed-state limitations must be retained. Distinguish teacher W from C-group trained A_C and distinguish stage-resolved from shared Y readout.

For all training and visualization work follow [research AGENTS.md](research/lds-rnn-v0.2.0/AGENTS.md). Report observed n/N and protocol, distinguish structure-prior refit from de novo generalization, and preserve failed results. Do not silently change original parameters or infer missing data.
