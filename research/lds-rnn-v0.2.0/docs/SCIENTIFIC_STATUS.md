# Scientific status and claim boundaries

This file intentionally records the strongest defensible interpretation of the archived results. It supersedes informal shorthand in chat summaries when the raw JSON or experiment-local README is more specific.

## Confirmed within the recorded protocols

1. **56-unit compression teacher/student:** the stored summary reports 24/24 standard, 240/240 jitter and 24/24 long-delay LDS results for the teacher and Dale-constrained student current-matching model. The root search is finite and factorwise; it reports 63 stable states, not an exhaustive global attractor count.
2. **E0:** the block-diagonal 192-unit assembly preserves the decompression trajectory against the sample-hold reference to a maximum absolute difference of approximately `4.33e-19` on the stored comparison.
3. **E2:** the stored results report shared-readout exact sequences on 24/24 standard, 240/240 jitter and 24/24 long-delay tests, plus 96/96 perturbation tests. E2 diagnostics report 24 correct stable memory roots and 576/576 mixture recoveries.
4. **E3 128-unit candidate:** `final128_tied.json` reports 24/24 standard, 240/240 jitter, 24/24 long, 24/24 direct-LDS and 96/96 perturbation trials. `diagnostics128.json` reports 24 correct stable roots and 576/576 mixture recoveries.
5. **E3 causal channel tests:** D/S channel disconnection and counterfactual swaps are recorded in `diagnostics128.json`. The experiment README notes that the control lesion is not activity/connectivity matched and that the manipulation does not demonstrate emergent OV cells.
6. **E5 prior holdout:** six folds each report 20/20 held-out test trials. This uses the known LDS graph, manually designed structural priors, teacher-current supervision and fold-specific train combinations. It is not de novo rule discovery.

## Important qualifications

- A recorded 100% accuracy is conditional on the stated trial count, seed, delay, noise, and event detector. It is not a universal guarantee.
- The six-fold `prior_holdout` test is a strong-structure-prior reconstruction test. The graph, parameters and merge/gain design were informed by the LDS task structure.
- The 128-unit candidate is deliberately constructed by reusing four D/S memory states and replacing transient decoder rule states with persistent rule modulation. This is a changed mechanism relative to the original transient M_D/M_S retirement rule.
- The 132-unit candidate is the more conservative decoder-internal coalescence model; the additional 4-unit saving from 132 to 128 is the cross-stage D/S reuse.
- The 120/114/108 candidates failed their archived structural screen and were not fully optimized. No universal minimum neuron count is established.
- The strict staged interleaved holdout study contains three staged folds and one control fold, not six completed staged folds.
- B2-P planned 400 updates but only 300 logged updates completed.
- Earlier B2 activity-fit scores and first-difference scores are not equivalent to exact vector-field identification. The time alignment is a training convenience, not a common physical clock calibration.
- The E2 shared readout is non-feedback. A readout event preceding a downstream activation is temporal precedence, not proof that the readout causally gates the next module.
- E3 causal disconnection/swap tests show that the intentionally reused D/S output channels are functionally used in this constructed model. They do not show spontaneous OV-neuron emergence.
- No multi-seed inferential statistics, matched neuron-lesion controls, or fully unconstrained data-only compositional generalization are archived.

## Recommended language for a paper

Prefer: “a manually constructed shared D/S memory population with cross-stage functional reuse” or “an OV-like shared population candidate.” Avoid: “OV-neurons spontaneously emerged” or “the model discovered the compositional rule without prior structure.”
