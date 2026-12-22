# Analysis plan · 2026-12-22

Source audit and questions for new analyses. No historical figure is replaced.
All panels are descriptive. Parameter values, time samples and conditions are not independent trained networks.

| Question | Source, unit and display | Scope and limits |
|---|---|---|
| Can stable dynamics amplify inputs? | Bondanelli & Ostojic Fig. 2B, C. Peak Euclidean norm ratio by nonnormality and E/I coupling. Curves and heatmap with stability boundary. | Linear model, no inference from grid density. |
| Which flows follow from overlap structure? | Beiran Fig. 3 scripts. Shared κ plane, flow and speed for three Gaussian overlaps. | Mean field, no random finite network uncertainty. |
| Can the author's trained network and Gaussian resample be distinguished? | Dubreuil Fig. 3 RDM notebook and 512-unit checkpoint. Positive choices per 50 generated inputs at each coherence, paired inputs. | One checkpoint, one resample. Retain exact counts and correct legend by source variable. |
| How does spontaneous activity change with disorder? | Mastrogiuseppe 1_Spontaneous/main_mf.py. Plot solved mean and variance branches against g. | Numerical continuation, not stability certification. |
| What survives switching off the cue? | handcrafted_ei/teacher.py. All 24 conditions, stage-resolved outputs, post-cue terminal drift, local gain and perturbation recovery. | Canonical R4, deterministic nominal protocol, mixed states and partial Dale exceptions remain possible. No shared Y or generalization claim. |
| How much do serial-position planes overlap? | Xie & Hu getVAF.m and getPrincipalAngle.m applied to labeled rank weights. Cumulative variance and directional projection table or heatmap. | Never treat tied or deficient planes as evidence. No animal data imputation. |
| Can we recover saddles as well as attractors? | Independent three-bit continuous RNN benchmark. Locations and linear stability in three memory coordinates. | Method control only. |

Original script replays stay local. Publish compact regenerated panels and numeric records. Merge redundant spectra and raw traces into downloadable arrays. Preserve failures in the replay log.
