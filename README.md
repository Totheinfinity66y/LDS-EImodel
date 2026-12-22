# LDS-EI-RNN: teacher-aligned research repository

The sole active handcrafted reference is the **136-state Current R4 teacher** used in Stage I decompression training. The previously published 132-state clock-driven model used a different architecture and is removed from the active source tree, along with its identified model-specific analysis folders. Historical commits remain intact; unrelated reference/utility materials were not removed.

## Start here

| Stage | Experiment | Entry |
|---|---|---|
| I | Handcrafted teacher and decompression student training | [Teacher code](handcrafted_ei/teacher.py) · [Experiment setting/results](research/lds-rnn-v0.2.0/experiments/00_fullforce_teacher/README.md) |
| II | Sequence to LDS compression | [Experiment setting/results](research/lds-rnn-v0.2.0/experiments/01_compression/README.md) |
| III | Integration, neuron fusion 192→132→128, causal tests and holdout | [Experiment setting/results](research/lds-rnn-v0.2.0/experiments/06_stage3_e3_e5_fusion/README.md) |

[Full published results index](research/lds-rnn-v0.2.0/README.md) · [Task metric CSV](research/lds-rnn-v0.2.0/results/T01_task_metrics.csv) · [Figure index](research/lds-rnn-v0.2.0/figures/) · [Publication coverage](research/lds-rnn-v0.2.0/docs/PUBLICATION_COVERAGE.md).

## Low-rank RNN experiments · v0.3.0

[Training and Slurm guide](research/lowrank-v0.3.0/README.md) · [Protocol](research/lowrank-v0.3.0/PROTOCOL.md) · [80 development configurations](research/lowrank-v0.3.0/plans/dev80.csv) · [720 rank and initialization configurations](research/lowrank-v0.3.0/plans/rank720.csv)

This separate experiment trains 90-unit recurrent networks from scratch on all 24 LDS combinations and evaluates delay extrapolation on seen combinations. The manifests describe planned jobs. No new training results are reported here.

To check the configuration and preview Slurm commands without submitting jobs, install the dependencies listed in the guide and run these commands from the repository root.

```bash
cd research/lowrank-v0.3.0
bash run.sh check
bash run.sh dry all
```

## Teacher verification

```sh
python -m pip install -r handcrafted_ei/requirements.txt
OPENBLAS_NUM_THREADS=1 python -m handcrafted_ei.teacher
```

[Architecture and parameters](architecture.md) · [Teacher alignment audit](docs/TEACHER_ALIGNMENT.md).

The archive's teacher W and all neuron parameters match the downstream decompression source checkpoint exactly. Stage III integration starts from the trained C-group student (A_C), not W itself. Stage I staged readout is distinct from Stage III shared readout.

Publication is still partial: original notebooks, binary checkpoints, raw trajectories and the complete original scientific figure collection remain pending transfer. The canonical teacher implementation is now independently regenerable. The original model-specific outputs of the removed 132-state clock model must not be used as Stage I training evidence. No new training was performed.
