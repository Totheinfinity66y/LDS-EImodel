"""Print local MCP settings without overwriting existing clients."""

import argparse, json, sys
from pathlib import Path


def config():
    root = Path(__file__).resolve().parents[2]
    return {
        "command": sys.executable,
        "args": ["-m", "lds_tools.server"],
        "env": {
            "LDS_ROOT": str(root),
            "MPLBACKEND": "Agg",
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", action="store_true")
    server = config()
    if parser.parse_args().codex:
        print("[mcp_servers.lds-rnn]")
        for k in ("command", "args"):
            print(k, "=", json.dumps(server[k]))
        print(
            "startup_timeout_sec = 45\ntool_timeout_sec = 600\n[mcp_servers.lds-rnn.env]"
        )
        for k, v in server["env"].items():
            print(k, "=", json.dumps(v))
    else:
        print(json.dumps({"mcpServers": {"lds-rnn": server}}, indent=2))
