"""Exercise the actual stdio server on the archived teacher, including complex spectra."""

import asyncio, os, sys
from pathlib import Path
import numpy as np
from fastmcp import Client
from fastmcp.client.transports import StdioTransport


async def check():
    repo = Path(__file__).resolve().parents[2]
    transport = StdioTransport(
        command=sys.executable,
        args=["-m", "lds_tools.server"],
        env=dict(os.environ, LDS_ROOT=str(repo)),
    )
    p = "research/lds-rnn-v0.2.0/checkpoints/teacher/R4_EI_checkpoint.npz"
    async with Client(transport) as client:

        async def call(tool, checkpoint, **params):
            result = (
                await client.call_tool(tool, dict(checkpoint=checkpoint, **params))
            ).data
            print(tool, result["summary"], result["directory"])
            return result

        f = await call("analyze_fixed_points", p, n_initializations=24)
        assert f["summary"]["stable"] == 24
        points = f["directory"] + "/arrays.npz"
        with np.load(repo / points) as z:
            assert np.allclose(
                z["points"][z["group"]], np.load(repo / p)["roots"], rtol=0, atol=1e-8
            )
        lin = await call("local_linearization", points)
        assert lin["summary"]["alpha"] < 0
        gain = await call("transient_gain", points, horizon=20, samples=21)
        assert abs(gain["summary"]["peak_gain"] - 3.35365919333) < 1e-7


if __name__ == "__main__":
    asyncio.run(check())
