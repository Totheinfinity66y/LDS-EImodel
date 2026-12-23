# 实验数据接入与读图核对

v0.2 让连续时间网络和离散泄漏网络使用同一组入口。固定点与稳定性、任务驱动响应和零输入回放是三个不同问题。模型的时间约定需要显式给出。

## 最小的离散网络示例

在安装包后的目录运行。以下数组只用于演示接口，真实分析请改用实际网络输出和未改动的刺激。固定输入的工具取 b 作为恒定驱动，如需非零恒定刺激，应预先折入 b。时变工具直接使用原始 b 和逐步刺激。

```python
import numpy as np
from lds_tools.api import analyze_fixed_points, local_linearization, time_varying_gain
rng = np.random.default_rng(42)
n = 12
alpha = .8
W = rng.normal(size=(n, n)) / np.sqrt(n)
U = rng.normal(size=(3, n))
b = np.zeros(n)
stimuli = rng.normal(size=(4, 16, 3))
states = np.zeros((4, 17, n))
for t in range(16):
    h = states[:, t]
    states[:, t+1] = (1-alpha)*h + alpha*np.tanh(h@W.T + stimuli[:, t]@U + b)
np.savez("map.npz", W=W, b=b, U=U, alpha=alpha, kind="leaky_map",
         states=states, stimuli=stimuli, starts=states[:, 8])
fp = analyze_fixed_points("map.npz", n_initializations=4)
if fp["summary"]["fixed"]:
    print(local_linearization(fp["directory"] + "/arrays.npz")["summary"])
print(time_varying_gain("map.npz", trial=0, start=4, steps=12)["summary"])
```

- W 的行对应接收单元。对于 h @ A @ B 的实现，保存 W = (A @ B).T。U 是输入通道 × 单元，stimuli 是试次 × T × 输入，states 是试次 × (T+1) × 单元。h[t] 位于 u[t] 之前。go 可选，为第一次 GO 的输入索引。
- 仅对离散模型，固定点优化用 F(h)−h，局部谱和增益使用 DF。按单位圆判定稳定，稳定时间尺度为 −1/log|λ|。冻结增益与扰动按每个整数步计算，不用 samples 插值。瞬态峰值取采样网格最大值。
- time_varying_gain 使用有序乘积，另存冻结对照、固定方向响应和双侧差分。若前向状态与输入错位则报错。最多 500 步、512 单元，步数乘单元数平方不超过 1600 万。为获得可靠的差分验证，建议保留双精度原始状态。数值误差与窗口长度有关，需查看 fd_error。
- 序位平面使用同一度量，但各自旋转。harmonic=True 施加圆周先验，二维拟合能量不能解释真实项目均值。observed_fraction 分母是各序位原始中心化项目均值能量。empirical_energy 是直接对这些均值做 PCA 后的能量比例。它们都不能排除项目间的条件混杂。查看 by_rank_rms，弱信号也能产生高比例。没有 weights_pool0 就不能画经验分半分布。
- 带 states 的离散网络在 low_rank_analysis 中额外提供全维映射的二维经验截面。offplane 为网格上正交残差与全漂移的 Frobenius 范数之比。population_flow 独立处理连续时间高斯理论场，可选 m、n 两个 N×2 数组生成有限载荷对照。需满足 n.T @ m / N = sigma，比较前核对零均值及二阶矩假设。鞍点与稳定点来自有限多初值数值求解，临界点可能属于连续集。
- fit_populations 默认对任意二维 features 拟合高斯混合并保存重采样。针对标准 17 通道 LDS 布局可自动重放严格窗口。调用需提供 kind、alpha、features、rank、stimuli、lds、target、delay、outputs、mode 和 o。features 以神经元为行，列依次为 M、N、U.T、b、O，满足 W=M@N.T/N_units。lds 是试次 × 3 的零起始类别，target 是试次 × T，6 表示空白，outputs 是未归一化读出，mode 为 C、D 或 I。先检查重建误差与联合置换，再报告 12 次抽样。仅适用原任务时序，其他任务请自行定义行为评分。

## 对照的原图

| 原文 | 核对的问题 | 适用范围 |
|---|---|---|
| [Sussillo & Barak · Fig. 3](https://web.stanford.edu/class/cs379c/archive/2016/calendar_invited_talks/articles/SussilloandBarakNC-13.pdf) | 根、轨迹和不稳定方向是否在共同坐标内 | 投影不唯一，核对高维距离 |
| [Bondanelli & Ostojic · Fig. 1–2](https://doi.org/10.1371/journal.pcbi.1007655) | 固定输入、增益上界与稳定性 | 非线性与时变传播为应用扩展 |
| [Xie 等 · Fig. 2](https://www.cns.nyu.edu/wanglab/publications/pdf/xie.science2022.pdf) | 旋转平面、主角度与 VAF | 受约束模型和原文分半比较应分开 |
| [Beiran 等 · Fig. 3](https://pnicompneurojc.github.io/papers/Beiran%202021.pdf) | 速度、方向、根与平均场 | 二维封闭系统和全维截面分开 |
| [Mastrogiuseppe & Ostojic · Fig. 1–2](https://pnicompneurojc.github.io/papers/Mastrogiuseppe%202018.pdf) | 群体统计与轨迹 | 改变全 W 不等同于改变随机分量 |
| [Dubreuil 等 · Fig. 3–4](https://pmc.ncbi.nlm.nih.gov/articles/PMC9284159/) | 联合重采样能否保持行为 | 以本任务严格评分代替原文任务，不能直接比较准确率 |

表中是方法对照。原论文截图、私人检查点和实测输出不随包发布。
