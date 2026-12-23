"""Small, labeled diagnostics. Quantitative arrays are always saved separately."""

from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

blue = "#235e91"
red = "#c44c28"
green = "#138579"
style = (
    Path(__file__).resolve().parents[2]
    / "research/lds-rnn-v0.2.0/skills/scientific-visualization/styles/scientific.mplstyle"
)


def configure():
    if style.exists():
        plt.style.use(style)
    plt.rcParams.update(
        {
            "axes.spines.right": False,
            "axes.spines.top": False,
            "legend.frameon": False,
            "font.size": 9,
            "svg.hashsalt": "lds-neurotools",
            "pdf.fonttype": 42,
        }
    )


def save(fig, path):
    for ext in ("png", "pdf", "svg"):
        fig.savefig(
            path.with_suffix("." + ext),
            dpi=300,
            metadata={"CreationDate": None}
            if ext == "pdf"
            else {"Date": None}
            if ext == "svg"
            else {},
        )
    plt.close(fig)


def flow_plot(ax, k, f):
    norm = np.linalg.norm(f, axis=-1)
    ax.streamplot(
        k[0, :, 0],
        k[:, 0, 1],
        f[..., 0],
        f[..., 1],
        color=blue,
        linewidth=0.7,
        density=0.78,
        arrowsize=0.8,
    )
    ax.set(xlabel=r"$\kappa_1$", ylabel=r"$\kappa_2$", aspect="equal")
    return norm


def matrix(ax, arr, title, maxval):
    ax.imshow(arr, cmap="Blues", vmin=0, vmax=maxval)
    labels = [f"S{i + 1}" for i in range(len(arr))]
    ax.set_xticks(range(len(arr)), labels)
    ax.set_yticks(range(len(arr)), labels)
    ax.set(xlabel="Target plane", ylabel="Source plane", title=title)
    if len(arr) <= 8:
        for i, j in np.ndindex(arr.shape):
            ax.text(
                j,
                i,
                f"{arr[i, j]:.2f}" if maxval == 1 else f"{arr[i, j]:.1f}",
                ha="center",
                va="center",
                color="white" if arr[i, j] > maxval * 0.56 else "#132732",
            )
    else:
        ax.figure.colorbar(ax.images[0], ax=ax)


def render(name, a, path):
    configure()
    from .paperplots import improved

    if (
        name == "serial_geometry"
        and "within" in a
        and len(a["within"]) >= 2
        and a["scores"].shape == (3, 6, 2)
        and not a["ambiguous_plane"].any()
    ):
        import shutil
        from . import xie_panels as xp
        import matplotlib as mpl

        with mpl.rc_context(mpl.rcParamsDefault):
            vaf = a["between"][..., 2].copy()
            ang = a["between"][..., 0].copy()
            for i in range(3):
                vaf[:, i, i] = a["within"][:, i, 2]
                ang[:, i, i] = a["within"][:, i, 0]
            xp.draw_bc(vaf, ang, path)
            xp.draw_a(a["scores"], None, path)
            for ext in (".png", ".pdf", ".svg"):
                shutil.copyfile(path / ("Fig2C_VAF" + ext), path / ("plot" + ext))
        return

    if improved(name, a, path):
        return
    columns = (
        2
        if name
        in (
            "trajectory_pca",
            "serial_geometry",
            "analyze_fixed_points",
            "low_rank_analysis",
        )
        else 1
    )
    fig, axes = plt.subplots(
        1, columns, figsize=(4.25 * columns, 3.35), layout="constrained", squeeze=False
    )
    ax = axes[0, 0]
    other = axes[0, -1]
    if name == "analyze_fixed_points":
        ax.semilogy(np.maximum(a["attempt_speed"], 1e-18), ".", color=blue)
        ax.set(xlabel="Start index", ylabel="Final drift norm (floor 1e−18)")
        for lab in np.unique(a["stability"]):
            i = np.flatnonzero(a["stability"] == lab)
            other.scatter(
                i,
                a["spectral_radius" if a.get("discrete") else "spectral_abscissa"][i],
                s=16,
                label=lab,
            )
        other.axhline(1 if a.get("discrete") else 0, c="0.6", lw=1)
        if len(a["points"]):
            other.legend()
        else:
            other.text(
                0.5,
                0.6,
                "No accepted candidates",
                transform=other.transAxes,
                ha="center",
            )
        other.set(
            xlabel="Candidate index",
            ylabel="Spectral radius" if a.get("discrete") else "Max Re λ",
        )
    elif name == "local_linearization":
        v = a["eigenvalues"]
        ax.scatter(v.real, v.imag, color=blue, s=12)
        ax.axvline(0, color="0.6")
        ax.set(xlabel="Real part", ylabel="Imaginary part")
    elif name in ("transient_gain", "perturbation"):
        gain = name == "transient_gain"
        ax.plot(a["time"], a["gain" if gain else "distance"], color=blue)
        ax.set(
            xlabel="Model time",
            ylabel="Optimal norm gain" if gain else "Distance from control",
        )
        if gain:
            ax.axhline(1, ls=":", color="0.6")
    elif name == "serial_geometry":
        matrix(ax, a["first_angle_deg"], "Smallest principal angle (°)", 90)
        matrix(other, a["vaf"], "Directional VAF", 1)
        if a["ambiguous_plane"].any():
            fig.suptitle("Warning · tied PC2/3, nonunique planes")
    elif name == "trajectory_pca":
        for i in range(2):
            axis = axes[0, i]
            axis.plot(a["display"][:, :, i].T, lw=0.8, alpha=0.7)
            axis.set(
                xlabel="Time index",
                ylabel=f"PC{i + 1}  ({100 * a['explained'][i]:.1f}% of fit variance)",
            )
    elif name == "parameter_sweep":
        for i, v in enumerate(a["values"]):
            tag = a[f"{i}_point_type"]
            for lab, c in zip(("stable", "unstable", "marginal"), (blue, red, "0.6")):
                x = a[f"{i}_points"][(tag == "fixed") & (a[f"{i}_stability"] == lab)]
                if len(x):
                    ax.scatter(np.full(len(x), v), x[:, 0], s=12, color=c, label=lab)
        h, l = ax.get_legend_handles_labels()
        if l:
            ax.legend(dict(zip(l, h)).values(), dict.fromkeys(l).keys())
        ax.set(xlabel="Sweep value", ylabel="Fixed point · first coordinate")
    elif name == "fit_populations":
        ax.plot(1 + np.arange(len(a["weights"])), a["weights"], "o", color=blue)
        ax.set(xlabel="Mixture component", ylabel="Fitted fraction", ylim=(0, 1))
    else:
        if name == "low_rank_analysis":
            i = np.arange(1, len(a["energy"]) + 1)
            ax.plot(i, a["energy"], color=blue)
            ax.set(xlabel="Rank", ylabel="Cumulative energy", ylim=(0, 1.04))
        if "flow" in a:
            if a["flow"].ndim == 3:
                flow_plot(other, a["grid"], a["flow"])
            else:
                other.plot(a["grid"], a["flow"])
                other.axhline(0, c="0.6")
                other.set(xlabel="κ", ylabel="dκ/dt")
        else:
            other.plot(i, a["singular"], color=blue)
            other.set(xlabel="Index", ylabel="Singular value")
    save(fig, path / "plot")
