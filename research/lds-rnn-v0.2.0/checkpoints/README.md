# Canonical checkpoints

Central copies of key model checkpoints are collected here for easier loading/deployment. The complete experiment workspaces under `experiments/` remain the authoritative provenance records; this folder is a convenience index, not a replacement.

- `teacher/`: original R4 E/I teacher checkpoint.
- `stage3/E0_block_diagonal_192.npz`: E0 block-diagonal reference.
- `stage3/E2_192_candidate.npz`: E2 restricted-fusion candidate.
- `stage3/E3_132_decoder_candidate.npz`: conservative 132-unit decoder candidate; combine with `data/canonical/compression_students.npz` for the complete 192→132 model.
- `stage3/E3_128_shared_decoder.npz` and `E3_128_shared_gate.npz`: shared D/S model components.
- `stage3/E3_128_final_tied_decoder.npz` and `E3_128_final_tied_weights.npz`: final tied-readout components. Combine with `data/canonical/compression_students.npz` and `E3_128_shared_gate.npz` as described in the E3 README.

The final 128-unit model is a deliberately constructed shared D/S candidate. Its persistent rule modulation differs from the original transient M_D/M_S retirement mechanism.
