# Stage I canonical handcrafted R4 teacher

136 recurrent rate states: E[0:66], I[66:132], rule memory[132:136] (D−, D+, S1, S2). Each of eleven modules has six E and six I units, organized as R1/R2/R3/R4 = 1/2/4/4 branches.

The exact frozen dynamics from the training notebook are

$$\tau_i\dot r_i=-r_i+(1-\rho_i r_i)\sigma(a_i[(Wr+b+u)_i-\theta_i]).$$

Teacher bias b=0, W[post,pre], no hard rate clipping. RK4, dt=0.4. Initial state zero; the sole external LDS stimulus drives R1 and the corresponding D/S memory units at amplitude 11 for 16 time units; thereafter u=0. No central stage clock or per-position external gate.

| Stage | E self | I lateral magnitude | own I→E magnitude | E→I |
|---|---:|---:|---:|---:|
| R1 | 23.5 | 11×0.55 | 3.8 | 10 |
| R2 | 18 | 11 | 3.8 | 10 |
| R3 | 22.25 | 11×0.55 | 3.8 | 10 |
| R4 | 27.5 | 11 | 2.375 | 10 |

E/I parameters are specified numerically in [teacher.py](handcrafted_ei/teacher.py). D/S direct rule gate 5.383723201024827; direct feedback from R2/R3 to rule memory −27.595737701966428. Forward connections 7 (R1→R2, R2→R3) and 12.670498804290817 (R3→R4); downstream E excites upstream local I with strength 12.5. Memory self 18, cross-inhibition 10. No added relay I, global tonic I, phase gate, or recurrent Y. E→M and M output are exempt from the original partial Dale constraints; do not claim strict global Dale compliance.

Readout in Stage I is a stage-resolved external observer with activity threshold .32, margin .08 and next-stage peak below .2. It is not a recurrent Y and does not causally trigger transitions. The shared six-position observer belongs to the later integration experiments.

Task target: [L,L+D,L+D+DS,L+2D+DS] mod 6. Target is evaluated after integration, not used to compute recurrent state. Correct terminal requires target R4 >.32, other R4 and upstream E/M <.08.

The original notebook checks 24 target roots but also reports 216/216 mixed initial states leading to multi-active endpoints; these are not all proven stable. Do not claim an exhaustive 24-attractor system. Strong long input can prevent rule retirement. The canonical model is not a new variant.
