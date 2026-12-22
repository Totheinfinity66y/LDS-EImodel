"""Rebuild the published panels using only the named replay outputs and new simulations."""

from pathlib import Path
import json
import matplotlib.pyplot as plt
import numpy as np
from lds_tools.geometry import harmonic_weights, sequence_geometry
from lds_tools.linear import two_population_peak
from lds_tools.structure import mean_field
from lds_tools.plots import configure, save, blue, red, green, matrix

OUT = Path("figures")
RUN = Path("runs")
configure()
metrics = {}
arrays = {}


def collect(prefix, **data):
    arrays.update({prefix + "_" + k: v for k, v in data.items()})


def panel(axes, names):
    for letter, ax, title in zip("ABCDEF", axes, names):
        ax.set_title(f"{letter}    {title}", loc="left", fontweight="bold", pad=10)


def dynamics():
    fig, ax = plt.subplots(2, 3, figsize=(11, 6.1), layout="constrained")
    panel(
        ax.flat,
        [
            "Unequal real eigenvalues",
            "Complex pair",
            "Equal real eigenvalues",
            "Peak gain at fixed spectrum",
            "E/I coupling",
            "Optimal impulse",
        ],
    )
    errors = []
    for i, part in enumerate(["ABCD", "EFGH", "IJKL"]):
        z = np.load(RUN / f"beiran/C_Fig3_{part}/numeric.npz")
        k = np.stack(np.meshgrid(z["kaps1"], z["kaps2"]), -1)
        f = mean_field(k, z["Sigma"])
        errors.append(float(abs(z["ksol"].transpose(1, 0, 2) - f).max()))
        assert errors[-1] < 1e-12
        collect(part, sigma=z["Sigma"], x=z["kaps1"], y=z["kaps2"], flow=f)
        a = ax[0, i]
        a.streamplot(
            z["kaps1"],
            z["kaps2"],
            f[..., 0],
            f[..., 1],
            density=0.76,
            linewidth=0.72,
            color=blue,
            arrowsize=0.78,
        )
        a.set(
            aspect="equal",
            xlabel="κ₁",
            ylabel="κ₂",
            xticks=[-1, 0, 1],
            yticks=[-1, 0, 1],
        )
        from scipy.optimize import brentq

        def radius(gain):
            return brentq(lambda r: mean_field([r, 0], np.eye(2) * gain)[0], 0.01, 1.3)

        r = radius(1.6)
        if i == 0:
            a.scatter([-radius(1.2), radius(1.2)], [0, 0], marker="x", c=red, zorder=5)
            a.scatter([0, 0], [r, -r], color=red, s=21, zorder=5)
        else:
            a.add_patch(
                plt.Circle(
                    (0, 0),
                    r,
                    fill=False,
                    lw=1.4,
                    color=red,
                    ls="-" if i == 1 else "--",
                    zorder=3,
                )
            )
        a.scatter(0, 0, s=23, facecolors="white", edgecolors=red, zorder=4)
    metrics["beiran_max_absolute_errors"] = errors
    delta = np.linspace(0, 8, 161)
    for h, c in zip([0, -0.5, -2, -4], [blue, green, red, "#745593"]):
        t, g = two_population_peak(h, h * h / 4, delta)
        ax[1, 0].plot(delta, g, c=c, label=f"τ = {1 / (1 - h / 2):.2f}")
        collect(f"trace{h}", delta=delta, peak=g)
    ax[1, 0].legend(ncols=1)
    ax[1, 0].set(xlabel="Non-normality Δ", ylabel="Maximal norm gain")
    w = np.linspace(0, 8, 201)
    k = np.linspace(0, 3, 181)
    W, K = np.meshgrid(w, k)
    _, gain = two_population_peak(W * (1 - K), 0, W * (1 + K) / 2)
    a = ax[1, 1]
    im = a.pcolormesh(W, K, gain, shading="auto", cmap="viridis", rasterized=True)
    a.contour(W, K, W * (1 - K), levels=[1], colors=[red], linewidths=1.3)
    a.contour(
        W,
        K,
        W * (1 - K) / 2 + np.hypot(W * (1 - K) / 2, W * (1 + K) / 2),
        levels=[1],
        colors=["white"],
        linewidths=1.0,
    )
    a.set(xlabel="Excitation w", ylabel="Inhibition ratio k", xlim=(0, 8), ylim=(0, 3))
    a.text(5, 0.34, "Unstable", ha="center", color=red)
    fig.colorbar(im, ax=a, label="Peak gain", shrink=0.84)
    collect("ei", w=w, k=k, gain=gain)
    times = np.linspace(0, 5, 251)
    for d, c in zip([0.5, 2, 4], [green, blue, red]):
        y = np.exp(np.arcsinh(d * times) - times)
        ax[1, 2].plot(times, y, color=c, label=f"Δ = {d:g}")
    ax[1, 2].set(xlabel="Time (τ = 1)", ylabel="Optimal norm gain")
    ax[1, 2].axhline(1, lw=0.8, c=".65", ls=":")
    ax[1, 2].legend()
    save(fig, OUT / "flows")


def author():
    fig, ax = plt.subplots(1, 3, figsize=(10.7, 3.15), layout="constrained")
    panel(
        ax,
        [
            "Spontaneous overlap",
            "Input-driven branches",
            "Positive choices · 50 per level",
        ],
    )
    source = RUN / "lowrank/1_Spontaneous/main_mf/1_Spontaneous/numeric.npz"
    z = np.load(source)
    g = z["g_values"]
    for i in [0, 1]:
        yes = z["delta0I_c"][i] > 1e-10
        ax[0].plot(g, z["K_s"][i], color=blue, alpha=0.35)
        ax[0].plot(
            g[g < 1.796],
            z["K_s"][i, g < 1.796],
            color=blue,
            label="Static" if not i else None,
        )
        ax[0].plot(
            g[yes], z["K_c"][i, yes], color=red, label="Chaotic" if not i else None
        )
    ax[0].axhline(0, lw=0.8, color=".5", ls="--")
    ax[0].legend(loc="upper right")
    ax[0].set(xlabel="Random strength g", ylabel="Overlap κ")
    collect(
        "mo",
        **{
            k: z[k]
            for k in (
                "g_values",
                "K_s",
                "K_c",
                "delta0I_s",
                "delta0I_c",
                "radius",
                "outlier",
            )
        },
    )
    z = np.load(RUN / "drive/2_InputDriven/main_mf/2_InputDriven/numeric.npz")
    s = z["Sini_values"] / z["Sin"]
    a = z["K_s"]
    ix = a[1] < 0
    ax[1].plot(s, a[0], c=blue)
    ax[1].plot(s[ix], a[1, ix], c=blue)
    ax[1].plot(s[ix], a[2, ix], c=blue, ls="--")
    ax[1].set(xlabel="Input overlap", ylabel="Overlap κ")
    collect("driven", s=s, K=a)
    z = np.load(RUN / "rdm/fig3_rdm/figures_notebooks/rdm.npz")
    summary = {k: float(z[k]) for k in ["loss_orig", "loss", "acc_orig", "acc"]}
    summary["coherence"] = z["cohs"].tolist()
    for name, key, c, marker in [
        ("Trained", "probs_trained", blue, "o"),
        ("Resampled", "probs_res", red, "x"),
    ]:
        ns = np.rint(50 * z[key]).astype(int)
        summary[name] = ns.tolist()
        ax[2].plot(
            z["cohs"], ns / 50, marker=marker, color=c, label=name, mfc="white", lw=1.25
        )
    metrics["rdm"] = summary
    ax[2].legend()
    ax[2].set(
        xlabel="Motion coherence (task units)",
        ylabel="Fraction positive",
        ylim=(-0.06, 1.06),
    )
    save(fig, OUT / "replay")


def lds():
    z = np.load(RUN / "r4.npz")
    geom = sequence_geometry(harmonic_weights(z["activity"], z["labels"]))
    fig, ax = plt.subplots(2, 3, figsize=(10.8, 6.0), layout="constrained")
    panel(
        ax.flat,
        [
            "Staged output · condition 1",
            "Local gain · 24 roots",
            "Recovery · 24 paired runs",
            "FORCE · 24 transitions",
            "FORCE · 600 starts",
            "R4 · harmonic fit",
        ],
    )
    t = z["time"]
    for i, v in enumerate(z["control_output"][0].reshape(len(t), 4, 6).max(-1).T):
        ax[0, 0].plot(t, v, label=f"R{i + 1}", color=[blue, green, red, "#745593"][i])
    ax[0, 0].axvspan(0, 16, color=".9", zorder=-1)
    ax[0, 0].set(xlabel="Model time", ylabel="Stage peak")
    ax[0, 0].legend(ncols=2, loc="lower right")
    ax[0, 1].plot(np.arange(21), z["gains"].T, c=blue, lw=1.3)
    ax[0, 1].axhline(1, c=".6", ls=":")
    ax[0, 1].set(xlabel="Time after impulse", ylabel="Optimal norm gain")
    ax[0, 2].semilogy(np.arange(0, 101, 2), z["recovery"].T, c=green, lw=1.25)
    ax[0, 2].set(xlabel="Time after 10% rate reduction", ylabel="Distance from control")
    matrix(ax[1, 2], geom["vaf"], "F    R4 · harmonic VAF", 1)
    ax[1, 2].set_title("", loc="center")
    ax[1, 2].set_title("F    R4 · harmonic VAF", loc="left", fontweight="bold")
    metrics["r4"] = dict(
        sequence=int(z["correct"].sum()),
        terminal=int(z["terminal"].sum()),
        max_drift=float(z["residual"].max()),
        max_alpha=float(z["alpha"].max()),
        max_gain=float(z["gains"].max()),
        recovered=int((z["recovery"][:, -1] < 1e-4).sum()),
        saturated_rank=int(
            np.linalg.matrix_rank(
                np.eye(6)[z["labels"]].reshape(24, -1) - 1 / 6, tol=1e-10
            )
        ),
    )
    collect(
        "r4",
        time=t,
        output=z["control_output"][0],
        gain=z["gains"],
        recovery=z["recovery"],
        angles=geom["angles_deg"],
        vaf=geom["vaf"],
    )
    z = np.load(RUN / "flip.npz")
    for i, c in enumerate([blue, green, red]):
        ys = z["decoded"][i::3, :, i]
        ax[1, 0].plot(np.arange(101) * 0.1, ys.T, c=c, alpha=0.58, lw=0.8)
    ax[1, 0].set(xlabel="Time after bit pulse onset", ylabel="Readout of switched bit")
    ev = z["eigenvalues"]
    for val, c in enumerate([green, blue, red, "#745593"]):
        ix = z["unstable_dim"] == val
        ax[1, 1].scatter(
            np.flatnonzero(ix), ev.real.max(1)[ix], s=15, c=c, label=f"{val} unstable"
        )
    ax[1, 1].axhline(0, c=".6", ls=":")
    ax[1, 1].set(xlabel="Fixed point index", ylabel="Max Re λ")
    ax[1, 1].set_ylim(top=1.15)
    ax[1, 1].legend(fontsize=7, ncols=2, loc="upper center")
    metrics["flip"] = dict(
        correct=int(z["correct"].sum()),
        fixed=int((z["point_type"] == "fixed").sum()),
        rejected=int((z["group"] < 0).sum()),
        unstable_dimension_counts=np.bincount(z["unstable_dim"]).tolist(),
    )
    collect(
        "flip",
        decoded=z["decoded"],
        alpha=ev.real.max(1),
        unstable_dim=z["unstable_dim"],
        attempt_speed=z["attempt_speed"],
    )
    save(fig, OUT / "lds")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    dynamics()
    author()
    lds()
    np.savez_compressed(RUN / "series.npz", **arrays)
    (OUT / "metrics.json").write_text(
        json.dumps(metrics, indent=2, allow_nan=False) + "\n"
    )
    print(metrics)
