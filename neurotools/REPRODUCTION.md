# 论文复现与核验记录

2026-12-22 · Linux CPU · Python 3.12.16 · 版本见 [tested-versions.txt](tested-versions.txt)。分析范围为 [书单](https://xielab-babellib.github.io/suggested-readings.html) 顶部的五类神经动力学工具和序列几何。书单的 105 条记录还包含课程、书籍、综述和其他实验。本次没有逐条重做这些项目。原始程序运行、方程重写、独立训练和仅方法移植分别记录。

## 本地重建

在 neurotools 目录的新工作副本中使用已激活的 Python 3.12 环境。安装论文依赖后，可选择以下任一方式。完整回放需要 Git、较多磁盘与内存，最大全连接模拟有 7000 个单元。下载命令会访问三个公开仓库并执行指定版本的上游代码。请使用隔离的科研环境。该入口独立于 MCP。

```sh
python -m pip install -e ".[test,papers]" -c tested-versions.txt
python examples/reproduce.py --fetch --all
```

只重建三张主图可以省略 --all。已有本地源码时，把下表前三个仓库的对应版本依次放入目录 0、1、2，用 `python examples/reproduce.py --sources PATH --check` 核对全部源文件，移除 --check 后开始计算。新一轮请另开工作副本，避免与上轮 runs 输出冲突。上游源码只在副本中做兼容修改。每个程序有自己的日志和输出目录，防止重名图覆盖。三张主图、汇总值写入 figures，数组留在 runs。脚本不将数据上传到远程。

验证时通过 GitHub 获取源码和权重，完成源文件校验、各实验分段运行和主图重建。未在此环境用 git clone 从头重跑 --fetch --all。部分回放使用手动的同等兼容修改。下表中的 commit 和 [逐文件 Git blob ID](examples/sources.json) 固定了版本。

| 来源 | 本次运行范围 | 结论边界 |
|---|---|---|
| [Beiran et al. 2021](https://doi.org/10.1162/neco_a_01381) · [作者代码](https://github.com/emebeiran/low-rank2020/tree/54d6ab9e9267d9a4cb39ff7ef1f7a6d6fac50fae) | Fig. 1B、2、3 ABCD / EFGH / IJKL、4、5、6 ABC / DEF / GHI、7 allpanels、8 ABC / DEF、9，共 14 个入口。修复兼容性后均退出成功 | 7 使用保存统计量，未重新跑 long 版。3 的三组平均场独立核对。其他图没有逐像素比对 |
| [Mastrogiuseppe & Ostojic 2018](https://doi.org/10.1016/j.neuron.2018.07.003) · [作者代码](https://github.com/fmastrogiuseppe/LowRank/tree/35211877f641cd16ec239dc07330478d5b118175) | 六组原脚本。自发、输入驱动、辨别、检测、情境辨别、连续吸引子。含 PCA 与连接分析、回归以及绘图 | 自发和输入驱动平均场曲线见 replay。旧脚本存在求解和分组警告，见下文 |
| [Dubreuil et al. 2022](https://doi.org/10.1038/s41593-022-01088-4) · [作者代码](https://github.com/adrian-valente/populations_paper_code/tree/1bb6256f9cd4ebab2650fb03ad2b16f59b09d268) | fig3_rdm.ipynb 全部代码单元，作者模型 rdm_lr_fig2.pt，生成 7 份图。512 单元、rank 1、alpha 0.2、噪声 0.05 | 使用已有权重，单次重采样。未重训或重跑其他任务 |
| [Xie, Hu et al. 2022](https://doi.org/10.1126/science.abm0204) · [作者代码](https://github.com/yaopeihu/Sequence-working-memory/tree/be06cda12dc276ffee96f85a357723974c48c2f7) | 按 getPrincipalAngle.m、getVAF.m、mainlen3.m、bootstrap_vaf_and_principal_angles.m 移植二维几何和分半比较。已知角度、非对称 VAF 和临时 MAT 文件回读测试 | [猕猴数据](https://zenodo.org/records/5739376) 访问受限，未验证原动物数值或执行完整 MATLAB 链。未复现成像、神经网络解码器、联合逼近及解剖聚类 |
| [Bondanelli & Ostojic 2020](https://doi.org/10.1371/journal.pcbi.1007655) | 从 Fig. 2B、C 图注重建模型。2B 用 trace 0、−0.5、−2、−4，det = trace²/4。2C 的连接两行为 (w,−kw)。二维峰值解析计算和矩阵指数奇异值交叉验证 | 独立重绘，数值扫描范围自选。没有从原图提取点位 |
| [Sussillo & Barak 2013](https://doi.org/10.1162/NECO_a_00409) | §6.2 三比特 FORCE 机制复现，轨迹多初值 Q 最小化、局部线性化和鞍点分类 | 原文使用 1000 单元、600 初值，检出 26 个根。此处独立训练 128 单元，未达到相同固定点结构。其余两个任务未复现 |

## 数值记录与限制

- Beiran 的 Fig. 3 使用 diag(1.2,1.6)、对角 1.6 且非对角 −0.8 和 0.8 的矩阵、1.6 倍单位阵。三个 130×100 网格合计 39,000 个位置。与作者 ksol 的逐分量最大绝对差依次为 6.66e−16、8.88e−16、6.66e−16。相图中的实线环为极限环，虚线环为固定点连续集。通过径向方程求半径。作者的有限规模 EFGH 采样有协方差非半正定警告，这部分没有纳入向量场误差。
- Mastrogiuseppe 自发平均场 200 个 g，输入驱动 400 个输入重叠值。保留作者给出的 g=1.796 分色点。中心分支求解中出现 fsolve 达到评估上限、迭代进展缓慢及开方警告。最终保存的 K 和方差数组均有限，不能据此保证每个解收敛。辨别与检测均为 2500 单元。检测在强度 0.2、0.4、0.6、0.9 下，末时刻正读出数分别为 0/12、3/12、10/12、12/12。两端存在空分组，其条件均值没有定义，原绘图有相应警告。情境辨别为 7000 单元，两种情境的两刺激终值分别为 (+0.278, −0.284) 和 (−0.264, +0.290)。连续吸引子为 4000 单元，3 条轨迹。
- Dubreuil 的 1000 个生成试次中，末 200 个用于验证。训练网络和一次高斯重采样均判对 200/200，掩码 MSE 分别为 0.000796 与 0.05312。随机点运动心理测量曲线另外每级 50 次。作者 notebook 将 probs_res 标为 trained、probs_trained 标为 resamp.，这里按实际网络来源重绘。零强度正选择为 26/50 与 29/50。没有跨网络统计推断。
- FORCE 使用 seed 42，随机连接标准差 0.85/√N，三维读出反馈形成秩至多 3 的更新。900 次随机脉冲，步长 0.1，脉冲持续 5 步，每两步做一次递归最小二乘更新。对全部 8×3 种单比特切换，检查起始和 100 步后所有比特的符号，24/24 通过。从这些轨迹无放回抽 600 个初值，最多 120 次函数评估，143 个未通过接受标准，457 个收敛到 24 个不同的根。按不稳定维数 0 至 3 分别为 6、10、6、2。没有把短时正确率解释为 8 个长期稳定记忆。
- R4 使用 [仓库冻结教师](../handcrafted_ei/teacher.py) 的 136 状态、24 个名义条件，输入振幅 11、持续 16，RK4 步长 0.4，终点 160，无附加噪声。来自模拟终点的 24 个解与原求根器在绝对容差 1e−8 内一致。另用原始 NPZ 通过 FastMCP 复核 24 个已知根。仅作内部阶段读出验证，没有训练集划分、学生模型或共享 Y 读出推论。保留 [架构限制](../architecture.md)。谐波回归使用 120 至 160 时段的平均状态，设计没有重复试次，不能进行独立重复的置信区间估计。
- 其他方法只提供通用工具。参数扫描和扰动是跨论文分析。低维活动、低秩连接及低秩权重更新分开计算。没有把 SVD 等同于完成 Schuessler 等人的学习实验。

## 上游兼容与复核

初始 NumPy 和 Python seed 为 42，RDM 另固定 torch seed。上游有自己设种子的脚本时保留作者设置。Beiran Fig. 8 DEF 首次因 v2 赋值前打印失败，去掉该打印。Fig. 9 首次因旧式三维箭头失败，更新景深投影接口。LowRank 的 Python 2 print 改为函数，Arial 替换为 DejaVu Sans。连续吸引子第一次模拟完成后绘图遇到浮点采样数，改为整数 1000 后从刚生成的缓存绘图。RDM 在 CPU 上用 weights_only=True 并关闭外部 LaTeX。所有适配在 [replay.py](examples/replay.py) 中可审查。

有权访问 MATLAB 数据时，在 neurotools 下执行以下命令。weights_pool 为必需字段。可选 weights_pool0 用于分半一致性分析。旧版 MAT 文件有回读测试，v7.3 的 HDF5 数值矩阵入口未用作者文件验证。

```sh
python examples/convert_mat.py /path/to/M1_len3.mat local_weights.npz
lds-analyze serial_geometry local_weights.npz
```

2026-12-22 复核了 flows、replay 和 lds 的 PNG 与 PDF 渲染，调整了固定点谱图图例和相图标注。没有逐张审阅上游全部原始 PDF。17 项自动测试覆盖解析导数、可解固定点、慢点、瞬态放大、低秩投影、方向性 VAF、数据边界、R4 与全部 10 项 stdio 调用。测试环境有一项 anyio 的 pytest 弃用警告。首次 stdio 测试受版本检查的代理依赖影响，已关闭服务器横幅并通过复测。Windows 客户端配置生成后在 Linux 解析校验，未操作用户设备。
