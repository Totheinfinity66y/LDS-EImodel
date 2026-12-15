"""Template entry point for a new experiment.

Replace TODO with the actual experiment implementation. The unified manager
invokes this file with --config and --output arguments.
"""
import argparse
import json
from pathlib import Path

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    (output / "config_snapshot.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    raise NotImplementedError(
        "Template only: implement the model, training loop, evaluation, and metrics export here."
    )

if __name__ == "__main__":
    main()
