"""Independent panels from Bondanelli & Ostojic (2020), figs. 1–2.

https://doi.org/10.1371/journal.pcbi.1007655
The manuscript gives N and g, but no Fig. 1 seeds, input vector, unit ids or
PCA preprocessing. See generated README.md for choices. No source pixels used.
"""

from pathlib import Path
import json
import hashlib
import sys
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import FormatStrFormatter, MaxNLocator
from scipy.linalg import expm, svdvals
from threadpoolctl import threadpool_limits

DOI = "https://doi.org/10.1371/journal.pcbi.1007655"
ORANGE = "#f8aa26"
ROSE = "#eb797b"
RATES = [
    "#ee2377",
    "#59c9ce",
    "#eb767a",
    "#8fc44d",
    "#60a7eb",
    "#edda5f",
    "#c581dc",
    "#b4c7de",
    "#f0c0ee",
    "#95562e",
]
STYLE = {
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.labelsize": 12,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 1.0,
    "axes.labelcolor": "black",
    "xtick.color": "black",
    "ytick.color": "black",
    "xtick.labelsize": 10.8,
    "ytick.labelsize": 10.8,
    "xtick.major.width": 1,
    "ytick.major.width": 1,
    "xtick.major.size": 3,
    "ytick.major.size": 3,
    "legend.frameon": False,
    "legend.fontsize": 10,
    "lines.linewidth": 1.65,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
    "savefig.dpi": 300,
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
    "svg.hashsalt": "bondanelli-figures",
    "mathtext.fontset": "cm",
    "axes.grid": False,
    "hatch.linewidth": 0.55,
}


def _style():
    src = Path(__file__).resolve()
    for root in [src.parent, *src.parents[:4]]:
        opt = (
            root
            / "research/lds-rnn-v0.2.0/skills/scientific-visualization/styles/scientific.mplstyle"
        )
        if opt.exists():
            plt.style.use(opt)
            break
    plt.rcParams.update(STYLE)


def _axis(w, h):
    fig = plt.figure(figsize=(w + 1.2, h + 1.0))
    return fig, fig.add_axes(
        [0.92 / (w + 1.2), 0.72 / (h + 1), w / (w + 1.2), h / (h + 1)]
    )


def _save(fig, root, stem):
    root.mkdir(exist_ok=True, parents=True)
    for ext, meta in (
        ("png", {}),
        ("pdf", {"CreationDate": None}),
        ("svg", {"Date": None}),
    ):
        fig.savefig(
            root / f"{stem}.{ext}",
            dpi=300,
            bbox_inches="tight",
            pad_inches=0.075,
            metadata=meta,
        )
    plt.close(fig)


def _bound(lo, hi, ref):
    gap = max(hi - lo, np.finfo(float).eps) * 0.06
    return min(lo - gap, ref[0]), max(hi + gap, ref[1])


def _arrow(ax, scores, color, ratio):
    distances = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(scores, axis=0), axis=1))]
    if distances[-1] < 1e-15:
        return

    def at(t):
        return [np.interp(t * distances[-1], distances, scores[:, i]) for i in (0, 1)]

    ax.annotate(
        "",
        xy=at(ratio),
        xytext=at(max(0, ratio - 0.064)),
        arrowprops={
            "arrowstyle": "-|>",
            "mutation_scale": 25,
            "color": color,
            "shrinkA": 0,
            "shrinkB": 0,
            "lw": 1.1,
        },
    )


def _time(ax, t):
    end = t[-1] + 0.05 * (t[-1] - t[0])
    ax.set(xlabel="time", xlim=(t[0], end), xticks=[t[0], (t[0] + t[-1]) * 0.5, t[-1]])


def fig1(
    out, response, time=None, *, prefix="LDS", units=None, amplified=None, source="LDS"
):
    """Plot one [time,unit] response. Zero is the unperturbed state.

    Pass measured displacements r=trial-baseline or one propagated direction.
    Never pass the reoptimized gain envelope. No amplitude or time rescaling.
    """
    root = Path(out)
    if not prefix or Path(prefix).name != prefix or prefix in (".", ".."):
        raise ValueError("Supply a plain prefix")
    a = np.asarray(response, dtype=float)
    if a.ndim != 2 or min(a.shape) < 2 or not np.isfinite(a).all():
        raise ValueError("Expected finite time by unit array")
    t = (
        np.arange(len(a), dtype=float)
        if time is None
        else np.asarray(time, dtype=float)
    )
    if t.shape != (len(a),) or np.any(np.diff(t) <= 0) or not np.isfinite(t).all():
        raise ValueError("Time values must increase and match the rows")
    if units is None:
        units = np.arange(min(10, a.shape[1]))
    ii = np.array(units)
    if (
        ii.dtype.kind not in "iu"
        or ii.ndim != 1
        or not 1 <= len(ii) <= 10
        or np.max(ii) >= a.shape[1]
        or np.min(ii) < 0
        or len(set(ii)) != len(ii)
    ):
        raise ValueError("Choose one to ten distinct unit indices")
    norm = np.linalg.norm(a, axis=1)
    if norm.max() == 0:
        raise ValueError("All responses are zero; no principal plane")
    amp = (
        bool(norm.max() > norm[0] * (1 + 1e-9))
        if amplified is None
        else bool(amplified)
    )
    with threadpool_limits(limits=1):
        _, s, vh = np.linalg.svd(a, full_matrices=False)
    basis = vh[:2].T.copy()
    scores = a @ basis
    for j in (0, 1):
        k = np.argmax(np.abs(scores[:, j]) > s[0] * 1e-12)
        if (1 if amp else -1) * scores[k, j] < 0:
            basis[:, j] *= -1
    scores = a @ basis
    energy = s[:2] ** 2 / (s @ s)
    c = ROSE if amp else ORANGE
    with plt.rc_context():
        _style()
        plt.rcParams.update(
            {
                "axes.labelsize": 19,
                "axes.linewidth": 1.95,
                "xtick.labelsize": 17,
                "ytick.labelsize": 17,
                "xtick.major.width": 1.8,
                "ytick.major.width": 1.8,
                "xtick.major.size": 4.2,
                "ytick.major.size": 4.2,
                "axes.labelpad": 7.0,
            }
        )
        f, x = _axis(2.83, 1.90)
        for i, j in enumerate(ii):
            x.plot(t, a[:, j], lw=2.8, color=RATES[i])
        _time(x, t)
        x.set_ylabel(r"Firing rates $r_i$")
        y = a[:, ii]
        ref = (-0.285, 0.205) if amp else (-0.16, 0.08)
        if (
            y.max() < ref[1] * 1.3
            and y.min() > ref[0] * 1.3
            and np.abs(y).max() > 0.12 * ref[1]
        ):
            x.set_ylim(*_bound(y.min(), y.max(), ref))
            x.set_yticks([-0.25 if amp else -0.1, 0])
            x.yaxis.set_major_formatter(FormatStrFormatter("%.2f" if amp else "%.1f"))
        else:
            x.yaxis.set_major_locator(MaxNLocator(nbins=4))
        for tlabel in x.get_yticklabels():
            tlabel.set_fontfamily("DejaVu Serif")
        _save(f, root, prefix + "_1A")
        f, x = _axis(2.12, 2.12)
        x.plot(*scores.T, lw=2.95, color=c)
        _arrow(x, scores, c, 0.69 if amp else 0.82)
        x.set(xlabel="PC 1", ylabel="PC 2", aspect="equal")
        x.spines["bottom"].set_position(("outward", 4))
        x.spines["left"].set_position(("outward", 3))
        valid_pc = s[1] > 1e-10 * s[0]
        if 0.5 <= np.max(abs(scores)) <= 1.8:
            ticks_x = [0, 0.5, 1.0] if amp else [-1.0, -0.5, 0]
            ticks_y = [-0.5, 0, 0.5]
            x.set(xticks=ticks_x, yticks=ticks_y)
            x.set_xlim(
                *_bound(
                    scores[:, 0].min(), scores[:, 0].max(), (ticks_x[0], ticks_x[-1])
                )
            )
            x.set_ylim(*_bound(scores[:, 1].min(), scores[:, 1].max(), (-0.5, 0.5)))
            x.spines["bottom"].set_bounds(ticks_x[0], ticks_x[-1])
            x.spines["left"].set_bounds(-0.5, 0.5)
        else:
            x.xaxis.set_major_locator(MaxNLocator(nbins=3))
            x.yaxis.set_major_locator(MaxNLocator(nbins=3))
            scale = max(np.ptp(scores[:, 0]), np.ptp(scores[:, 1]))
            for j, fn in enumerate([x.set_xlim, x.set_ylim]):
                center = (scores[:, j].min() + scores[:, j].max()) / 2
                fn(center - 0.57 * scale, center + 0.57 * scale)
        if not valid_pc:
            x.set_ylabel("PC 2 (degenerate)")
        for tlabel in x.get_yticklabels() + x.get_xticklabels():
            tlabel.set_fontfamily("DejaVu Serif")
            tlabel.set_fontsize(16.0)
        _save(f, root, prefix + "_1B")
        f, x = _axis(3.03, 1.92)
        x.plot(t, norm, lw=2.9, color=c)
        _time(x, t)
        x.set_ylabel(r"Norm $\|\mathbf{r}\|$")
        x.set_ylim(-0.05 * norm.max(), 1.055 * norm.max())
        if 0.95 <= norm.max() <= 1.65:
            x.set_yticks([0, 1])
        else:
            x.yaxis.set_major_locator(MaxNLocator(nbins=4))
        for tlabel in x.get_yticklabels():
            tlabel.set_fontfamily("DejaVu Serif")
        _save(f, root, prefix + "_1C")
    np.savez_compressed(
        root / (prefix + "_1.npz"),
        time=t,
        response=a,
        units=ii,
        pcs=scores,
        basis=basis,
        energy=energy,
        norm=norm,
        source=str(source),
    )
    rec = {
        "source": str(source),
        "panel": "1A/1B/1C",
        "units": ii.tolist(),
        "unit_count": a.shape[1],
        "points": len(a),
        "amplified_style": amp,
        "pc_energy": energy.tolist(),
        "PC2_resolved": bool(valid_pc),
        "norm_peak": float(norm.max()),
        "time_peak": float(t[norm.argmax()]),
        "coordinates": "uncentered PCA on full response; sign chosen at first nonzero sample",
        "stimulus": "one fixed response",
        "reference": DOI,
    }
    (root / (prefix + "_1.json")).write_text(json.dumps(rec, indent=2), encoding="utf8")
    return rec


def reference1(out):
    root = Path(out)
    records = []
    with threadpool_limits(limits=1):
        for g, seed in ((0.5, 42), (0.9, 123)):
            rng = np.random.default_rng(seed)
            J = rng.normal(0, g / np.sqrt(200), (200, 200))
            generator = J - np.eye(200)
            max_real = np.linalg.eigvals(generator).real.max()
            assert max_real < 0
            if g < 0.7:
                r0 = rng.normal(size=200)
                r0 /= np.linalg.norm(r0)
                initial = "Normalized isotropic Gaussian"
            else:
                r0 = np.linalg.svd(expm(3 * generator))[2][0]
                # The sign of a singular vector is arbitrary.
                trace = expm(3 * generator) @ r0
                if trace[np.argmax(abs(trace[:10]))] > 0:
                    r0 = -r0
                initial = "Top right singular vector of the propagator at time 3"
            time = np.linspace(0, 40, 401)
            step = expm(generator * 0.1)
            r = np.empty((len(time), 200))
            r[0] = r0
            for i in range(1, len(time)):
                r[i] = step @ r[i - 1]
            assert np.allclose(r[100], expm(10 * generator) @ r0, atol=1e-11)
            if g < 0.7:
                assert np.all(np.diff(np.linalg.norm(r, axis=1)) < 1e-10)
            else:
                assert np.max(np.linalg.norm(r, axis=1)) > 1.01
            name = f"g{int(round(g * 10)):02d}"
            result = fig1(
                root,
                r,
                time,
                prefix=name,
                source=f"Independent Gaussian N=200 g={g} seed={seed}",
            )
            np.savez_compressed(
                root / (name + "_model.npz"),
                J=J,
                r0=r0,
                g=g,
                seed=seed,
                initial=initial,
            )
            records.append(
                result | {"initial": initial, "seed": seed, "max_real": float(max_real)}
            )
    return records


def fig2a(out):
    """Analytical number-line illustration, arbitrary scale following the published drawing."""
    root = Path(out)
    for i, (offset, name) in enumerate(((0.84, "upper"), (2.02, "lower"))):
        f, x = _axis(3.56, 2.72)
        x.set(xlim=(-3.05, 3.05), ylim=(-1.95, 2.55))
        x.axis("off")
        x.plot([-3, 3], [0, 0], color="k", lw=0.9)
        x.plot([0, 0], [-1.28, 1.28], color="k", lw=0.9)
        x.plot([-0.5, -0.5], [-0.69, 0.69], ls="--", color="k", lw=0.9)
        x.plot([1, 1], [-0.69, 0.69], ls="--", color="#b60069", lw=1.2)
        for width, color, label in (
            (0.22, "#69b4f7", r"Eigenvalues of $\mathbf{J}$"),
            (offset, "#ee341e", r"Eigenvalues of $\mathbf{J}_S$"),
        ):
            x.scatter(
                [-0.5 - width, -0.5 + width],
                [0, 0],
                s=80,
                c=color,
                ec=".28",
                lw=1.25,
                zorder=3,
                label=label,
            )
        for sign in (-1, 1):
            x.annotate(
                "",
                xy=(-0.5 + sign * offset, 0.35),
                xytext=(-0.5 + sign * 0.22, 0.35),
                arrowprops=dict(
                    arrowstyle="-|>",
                    mutation_scale=11,
                    color="#aa9d9d",
                    lw=1.2,
                    shrinkA=0,
                    shrinkB=0,
                ),
            )
        x.text(
            -0.5, -0.83, r"$\frac{\mathrm{Tr}}{2}$", va="top", ha="center", fontsize=20
        )
        x.text(1, -0.89, r"$1$", va="top", ha="center", fontsize=16)
        x.legend(
            loc="upper left",
            bbox_to_anchor=(-0.04, 1.11),
            borderaxespad=0,
            handletextpad=0.4,
            fontsize=15,
        )
        _save(f, root, "Fig2A_" + name)
        np.savez(
            root / ("Fig2A_" + name + ".npz"),
            illustration=True,
            lambda_J=[-0.72, -0.28],
            lambda_Js=[-0.5 - offset, -0.5 + offset],
            delta=np.sqrt(offset**2 - 0.22**2),
        )


def peak(q, d):
    """Exact sigma_max of the stable 2x2 EI propagator; q=Tr(J)/2, d=Delta.

    J has determinant zero. log gain = -(1-q)t +
    asinh(hypot(q,d) sinh(qt) / q). At q=0 use the analytic limit.
    """
    q, d = np.broadcast_arrays(np.asarray(q, float), np.asarray(d, float))
    a = 1 - q
    b = np.hypot(q, d)
    ok = q < 0.5
    active = ok & (b > a)
    den = np.where(active, b * b * (1 - 2 * q), 1)
    s = np.sqrt(np.where(active, (b * b - a * a) / den, 0))
    t = np.divide(np.arcsinh(q * s), q, out=np.array(s, copy=True), where=q != 0)
    gain = np.exp(np.arcsinh(b * s) - a * t)
    return np.where(ok, gain, np.nan), np.where(ok, t, np.nan)


def fig2b(out):
    root = Path(out)
    delta = np.linspace(0, 6, 1201)
    tau = np.array([1.0, 0.8, 0.5, 1 / 3])
    f, x = _axis(3.65, 3.04)
    colors = ["#8acabd", "#ff7b7c", "#d42c44", "#5b0713"]
    peaks = []
    times = []
    for i, (t, lab) in enumerate(zip(tau, ["1.0", "0.8", "0.50", "0.33"])):
        best = np.sqrt(np.maximum(t * t - 1 / np.maximum(delta, 1e-20) ** 2, 0.0))
        vals = np.exp(np.arcsinh(delta * best) - best / t)
        peaks.append(vals)
        times.append(best)
        x.plot(
            delta,
            vals,
            ls="--" if i == 0 else "-",
            label=r"$\tau$ = " + lab,
            color=colors[i],
            lw=2.8,
        )
    x.set(
        xlabel=r"Non-normal parameter $\Delta$",
        ylabel=r"Amplification $\sigma_1^*$",
        xlim=(0, 6),
        ylim=(1, 4.65),
        xticks=[0, 2, 4, 6],
        yticks=[1, 2, 3, 4],
    )
    x.legend(
        loc="upper left",
        bbox_to_anchor=(0, 1.06),
        handlelength=2.35,
        borderaxespad=0.25,
        fontsize=15,
    )
    _save(f, root, "Fig2B")
    np.savez_compressed(
        root / "Fig2B.npz",
        delta=delta,
        tau=tau,
        trace=2 * (1 - 1 / tau),
        gain=peaks,
        peak_time=times,
    )


def fig2c(out):
    root = Path(out)
    w = np.linspace(0, 3, 601)
    k = np.linspace(0, 5, 801)
    W, K = np.meshgrid(w, k)
    q = 0.5 * W * (1 - K)
    d = 0.5 * W * (1 + K)
    gain, t = peak(q, d)
    amp_boundary = 2 / (1 - k + np.sqrt(2 * (1 + k * k)))
    w2 = w[w >= 1]
    stable_boundary = 1 - 1 / w2
    colors = LinearSegmentedColormap.from_list(
        "paper", ["#ffffff", "#b0d6f1", "#5899c8"]
    )
    f, x = _axis(3.04, 3.19)
    im = x.imshow(
        gain,
        origin="lower",
        extent=(-0.0025, 3.0025, -0.003125, 5.003125),
        cmap=colors,
        vmin=1,
        vmax=1.5,
        interpolation="nearest",
        aspect="auto",
    )
    x.plot(amp_boundary, k, color="#555555", lw=0.85)
    x.fill_between(
        w2,
        0,
        stable_boundary,
        facecolor="white",
        edgecolor="#ff5252",
        hatch="//",
        linewidth=0,
    )
    x.plot(w2, stable_boundary, color="#ff5252", lw=1.4)
    x.axhline(1, color="#555555", ls="--", lw=1.25)
    x.text(
        0.4,
        2.65,
        "Monotonic",
        ha="center",
        va="center",
        color="#505050",
        rotation=90,
        fontsize=14,
    )
    x.text(
        1.6, 3.8, "Amplified", ha="center", va="center", color="#505050", fontsize=14
    )
    x.set(
        xlim=(0, 3),
        ylim=(0, 5),
        xlabel=r"Excitatory weight $w$",
        ylabel=r"(Rel.) inhibitory weight $k$",
        xticks=[0, 1, 2, 3],
        yticks=np.arange(6),
    )
    x.spines["top"].set_visible(True)
    x.spines["right"].set_visible(True)
    bar = f.colorbar(
        im, cax=x.inset_axes([1.065, 0, 0.051, 1.0]), ticks=np.arange(1, 1.51, 0.1)
    )
    bar.set_label(r"Amplification $\sigma_1^*$")
    for tlabel in x.get_yticklabels() + x.get_xticklabels() + bar.ax.get_yticklabels():
        tlabel.set_fontfamily("DejaVu Serif")
    _save(f, root, "Fig2C")
    np.savez_compressed(
        root / "Fig2C.npz",
        w=w,
        k=k,
        gain=gain,
        peak_time=t,
        stable=q < 0.5,
        amp_boundary_w=amp_boundary,
        stable_boundary_w=w2,
        stable_boundary_k=stable_boundary,
    )


def verify2():
    from scipy.optimize import minimize_scalar

    errs = []
    for tau in [1.0, 0.8, 0.5, 1 / 3]:
        for d in [0.5, 1.5, 4, 6]:
            t = np.sqrt(max(0, tau**2 - 1 / d**2))
            G = np.array([[-1 / tau, 2 * d], [0.0, -1 / tau]])
            errs.append(
                abs(svdvals(expm(t * G))[0] - np.exp(np.arcsinh(d * t) - t / tau))
            )
    for w, k in [
        (0.4, 1),
        (1.05, 0.35),
        (2.99, 0.7),
        (2.0, 1.0),
        (2.51, 3.8),
        (0.77, 5.0),
        (2.9, 5.0),
    ]:
        g, t = peak(0.5 * w * (1 - k), 0.5 * w * (1 + k))
        G = np.array([[w, -k * w], [w, -k * w]]) - np.eye(2)
        fun = lambda s: -svdvals(expm(s * G))[0]
        opt = minimize_scalar(
            fun, bounds=(0, 80), method="bounded", options={"xatol": 1e-11}
        )
        errs.append(abs(g - max(-opt.fun, 1)))
    assert max(errs) < 1e-8
    return float(max(errs))


def main(out):
    root = Path(out)
    root.mkdir(parents=True, exist_ok=True)
    (root / "README.md").write_text(
        """# Bondanelli & Ostojic 2020 · Fig. 1–2
Source https://doi.org/10.1371/journal.pcbi.1007655

- Fig. 1A/B/C are independent realizations, not digitized traces. Two untrained 200-unit Gaussian networks. Traces are units 0–9, PC axes from uncentered SVD to preserve the zero equilibrium. One unit-norm initial perturbation per network. All panels use the same response. No error bars or independent-trial claims.
- The paper does not identify the original seeds, unit indices, perturbation vectors, PCA centering or PC signs. Seeds 42 and 123 were selected for illustrative behavior. For g=0.5 use a normalized Gaussian input. For g=0.9 use the right singular vector at time 3. Sign is oriented for display. The exact propagator is sampled every 0.1 through 40.
- Fig. 2A is a schematic of eigenvalue separation. Coordinates illustrate the relationship and are not measurements.
- Fig. 2B/C use analytical maxima of the singular value. The colormap saturates at 1.5 as in the paper, but numerical outputs contain uncapped gain. NaN marks the unstable region, where a finite stable-system gain is not defined.
- fig1(out, response, time, prefix='LDS') accepts real displacement arrays [time, unit]. No rescaling of inputs. Each NPZ and JSON accompanies three separate plots.
""",
        encoding="utf8",
    )
    records = reference1(root)
    with plt.rc_context():
        _style()
        fig2a(root)
        plt.rcParams.update(
            {
                "axes.labelsize": 16,
                "axes.linewidth": 1.6,
                "xtick.labelsize": 15.5,
                "ytick.labelsize": 15.5,
                "xtick.major.width": 1.5,
                "ytick.major.width": 1.5,
                "xtick.major.size": 4.2,
                "ytick.major.size": 4.2,
                "axes.labelpad": 7.0,
            }
        )
        fig2b(root)
        fig2c(root)
    summary = dict(reference=DOI, fig1=records, fig2_verification=verify2())
    (root / "verification.json").write_text(
        json.dumps(summary, indent=2), encoding="utf8"
    )
    names = [p for p in root.iterdir() if p.is_file() and p.name != "SHA256SUMS"]
    (root / "SHA256SUMS").write_text(
        "".join(
            hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.name + "\n"
            for p in sorted(names)
        ),
        encoding="utf8",
    )
    return summary


if __name__ == "__main__":
    print(
        json.dumps(
            main(sys.argv[1] if len(sys.argv) > 1 else "bondanelli_panels"), indent=2
        )
    )
