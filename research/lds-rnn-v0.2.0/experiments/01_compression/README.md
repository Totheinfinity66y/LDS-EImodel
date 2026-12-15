# Stage II — LDS compression (56 rate units)

Task: sequential neural position input → L/D/S memory. The four positions follow [L,L+D,L+D+DS,L+2D+DS] mod 6. The teacher uses factor-specific memory and local competition.

Training source: `student.py`, `train.py` and parameter searches. The sensory projection B is fixed; recurrent J and bias b fitted using teacher-current supervision. Three groups of samples: hinted trajectories, autonomous trajectories and off-trajectory/root-neighborhood states (weights 1,1,2); ridge 1e-8. Three student variants and two student-state refits. Training input seed 19, three repeats per condition, jitter and 0.01 noise. Independent test seed 823, ten repeats, jitter and 0.025 noise, delay 100. The saved teacher trajectory archive has X=(24,273,56), u=(24,273,6), roots=(24,56), W/B and neuron parameters. The student checkpoint includes all three learned J/b pairs. The exact augmented training regression matrix can be regenerated from the source.

[Raw result JSON](results.json), [original student training CSV](student_training.csv), [stage II summary figure](../../figures/stage2_compression_summary.svg). Dale student: 24/24 standard, 240/240 jitter, 24/24 long delay, 24 correct stable roots, zero Dale violations. BPTT pilots failed; illegal sequences not fully rejected. 63 factorwise/partial stable states found by finite search are not an exhaustive census.

Original teacher.npz, students.npz, training scripts, raw plots (compression dynamics, validation, real neural input) and S02 original figure remain pending transfer.
