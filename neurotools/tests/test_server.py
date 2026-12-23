import asyncio, os, sys
import numpy as np
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
import pytest
from lds_tools.api import TOOLS, analyze_fixed_points


def test_safety(tmp_path, monkeypatch):
    monkeypatch.setenv("LDS_ROOT", str(tmp_path))
    np.savez(tmp_path / "unsafe.npz", W=np.array([{}], dtype=object))
    with pytest.raises(ValueError):
        analyze_fixed_points("unsafe.npz")
    with pytest.raises(ValueError):
        analyze_fixed_points("../other.npz")
    with pytest.raises(ValueError):
        analyze_fixed_points(str(tmp_path / "unsafe.npz"))


def test_complex_chain(tmp_path, monkeypatch):
    from lds_tools.api import local_linearization

    monkeypatch.setenv("LDS_ROOT", str(tmp_path))
    np.savez(
        tmp_path / "oscillator.npz",
        kind="linear",
        W=[[0.0, 1.0], [-1.0, 0.0]],
        starts=[[0.0, 0.0]],
    )
    data = analyze_fixed_points("oscillator.npz", 1)
    assert (
        local_linearization(data["directory"] + "/arrays.npz")["summary"]["alpha"]
        == -1.0
    )


def test_stdio(tmp_path):
    async def check():
        rng = np.random.default_rng(42)
        np.savez(
            tmp_path / "in.npz",
            kind="tanh",
            W=np.diag([1.5, 0.5]),
            starts=[[0.0, 0.0], [2.0, 0.0], [-2.0, 0.0]],
            delta=[0.05, 0],
            states=rng.normal(size=(4, 6, 2)),
            weights_pool=rng.normal(size=(5, 18)),
            weights_pool0=rng.normal(size=(5, 18, 2, 3)),
            features=rng.normal(size=(100, 4)),
            sigma=np.eye(2) * 1.4,
        )
        env = dict(os.environ, LDS_ROOT=str(tmp_path))
        transport = StdioTransport(
            command=sys.executable, args=["-m", "lds_tools.server"], env=env
        )
        async with Client(transport) as client:
            tools = await client.list_tools()
            assert {x.name for x in tools} == {f.__name__ for f in TOOLS}
            chain = None
            for f in TOOLS:
                kw = {"checkpoint": "in.npz"}
                if f.__name__ == "analyze_fixed_points":
                    kw["n_initializations"] = 3
                if f.__name__ == "parameter_sweep":
                    kw.update(values=[0.3, 1.0], n_initializations=3)
                if f.__name__ == "local_linearization":
                    kw["checkpoint"] = chain
                if f.__name__ == "time_varying_gain":
                    np.savez(
                        tmp_path / "map.npz",
                        kind="leaky_map",
                        alpha=0.8,
                        W=np.eye(2),
                        b=np.zeros(2),
                        U=np.eye(2),
                        states=np.zeros((1, 11, 2)),
                        stimuli=np.zeros((1, 10, 2)),
                    )
                    kw["checkpoint"] = "map.npz"
                result = await client.call_tool(f.__name__, kw)
                data = result.data
                assert not result.is_error and "summary" in data
                folder = tmp_path / data["directory"]
                if f.__name__ in ("paper_panels", "serial_geometry"):
                    assert (folder / "plot.png").read_bytes() == (
                        folder / "Fig2C_VAF.png"
                    ).read_bytes()
                    assert len((folder / "Fig2C.csv").read_text().splitlines()) == 1801
                for ext in [
                    "plot.pdf",
                    "plot.png",
                    "plot.svg",
                    "arrays.npz",
                    "report.json",
                ]:
                    assert (folder / ext).stat().st_size > 100
                if f.__name__ == "analyze_fixed_points":
                    assert data["summary"]["fixed"] == 3
                    chain = data["directory"] + "/arrays.npz"

    asyncio.run(check())
