# 科研可视化：统一工作流 v0.2.0

安装绘图依赖（训练仍使用原来的 requirements-legacy.txt）：

```powershell
py -3 -m pip install -r requirements-viz.txt
py -3 run.py visualize --plan-only
py -3 run.py visualize --all
py -3 run.py visualize --review
py -3 run.py visualize S3-E3-E5
py -3 run.py visualize S3-E3-E5 --output runs/viz-e3
py -3 run.py visualize --review --output runs/viz-e3
```

全量输出 `figures/`，单个 ID 默认写入独立的 `runs/visualization/<ID>`；选择的是与该实验有关的完整图组，图内可能保留其他实验作为对照。`--output` 可指定目录。`--plan-only` 不导入科学绘图库，不写文件；`--review` 仅检查现有产物和原始来源的哈希与准确率算术。历史训练不重新执行，也不覆盖历史文件。F03/F04 需要重新运行保存权重的前向仿真，在临时复制的旧工程中载入代码；输出派生轨迹为 `figures/derived/final128_replay.npz`，包含所有24种标准条件的编码/检索完整128维轨迹、输出概率、固定点、特征值与24组恢复曲线。它不是新的训练数据。

## 如何扩展

1. 读取根目录 `AGENTS.md` 与 `skills/scientific-visualization/SKILL.md`，执行审查；新实验先创建独立目录 `run.py new`。
2. 在 `visualization/plan.py` 加入明确问题、实验 ID、数据路径、理由与局限；在 `visualization/render.py` 写同名绘图函数，用源数据计算指标；不要将历史 JSON 中任意标量自动画图。
3. 新实验需新增适配器后才能被统一入口选择；通用模板在 Skill 中，提供真实 CSV/NPZ 即可使用。通用模板不是自动统计推断工具。
4. 渲染输出、运行 review，人工检查实际 PDF/PNG；保存审核记录。建议用 `--output runs/...` 开发新图，确认后归档。

## 内容与图表取舍

核心图、图注和精简结果见 [`figures/README.md`](../figures/README.md)；`data_audit.csv` 是7组历史文件清单，`visualization_plan.json` 是决策表，`figure_manifest.json` 含源文件和图形的 SHA256。`tables/T01_task_metrics.csv` 是按任务/模型/条件拆分的准确率 n/N 索引，原始 `results/metrics_long.csv` 仍保留所有历史 JSON 指标，不用它来机械生成图形。

本次不生成没有逐试次预测记录支撑的完整混淆矩阵、不生成单点100%柱状图、不把单一随机种子的折数当作独立网络重复、不画虚构置信带、不混合不同训练目标的 loss。若需全量错误结构及跨种子统计，需要另行保存 trial 级数据或训练多个随机种子。

Python/Matplotlib 输出英文图内标签，中文解释集中在图注，便于国际论文/公开仓库。PDF/SVG 保留矢量文字与线条，热图及密集特征值点阵可嵌入栅格层。PNG 300 dpi。旧实验脚本中原始图、权重、数据保持原状。公开仓库许可证仍需作者确认。
