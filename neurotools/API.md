# 调用和数据约定

## 一个模型，三种入口

在安装包后，以下命令从仓库根目录运行。Python 函数和 MCP 同名同参数。CLI 需要另加参数时用 `--params` 提供 JSON 对象。

```python
from lds_tools.api import analyze_fixed_points, local_linearization, transient_gain
file = "research/lds-rnn-v0.2.0/checkpoints/teacher/R4_EI_checkpoint.npz"
report = analyze_fixed_points(file, n_initializations=24)
roots = report["directory"] + "/arrays.npz"
print(local_linearization(roots, index=0)["summary"])
print(transient_gain(roots, index=0, horizon=20, samples=21)["summary"])
```

```sh
lds-analyze analyze_fixed_points research/lds-rnn-v0.2.0/checkpoints/teacher/R4_EI_checkpoint.npz --params '{"n_initializations":24}'
```

启动服务器可执行 `lds-mcp` 或 `python -m lds_tools.server`。仅面向可信本机项目。输入必须是 `LDS_ROOT` 下已有的相对路径，缺省根为进程工作目录。禁止路径上跳、越界符号链接和 pickle 数组。NPZ 解压前按目录记录检查 512 MiB 上限。密集求解以中小网络为目标。每次调用产生独立的 `runs/lds-tools/<id>/`，其中包含 report.json、arrays.npz、plot.png、plot.svg、plot.pdf。报告保存输入 SHA-256、参数、摘要及输出校验值。MCP 不执行 notebook、外来脚本或任意 Python。

## 11 个接口

第一参数统一是 `checkpoint`。下表使用 n 个状态、p 个序位、s 个空间位置。所有下标从 0 开始。

| 工具 | 关键参数与额外输入 | 主要输出 |
|---|---|---|
| analyze_fixed_points | n_initializations=100、seed=42，优先抽 starts、roots、states | 去重后的 points、point_type、residual、drift、stability、unstable_dim、eigenvalues，逐初值 group、status、nfev、optimality 和 attempt_speed |
| local_linearization | index=0，按 points、roots、starts、states 顺序选取 | jacobian、drift、右特征向量列 directions 和衰减 timescales |
| transient_gain | index=0、horizon=10、samples=51 | 各时刻的最大奇异值、峰值时刻的最优输入方向和输出方向，固定方向的实际线性响应。连续模型另有对称部分最大特征值 omega |
| time_varying_gain | trial=0、start=0、steps=10，要求 leaky_map 的 states、stimuli、U | 真实输入下的有序乘积、冻结对照、固定方向、差分与回放误差 |
| parameter_sweep | values 为数值列表，有 direction[n] 时改变固定输入，否则缩放 W | 每步结果以序号为前缀。采用参考连接矩阵的第一左奇异向量、跨单元方差与根计数 |
| perturbation | delta[n] 和或 delta_W[n,n]，index、horizon、samples | 成对非线性轨迹和欧氏距离。仅状态扰动另存包含常数漂移的 affine 近似 |
| low_rank_analysis | rank=2，field 为 W 或 update。后者须显式提供训练前后之差 | 奇异值、累计平方能量、相对截断误差、M、N 和 overlap。仅同时间常数的 tanh 模型支持一、二阶截断相图 |
| population_flow | sigma[P,2,2]，可选 variances[P,2,2] 和 fractions[P]。extent=1.3 | 200 点 Gauss–Hermite 积分的二维零均值高斯群体平均场 |
| fit_populations | features[n,d] 每行是同一神经元的联合载荷，components=2、seed=42 | 全协方差 GMM、后验、BIC、收敛标记和一次重采样。需另行验证重建网络表现 |
| serial_geometry | weights_pool[n,p×s] 或 activity[试次,n] 与整数 labels[试次,p]，items=6 | 主角度、方向性 VAF、每序位各 PC 解释率、二维坐标、基、PC2/3 简并标记 |
| trajectory_pca | states[试次,时间,n]，可选 reference，subtract_condition_mean 和 align_at | 基于统一参考的 scores、显示用 display、投影基和方差解释率。平移仅影响显示 |

## 状态方程

矩阵按突触后 × 突触前排列。全部是连续时间，b 是偏置加分析时冻结的外部输入。默认 b=0、tau=1。除带完整响应参数的 EI 档案外必须显式给出 Unicode 标量 kind。使用 NPZ 的 W 字段，不自动选择 trained_A 至 trained_D。

| kind | tau 乘以状态导数 |
|---|---|
| tanh | W tanh(x) + b − x |
| rate | tanh(Wx + b) − x |
| linear | Wx + b − x |
| ei | (1 − rho × x) × sigmoid(gain × (Wx + b − theta)) − x。必须提供 tau、rho、gain、theta |

固定点搜索最小化漂移平方范数的一半。默认漂移二范数 ≤ 1e−8 记作根，≤ 1e−4 且局部优化收敛、最优性小于 1e−8 记作慢点候选。按距离 1e−5 在同类内去重。group 为 −1 表示拒绝。EI 越界解被拒绝。Jacobian 最大实部位于 ±1e−8 之间记为临界，慢点不赋予稳定性。稳定模态时间尺度为 −1/Re λ，其余用无穷值占位。根数是本次搜索的下界。扫描复用前一步解，但没有做严格的分岔延拓。

初值不足时有放回抽样。若希望寻找新根，请提供覆盖刺激和延迟阶段的 starts，避免仅对归档 roots 重复抽样。瞬态分析固定一个 Jacobian，逐时刻最大化方向，不能替代沿非平稳轨迹积分变分方程。低秩流形使用 W = M Nᵀ/n、x = b + Mκ，截断后的方程只描述近似连接。群体平均场的 sigma 为 E[nᵢmᵢᵀ]，variances 为 E[mᵢmᵢᵀ]。

## 序位几何

对各序位的 n×s 系数块分别跨项目中心化并拟合二维 PCA。最小主角度取两基交叉乘积首个奇异值的反余弦，以度为单位。VAF 第 i 行第 j 列是序位 i 的二维重建投到序位 j 平面后的能量比例，分母是序位 i 的二维重建能量，通常不对称。可选 weights_pool0[n,p×s,2,重复数]，输出 between[重复数,p,p,4] 与 within[重复数,p,4]。末维依次是两个主角度、正向和反向 VAF。between 使用第一半数据，within 比较两半同序位。

R4 例子先在 neurotools 下执行 `python examples/r4.py`，再在同一目录执行下面的 Python。若 LDS_ROOT 已设为仓库根目录，给路径加上 neurotools/ 前缀。

```python
from lds_tools.api import serial_geometry, trajectory_pca, perturbation
path = "runs/r4.npz"
print(serial_geometry(path, harmonic=True)["summary"])
print(trajectory_pca(path, subtract_condition_mean=True, align_at=40)["summary"])
print(perturbation(path, index=0, horizon=100)["summary"])
```

默认多变量回归拒绝不可辨识设计。harmonic=True 显式改用每序位两个圆周预测量，需试次数据。R4 的 8 列谐波设计满秩。图中的序位平面受到模型先验约束。轨迹 PCA 面向同单位记录，参考集和目标集必须共享神经元坐标。跨条件减均值按试次等权，非平衡数据应先做条件平均。共同参考用于可视化，预测评估前应按训练集拟合并冻结全部预处理。

## 离散网络

显式指定 kind="leaky_map" 和标量 alpha，满足 0 < alpha ≤ 1。稳定性按完整一步映射的谱半径与 1 比较，时间以整数步为单位。详见[接入示例、数据字段与逐图说明](VALIDATION.md)。
