import argparse, json
from .api import TOOLS


def main():
    tools = {f.__name__: f for f in TOOLS}
    parser = argparse.ArgumentParser()
    parser.add_argument("tool", choices=tools)
    parser.add_argument("checkpoint")
    parser.add_argument(
        "--params", default="{}", help="JSON object of additional parameters"
    )
    args = parser.parse_args()
    print(
        json.dumps(
            tools[args.tool](args.checkpoint, **json.loads(args.params)), indent=2
        )
    )


if __name__ == "__main__":
    main()
