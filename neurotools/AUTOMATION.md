# Frozen memory analysis

## Validation plan

Ask “为什么有些网络长时间等待后还能按提示复述，而另一些会失败？” with only the locked student archive, no task list, checkpoint name, analysis flag or expected answer. Commit a manifest of decisions before replay. Inspect the saved outputs independently of task selection. Repeat with weights only, states only and damaged evidence. Never update any network parameters.

## Figure plan

The unit of replication is a trained seed. For each network, use all observed conditions. Compare cue-free trajectories and stable endpoints in a single fitted plane, with axes reporting energy, full-state distances and actual stable-root counts. At matched input backgrounds show signed arrows in a native coordinate slice and quantify out-of-plane drift. Report the full-space derivative and check its projection on observed cue paths. Use the training-delay basis for the cue comparison. Distinguish response to the changing input from spontaneous motion. Give the observed numerator and denominator per delay. Do not infer a global basin volume from a section or count fixed points on a plot. Review PNG/PDF and numerical files independently. Keep incomplete analyses visible.

## 一次调用

在 Python 3.11 及以上版本安装本目录的软件包。选用以下任意入口。默认目录为当前工作目录，所有原始权重只读。

```bash
python -m pip install -e ".[test]"
lds-analyze analyze_dynamics students.npz
```

```python
from lds_tools.api import analyze_dynamics

result = analyze_dynamics(
    "students.npz",
    question="为什么有些网络长时间等待后还能按提示复述，而另一些会失败？",
)
print(result)
```

FastMCP 客户端调用同名工具，参数只需 checkpoint 和可选的 question、seed。已有 12 个单项工具继续独立运行。接入 NeuroLab 后，协调器在 `neuro ask` 收到受支持归档时直接创建同一项研究，依次发送计划、回放、表征、干预、复核和绘图消息。两种入口共享数值实现。

## 数据怎样触发分析

[识别和选择](lds_tools/planning.py)只向方法选择函数传递数据能力、研究问题及是否单独分析截面。能力来自字段与形状检查。方法选择不接收成绩、已知正确答案、模型名、种子、文件名或模型组别。输入适配器需要知道拓扑，才可以执行正确的状态方程。规划采用可审查的确定性规则。综合问题运行所有适用项。明确限定为“只看连接”“只看表征”“只看固定点”时分别收窄范围。新的模型族需要新增方程或数据适配器。

| 数据或能力 | 综合问题下执行的分析 |
| --- | --- |
| WM_Plain_v11 中 `locked_joint_<组别><种子>_work` 的 36 个浮点参数 | 读取 A/B 或 C/D 的冻结方程，回放 24 个条件，保留等待、GO 和行为记录 |
| `states[trial,time,unit]`，各轴至少两个值 | 等权轨迹 PCA，报告前两维能量、90% 维数、有效维数、全空间最小条件距离 |
| 对齐的 `condition`，或者 `lds` | 各条件均值和去除条件公共成分后的几何结构 |
| 24 个完整的起点、方向、步长组合，并有 `lds` 或 `condition_axes="L,D,S"` | 三组边缘化 PCA、主夹角和有方向的投影比例。边缘信号数值为零时保留量级，将相关比较标为未定义 |
| `W` 或已知回路电流 | 连接谱。乘性回路使用每个条件下的局部电流导数 |
| 已知方程，维数不超过 512 | 固定点与慢点搜索、线性化、局部扰动恢复。至少二维时再计算条件场 |
| 对齐的 `go` 或冻结回放协议 | 比较提示前后状态。输入和方程齐全时可进一步核验响应传播 |

替代轨迹字段如 `hidden` 或 `rates` 需要显式给出 `axes`，例如 `"time,trial,unit"`。历史 `x[time,17,24]` 归档需同时提供 `delay,x40,x80,x1000`。通用模型需要方阵 `W[post,pre]` 和支持的 `kind`，可用 `linear`、`rate`、`tanh`、`ei`、`leaky_map`，参数语义沿用 [API](API.md)。单独的 W 不足以指定动力学。仅有观测轨迹时，不会根据轨迹差分冒充网络方程。离散系统报告一步增量，稳定性用更新映射的特征值判断。

## 审查的两道关

1. [独立规则](lds_tools/review.py)从能力和研究范围重新构造必需项。漏排或多排会阻止开始。计划在回放前写入磁盘，后续每阶段检查来源和计划的 SHA-256。
2. [执行器](lds_tools/automatic.py)逐模型重新读取数值文件，检查摘要、形状、正交性、协方差谱、场的投影与面外分量、稳态残差和雅可比差分。冻结实验的场另外逐点重算。图件出齐后再核对结果文件。跳过一个执行角色、修改计划、删除证据、数值核验不通过都会中止成功发布。

`completed` 表示已计算并核验，`not_applicable` 说明不适用，`missing_data` 说明缺少条件或无可识别的量，`failed` 表示计算或复核出错。存在缺项或无可用结果时显示 `partial`。执行失败时检查 `audit.json` 或 `error.json`。审查模块同进程运行，文件摘要用于发现不一致，不能代替对科学假设的判断。

## 12 个冻结模型的复现

使用[已归档的 12 个模型](https://github.com/Totheinfinity66y/LDS-EImodel/blob/70b952a1c10a02c8bf8ab328593044c10d821181/research/lds-rnn-v0.2.0/experiments/custom/WM_Plain_v11/data/students.npz)。把原始 NPZ 保存为 `blind.npz`，无需改动内部字段。为避免 shell 转义差异，下面使用 Python 直接调用。

```bash
python -c "from lds_tools.api import analyze_dynamics as run; print(run('blind.npz','为什么有些网络长时间等待后还能按提示复述，而另一些会失败？'))"
```

命令会返回运行目录。在调用结束之后，对该目录运行 `python examples/verify_frozen.py <运行目录>`。如果通过 NeuroLab 回放，添加 `--bus` 复核 19 条消息。验收脚本使用固定实验的已知校验值和基准结果，独立于调度器，不参与分析选择。自动化回归测试可执行 `python -m pytest -q tests`。

使用 [WM17 方程](lds_tools/wm17.py) 按原始步长 1 回放，每组有 3 个独立种子 43001、43002、43003，每个种子 24 条已见序列。无新增噪声、训练或拟合网络参数。严格成功要求等待期静默且提示后 120 时间单位内四个事件依次正确。结果只衡量同一批条件下的延迟外推。

| 组 | 延迟 40 | 延迟 80 | 延迟 1000 | 每个模型实际抵达的稳定点 | 每个模型的二维投影位置 |
| --- | --- | --- | --- | --- | --- |
| A | 72/72 | 0/72 | 0/72 | 1 | 1 |
| B | 72/72 | 0/72 | 0/72 | 1 | 1 |
| C | 72/72 | 72/72 | 72/72 | 24 | 6 |
| D | 72/72 | 72/72 | 72/72 | 24 | 6 |

对每个模型，用全部 24 条等待轨迹、11 个采样时刻拟合一个公共平面。GO 响应另用延迟 40 的共同基底。稳态归属按完整 17 维无输入演化判断，距离阈值为 1e-5。B43002 需要继续演化到 10000 才满足阈值。任务抵达数与求解器发现的所有根数分别保存。二维重叠不能用来合并稳定点。

条件场固定延迟 40、首个试次的其他 15 个坐标。A/B 使用慢通道 0、5，C/D 使用方向与步长通道。提示前与开启时使用同一状态，撤除时使用演化 16 步后的状态。每个截面 21 × 21 个点，各自保存完整导数、两个显示分量和面外范数比。36 个截面共 15,876 个网格点。A/B 的等待期截面面外比例超过 99.9%，跨组不宜直接比较箭头长度。扰动是局部抽样，未测全局吸引域体积。

[运行前计划](validation/GO12/plan.json) · [逐模型审查](validation/GO12/audit.json) · [逐模型指标](validation/GO12/models.csv) · [跨种子统计](validation/GO12/groups.json) · [验收摘要](validation/GO12/verification.json)
