# LDS800 · 低秩 RNN 的训练与延迟外推实验

这是独立的 v0.3.0 实验。输入和标签在本地按 24 种三元组生成，无需下载数据或旧权重。所有任务均从头初始化。历史的 136 状态 E/I 教师模型、教师权重 W、训练所得 A_C 及结果保持原样。本目录训练 90 单元 tanh RNN，不施加 Dale 约束，未使用教师轨迹或教师权重。

| 清单 | 压缩 C | 解压缩 D | 整合 I | 总数 | 随机种子 |
|---|---:|---:|---:|---:|---|
| [开发实验](plans/dev80.csv) | 16 | 32 | 32 | 80 | 81–84 |
| [秩与初始化](plans/rank720.csv) | 200 | 210 | 310 | 720 | 201–210 |

这里列的是预定任务数量。仓库没有附上这批训练的实验结论。数学定义与对照范围见 [PROTOCOL.md](PROTOCOL.md)。

## 超算快速开始

在登录节点的共享目录解压 ZIP 后，进入 LDS800。若从 GitHub 下载整个仓库，请进入 research/lowrank-v0.3.0。工作目录、Python 路径及输出目录都必须对计算节点可见。需要 Linux、Bash 和 Slurm。使用单进程 CPU，每个任务仅一个 BLAS 线程，无需 GPU、编译器、pandas 或 PyTorch。

**已有 Python 环境**　加载带 NumPy 和 SciPy 的模块或激活虚拟环境，然后执行下面两行。推荐 CPython 3.12、NumPy 2.3.5 和 SciPy 1.17.0。其他版本先通过预检，整批使用同一环境。

```bash
bash run.sh check
bash run.sh dry all
```

**ZIP 离线安装**　随 ZIP 提供官方二进制 wheel 文件，适用 Linux x86_64、glibc ≥ 2.27、CPython 3.12 和带 pip 的 venv。先加载 Python 3.12 模块，再执行下面两行。prepare 会校验文件、建立 .venv、离线安装和检查。进入新终端后 run.sh 会自动使用此目录的 .venv。请勿在创建环境后移动安装目录。

```bash
bash run.sh prepare
bash run.sh dry all
```

**从 GitHub 获取依赖**　仓库只保存依赖清单与校验值。若登录节点可联网，使用 Python 3.12 执行以下步骤。也可以在相同平台联网下载 wheel，带到集群的 wheelhouse 目录后运行 prepare。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
bash run.sh check
```

如站点要求分区、计费账户、QoS 或共享临时盘，先将 site.env.example 复制成 site.env，按站点要求填写。留空时沿用 Slurm 默认值。LDS_PYTHON 仅用于已有的外部环境，优先于 .venv。可用 LDS_OUT 指定独立结果根目录。不要将私人站点配置提交到仓库。

## 提交

check 和 dry 都不会申请资源或更新参数。dry 显示的 DRY 编号仅用于检查依赖。以下 submit 命令才会真正提交。任选一种方式，避免向同一个结果目录重复排队。

```bash
# 方式一，先提交开发组
bash run.sh submit dev80
squeue -u "$USER"
bash run.sh summary dev80

# 检查开发组后再提交固定协议的秩搜索
bash run.sh submit rank720
```

```bash
# 方式二，一次排入两批，开发组汇总结束后自动进入搜索组
bash run.sh submit all
```

默认每项分配 1 个 CPU 核、2G 内存、3 小时上限，最多 64 项同时运行。数组按 96 个任务一块依次提交，最后自动汇总。800 个任务共 9 个计算数组和 2 个汇总作业。若站点允许一次提交较大数组，可设 LDS_CHUNK=720。若限制队列中的总任务数，用 --ids 分批提交。更改并发不减少排队任务总数。

```bash
# 仅预演一个小批次。编号为 CSV 的 array_id，从 0 开始
bash run.sh dry dev80 --ids 0,8,24
# 仅在需要实际跑这三项时执行
bash run.sh submit dev80 --ids 0,8,24
```

--ids 使用逗号分隔的全局行号，不支持区间。任务脚本把块偏移与局部 SLURM_ARRAY_TASK_ID 相加。日志文件名中的数组下标是局部下标，日志首行包含全局行号。不要单独 sbatch slurm/task.sbatch。提交器会设置解释器、工作目录、日志目录和偏移。

各块通过 afterany 串联，部分任务失败也保留后续任务和汇总。submit all 不根据开发成绩改写搜索方案，也不会因为前一组失败而阻断后一组。若需要人工验收后再跑，请采用方式一。完整批次汇总程序发现未完成任务时写出 CSV 后返回状态 2。--ids 子集只汇总当前已有结果。

## 查进度、续跑和回放

```bash
bash run.sh summary all --quick
bash run.sh summary all --require-complete
bash run.sh dry-retry dev80
bash run.sh retry dev80
bash run.sh retry rank720
```

- summary 可随时运行。默认校验结果指纹与各文件 SHA-256。--quick 跳过文件内容的哈希检查。没有结果时，ledger 会列出缺失任务，不能把它们视作训练失败。
- 仅在原作业已退队后使用 retry。它会重提缺失、异常和中断任务，跳过已完成任务。相同作业目录由文件锁保护，要求共享文件系统支持 flock。阶段结束后原子保存检查点。中途退出会从最后完成的阶段恢复，当前未完成阶段从头重算。保留错误日志。损坏、源码或计划指纹不符时停止，请另设 LDS_OUT，并保留原目录。
- 训练中不要修改代码或清单。plans.py 从开发清单重建 rank720.csv。两张表均锁定验证。改动协议请另建版本。所有路径均以本目录为基准。
- 仅重新评价时，调用下例并指定尚不存在的目标目录。已有 Python 环境可把 .venv/bin/python 换成对应解释器。

```bash
.venv/bin/python -B replay.py I runs/dev80/I16_81_early/weights.npz replay_early81
```

## 输出

每项任务写入 runs/批次名/任务ID/。汇总表位于 runs/批次名/summary/。Slurm 标准输出在 runs/slurm/。LDS_OUT 替代 runs 时目录结构不变。建议预留至少 5 GB 共享空间与约 3 万个文件配额，实际消耗依文件系统而异。

| 文件 | 内容 |
|---|---|
| ledger.csv、retry.csv | 任务状态、错误、待重提编号 |
| runs.csv | 逐模型成绩、种子、首个失效延迟、固定点、扰动和时间 |
| groups.csv | 各组完成数量、满分数量、Wilson 95% 区间、中位耗时、开发门槛 |
| paired.csv | 同种子比较的提升、下降、持平与成功率差，Dense 另见 groups |
| stages.csv、failures.csv | 各阶段迭代与停止原因、首次出错的行为分类 |
| meta.json、done.json | 运行配置、代码与计划指纹、环境和结果文件哈希 |
| initial.npz、weights.npz、last.npz | 初值、开发集选中的权重、末轮权重，顺序 A、B、U、b、O、o |
| adam*.npz、lb*.npz | 每阶段最优与末轮的扁平参数，配套 JSON 记录用于选点的所有评分 |
| delays.csv、metrics.csv、errors.csv | 逐延迟严格正确数、分项及错误试次。首错帧以 GO 为零点 |
| roots.csv、fixed.npz、subspaces.csv、noise.csv | 固定点归属、平衡状态与谱、LDS 主效应子空间、噪声结果 |

每个模型的 train_s、train_cpu_s 分别是已完成训练阶段的墙钟秒数和 CPU 秒数。attempt_s 包含本次尝试的评价时间。中途被杀掉且尚未保存的阶段开销以 Slurm 记账为准。并行任务耗时不能相加后当作整批墙钟时间。

## 无训练自检

```bash
bash run.sh check
.venv/bin/python -B tests/test_offline.py -v
bash run.sh dry all
```

预检覆盖每行初始化、种子配对、梯度有限差分、评分阈值、调度编号和临时汇总样例。不会调用优化器、提交 Slurm 或生成训练结果。
