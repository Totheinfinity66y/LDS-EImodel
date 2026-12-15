# Reproducibility guide

## Environment

1. Install Python 3.10 or later.
2. Create an isolated virtual environment.
3. Install `requirements-legacy.txt` for training and notebook work.
4. Run `python run.py validate --hashes` before reproducing anything.
5. Inspect `python run.py plan <ID>` and the local README.

## Safe reproduction

`python run.py reproduce <ID> --execute` copies the historical workspace to `runs/reproductions/<run-name>/` and executes the registered command sequence there. The original archive and extracted historical outputs are left untouched. Partial protocols require `--allow-partial`. Notebook-only workspaces do not have a command-line reproduction recipe.

The manager records each command's return code and logs in `_manager_logs/`, plus a `_manager_run.json` file. If a command fails, the run stops and retains all files/logs produced up to that point.

## New experiment workflow

```bash
python run.py new E6 --title "Test shared rule-memory dynamics" --parent S3-E3-E5
````

Then edit:

- `experiments/custom/E6/experiment.json`: hypothesis, variables, controls, acceptance criteria.
- `experiments/custom/E6/config.json`: seed, data split, architecture, optimizer, losses, evaluation.
- `experiments/custom/E6/experiment.py`: executable model/training/evaluation implementation.

Run with `python run.py run E6`. Every run receives an immutable config snapshot, stdout/stderr logs and separate `checkpoints/`, `metrics/`, and `figures/` directories under `runs/custom/E6/<run-name>/`. The starter script intentionally raises `NotImplementedError` until a real experiment is implemented. New run outputs are git-ignored by default; after reviewing a run, promote it into the tracked workspace with `python run.py archive-run E6 --name <run-name>`.

## Avoiding accidental data leakage

- Keep train, validation and test condition IDs in the experiment config and result JSON.
- Do not tune hyperparameters on the final holdout set.
- Use new random seeds for confirmatory tests.
- If a holdout has been reused during exploratory analysis, label subsequent tests exploratory.
- Record whether a model starts from teacher weights, an E2/E3 checkpoint, a known connection graph, or random initialization.
- Report task accuracy, event timing, fixed-point stability, perturbation recovery and causal interventions separately.

Run the smoke checks with `python -m pytest -q` after installing pytest, or run `python run.py validate --hashes` without pytest.
