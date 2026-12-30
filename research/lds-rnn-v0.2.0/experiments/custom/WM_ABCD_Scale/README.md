# 17 单元工作记忆网络的规模、结构与教师监督

入口为 TASK.md 和 PILOT.md。这里保存的是待复核方案、两轮小规模预实验及诊断。正式开发、确认和附加对照均未启动。历史教师与学生依赖同一仓库的 WM_Mini_E5，公开快照在 research/s17t-e5-distillation 分支，提交 0246d8138cd60051ea57443ed8296615ddf50673。

- graph.py 将 S17T 的手工空间变换、路由、门控、读出和普通网络统一表示为标量运算。train.py 与 tape.cpp 实现单线程双精度前向和全序列反向传播。preflight.py、census.py 用于梯度与参数审计。
- runner.py 生成清单、缓存教师目标、保存检查点。analyze.py 做预算和配对核查、锁参、效应量与区间。submit.sh 与 job.sbatch 是 Linux 集群入口。
- probe.py、repair.py、readout_test.py 用于第二轮的冻结模型诊断。data/ 下有原始预实验压缩包、逐项汇总和分析表。第一轮代码差异保存在 data/v1/，重放时在单独的同级副本使用该目录的同名四份源文件与 plans/pilot.csv。
- 本地实验管理器默认执行 experiment.py 进行校验，不训练。训练内核需 Linux、Python 3.10+、NumPy、SciPy 和可用的 g++ 或 CXX。无 PyTorch、GPU、联网需求。Windows 默认只核验文件、清单与原生计算图等价性。
