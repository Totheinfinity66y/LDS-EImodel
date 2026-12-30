# LDS Neurotools

把 [Xie Lab 书单](https://xielab-babellib.github.io/suggested-readings.html) 页首的五类神经动力学分析和序列工作记忆几何分析接到 LDS。可以在 Python、命令行、Codex 或 Claude Code 中复用同一组函数。运行结果留在本地，MCP 只返回小型摘要、文件位置和校验值。

[论文与复现记录](REPRODUCTION.md) · [接口与数组约定](API.md) · [具体数值](figures/metrics.json) · [上游版本](examples/sources.json) · [绘图计划](PLAN.md)

## 0.4 版 · 从研究问题开始

分析等待期、记忆、GO 提示和网络动力学时，将原问题交给 **`analyze_dynamics`**。程序先识别数据和可用方程，再决定需要执行的分析。独立审查会检查漏项、数值和图件。原有 12 个工具继续可用，另增加单独的 `vector_field`。调用单项工具只会运行该项。

[快速使用和适用范围](AUTOMATION.md) · [运行前计划](validation/GO12/plan.json) · [逐模型复核](validation/GO12/audit.json) · [12 个冻结模型结果](validation/GO12/models.csv)

在已安装 Neurotools 且数据位于工作目录时，最短调用如下。

```bash
lds-analyze analyze_dynamics students.npz
```

与 NeuroLab 连接时，直接向原有 `neuro ask` 入口提交问题和归档即可。下文中的旧版命令仍适用于单项研究。

## 0.3 版

新增第 12 个工具 [paper_panels](API.md)，输出 Xie Fig. 2 与 Bondanelli Fig. 1 的独立面板。另附六篇论文的[离线脚本和证据边界](PANELS.md)。公开目录只含代码与说明，本轮原图与网络输出保留在本地。

## 0.2 版

11 个工具共用 Python、CLI 和 FastMCP 接口。增加离散网络映射、时变 Jacobian 连乘及差分校验。固定点图核查高维距离，序位图分开原始条件均值和先验约束。参见[离散模型示例与论文图对照](VALIDATION.md)。

## 从 R4 开始

以下命令适用于 Windows PowerShell。在已有仓库中可以直接切换到分支并进入 neurotools。建议使用 Python 3.12。常规分析无需安装 PyTorch。

```powershell
git clone --single-branch --branch research/neurotools-mcp https://github.com/Totheinfinity66y/LDS-EImodel.git
cd LDS-EImodel/neurotools
py -3.12 -m venv .venv
$python = (Resolve-Path .venv/Scripts/python.exe).Path
& $python -m pip install -e ".[test]" -c tested-versions.txt
& $python -m pytest -q
& $python examples/verify_r4.py
& $python examples/client.py --codex
& $python examples/client.py
```

最后两行分别打印当前机器的 Codex TOML 和 Claude Code JSON。将对应条目合入现有配置，保留原有服务器。生成器不会改动配置。Codex 使用用户目录下的 `.codex/config.toml`，Claude Code 可使用项目级 `.mcp.json`。服务器通过本地 stdio 启动。示例根目录为 LDS-EImodel 仓库根目录，可缩小至专用数据目录。设置后重新加载客户端。

[Codex MCP 配置](https://developers.openai.com/codex/mcp/) · [Claude Code MCP 配置](https://code.claude.com/docs/en/mcp) · [FastMCP](https://github.com/PrefectHQ/fastmcp)

给 Agent 的第一条指令可以直接写成下面这样。

> 调用 analyze_fixed_points，checkpoint 用 research/lds-rnn-v0.2.0/checkpoints/teacher/R4_EI_checkpoint.npz，n_initializations 设为 24。对返回目录中的 arrays.npz 依次调用 local_linearization 和 transient_gain，取 index 0，horizon 20，samples 21。报告漂移、最大实部、峰值增益和图的位置。标明这是从归档根出发的复核。

## 三张图回答什么问题

**稳定的记忆状态能否短时放大扰动？** R4 的 24 个正常条件都能到达相应的稳定终态。对局部线性系统，在整数时间 0 至 20 上，最优增益在第 6 个时间单位约为 3.35。将各分量同时减小 10% 是另一种扰动，24 个终态在 100 个时间单位后均回到距对照小于 0.0001 的范围。最优方向可能超出 EI 状态可行域。图 B 与 C 的曲线因对称性基本重合。

![R4 与独立 FORCE 检查](figures/lds.png)

A–C 使用固定 R4。D–E 来自独立训练的 128 单元三比特 FORCE。24/24 个短时切换通过，600 个初值只检出 6 个稳定固定点。F 是 R4 晚期活动的一阶圆周谐波回归。24 种组合的全位置设计只有 18 个独立对比，少于所需的 20 个。这里的二维结构由谐波模型预先限定，不能据此声称网络自发学出了圆环。

**相同维度为什么能产生不同动力学？** A–C 的二维平均场分别产生离散吸引子、极限环和连续固定点环。空心点标出不稳定原点，叉号标出鞍点。D–F 展示非正规性、兴奋抑制比例与有限时间增益。E 的红线是稳定性边界，白线标出进入放大区的阈值。

![低秩相图与瞬态增益](figures/flows.png)

**改变随机强度、输入或神经元总体分布会怎样？** 前两图展示 Mastrogiuseppe 与 Ostojic 的平均场分支。右图使用 Dubreuil 等人的 512 单元检查点，逐级比较原网络与一次高斯重采样。每个强度只有 50 次选择，曲线接近不能证明两网络等价。

![作者脚本与检查点回放](figures/replay.png)

每张图都有同名 PDF 和 SVG。[全部图表](figures/) 仅包含汇总数据和重绘图。逐点数值通过本地脚本生成。没有在仓库中重新分发作者代码、权重、受限实验数据或本地运行目录。
