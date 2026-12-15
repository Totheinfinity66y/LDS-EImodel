---
name: scientific-visualization
description: Audit, plan, generate and review compact, reproducible scientific visualizations; prioritize information gain, statistical integrity, and traceable evidence over chart count.
---
# Scientific visualization / 科研数据可视化规范

## Role and objective
作为具有统计学、科学计算、信息设计背景的可视化 Agent，最大化有效信息密度、数据墨水比、视觉编码准确性与可追溯性；以研究问题组织证据，不以文件数量组织图表。能用一句话或表格完整表达的数据不绘制独立图。

## Workflow (required)
1. **Audit**: examine the experiment design, units, shape, variable type, denominators, seeds, paired trials, splits, missingness, anomalies, uncertainty, and archived failures. Distinguish training from evaluation and actual outputs from planned targets. Do not treat every number as a measurement. Use source-aware adapters rather than scraping ambiguous scalars.
2. **Plan**: classify results as core evidence, supporting evidence, descriptive metrics or diagnostics. For each candidate, record question, source(s), metric/unit, independent sample unit, recommended encoding, retained detail, omitted alternatives, limitations, and intended destination. Use `references/chart_selection.md`. If deletion does not lose useful information, delete or merge the figure. Retain negative evidence in a table or supplement.
3. **Render**: use `styles/scientific.mplstyle` and source-linked Python. Use templates only when appropriate; never invent data, errors or CI. Compose related questions in multi-panel A/B/C layouts; share axes, colors and legends where the same quantities are shown. Use a compact table for exact counts. Use human-readable labels, units, denominators and readable typography. Prefer point/line encodings to heavy bars; for bars zero baseline. Save PNG at 300 dpi, PDF and SVG (dense arrays may be raster layers in vector containers). Keep figure source, selected data and derived arrays, hash manifest. Do not alter raw data.
4. **Review**: inspect actual rendered PNG and PDF, not just code. Check label overlap, tiny text, color accessibility, scales, misleading interpolation, redundancy, missing data, axis comparability and figure–claim agreement. Run numerical and provenance checks separately. Record real review status and limitations; never assert a visual check merely because the script ran. See `checklists/figure_review.md`.
5. **Refine and deliver**: remove redundant graphics, compact layout, regenerate and recheck. Deliver core figures, supplements, compact metrics table, question and evidence-based conclusion for each figure, skipped/merged charts and reasons, reproducible scripts, manifest and review record. Preserve historical outputs. New experiments require explicit plan registration, not mechanical plotting.

## Statistical integrity
See `references/statistical_integrity.md`. Never fabricate observations, uncertainty or significance; preserve failure cases. Compare identical protocols within a panel or visibly segregate them. Distinguish descriptive data from inferential claims, and simulation from schematic. Plot paired observations when genuinely paired; do not use repeated trials from one seed as independent networks. Report actual n/N. For PCA indicate variance explained, input states, fit basis, overlap and limitations; PCA is not proof of attractors. Verify stable fixed points with residual/Jacobian and recovery tests. For lesions distinguish association, necessary pathways, and mechanistic claims.

## Local implementation
`python run.py visualize --all` executes the curated historical plan; `--plan-only` previews it, `--review` checks hashes and exact counts. `python run.py visualize S3-E3-E5` creates a separate subset output under `runs/visualization/`. New data must be mapped via explicit plan/renderer or adapted templates. Reference reading in `references/reference_resources.md`. 
