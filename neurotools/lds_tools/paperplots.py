"""Publication comparisons. Show assumptions, scales, and the observed data."""

import numpy as np
from .plots import plt, save, blue, red, green, matrix
from matplotlib.lines import Line2D
from matplotlib.colors import Normalize

ink = "#162f44"
palette = ["#bc552e", "#3e944e", "#ca3139", "#8565ab", "#885442", "#3174ad"]


def axis_pair(x, z, **kw):
    x.plot(z[:, 0], z[:, 1], **kw)


def arrow(ax, z, c):
    if len(z) < 2:
        return
    k = np.argmax(np.linalg.norm(np.diff(z, axis=0), axis=1))
    ax.annotate(
        "",
        xy=z[k + 1],
        xytext=z[k],
        arrowprops=dict(arrowstyle="->", color=c, mutation_scale=11, lw=1.25),
    )


def pcs(z):
    _, s, v = np.linalg.svd(z, full_matrices=False)
    return np.pad(z @ v[:2].T, ((0, 0), (0, max(0, 2 - len(v))))), s**2 / max(
        1e-20, s @ s
    )


def labels(ax):
    ax.set(xlabel="PC 1", ylabel="PC 2", aspect="equal")


def color(i):
    return palette[i] if 0 <= i < 6 else plt.cm.tab20(i % 20)


def legend(ax, **kw):
    h, l = ax.get_legend_handles_labels()
    if l:
        ax.legend(dict(zip(l, h)).values(), dict.fromkeys(l).keys(), fontsize=8, **kw)


def flow(ax, a, finite=False, vmax=None):
    g = a["grid"]
    f = a["finite" if finite else "flow"]
    x = g[0, :, 0]
    y = g[:, 0, 1]
    speed = np.linalg.norm(f, axis=-1)
    z = ax.pcolormesh(x, y, speed, cmap="viridis", shading="gouraud", vmin=0, vmax=vmax)
    if "projection" in a:
        r = np.s_[::4, ::4]
        ax.quiver(
            g[r][..., 0],
            g[r][..., 1],
            f[r][..., 0],
            f[r][..., 1],
            angles="xy",
            color="white",
            scale_units="xy",
            scale=2,
            width=0.006,
        )
    else:
        ax.streamplot(
            x,
            y,
            f[..., 0],
            f[..., 1],
            color="white",
            density=0.79,
            linewidth=0.65,
            arrowsize=0.75,
        )
    prefix = "finite_" if finite else ""
    if prefix + "tags" in a:
        tags = a[prefix + "tags"]
        for tag, fc, marker in [
            ("stable", ink, "o"),
            ("saddle", "white", "o"),
            ("source", red, "D"),
            ("marginal", "0.7", "."),
        ]:
            w = a[prefix + "roots2d"][tags == tag]
            if len(w):
                ax.scatter(
                    *w.T,
                    s=39,
                    marker=marker,
                    facecolor=fc,
                    edgecolor=ink if tag == "saddle" else "white",
                    lw=1,
                    zorder=5,
                    label=tag,
                )
    ax.set(
        aspect="equal",
        xlabel="PC 1" if "projection" in a else "κ₁",
        ylabel="PC 2" if "projection" in a else "κ₂",
    )
    return z


def improved(name, a, path):
    def finish(fig, title, sub):
        title = title + "    /    " + str(a["name"]) if "name" in a else title
        if "delay" in a:
            title += f"  ·  d={int(a['delay'])}"
        fig.suptitle(
            title + "\n" + sub,
            color=ink,
            fontsize=11,
            fontweight="medium",
            linespacing=1.55,
        )
        save(fig, path / "plot")
        return True

    def panel(n=3, h=3.55, w=10.8):
        plt.rcParams.update(
            {
                "font.size": 9,
                "axes.titlesize": 10,
                "axes.labelsize": 9,
                "xtick.labelsize": 8,
                "ytick.labelsize": 8,
                "legend.fontsize": 8,
                "axes.titlepad": 8,
            }
        )
        return plt.subplots(1, n, figsize=(w, h), layout="constrained")

    unit = "Step" if a.get("discrete") else "Model time"
    if name == "analyze_fixed_points" and "paths" in a:
        fig, (x, z, y) = panel(3, 4.45, 12.5)
        use3 = a["projected"].shape[1] == 3 and a["variance"][2] > 1.0e-9
        if use3:
            x.remove()
            x = fig.add_subplot(131, projection="3d")
            x.view_init(elev=23, azim=-52)
            x.set(xlabel="PC1", ylabel="PC2", zlabel="PC3")
            x.tick_params(pad=0, labelsize=7)
        if len(a["points"]) > 1:
            idx = np.unique(a["group"][a["group"] >= 0], return_index=True)
            order = idx[0][np.argsort(idx[1])]
            im = z.imshow(
                a["full_distances"][np.ix_(order, order)], cmap="magma", vmin=0
            )
            fig.colorbar(im, ax=z, shrink=0.67)
            z.set(
                xlabel="Candidate by first hit",
                ylabel="Candidate",
                title="Full state distances",
            )
        elif len(a["points"]) == 1:
            dist = np.linalg.norm(a["starts"] - a["points"][0], axis=1)
            z.plot(np.arange(len(dist)), dist, "o", color=green, ms=4)
            z.set(
                title="One candidate · all starts",
                xlabel="Initialization",
                ylabel="Distance to candidate",
            )
        else:
            z.set_axis_off()
        for z in a["paths"]:
            x.plot(*z[:, : 3 if use3 else 2].T, color=blue, lw=0.9, alpha=0.45)
        for z in a.get("unstable_paths", []):
            x.plot(*z[:, : 3 if use3 else 2].T, color=red, lw=1)
        for tag, c, m in [
            ("stable", ink, "x"),
            ("unstable", red, "o"),
            ("marginal", green, "D"),
            ("unclassified", "0.6", "^"),
        ]:
            w = a["projected"][a["stability"] == tag]
            if len(w):
                x.scatter(
                    *w[:, : 3 if use3 else 2].T,
                    c=c,
                    marker=m,
                    s=36,
                    label=tag + " · " + str(len(w)),
                    zorder=5,
                )
        if not use3:
            labels(x)
        legend(x, loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2)
        x.set_title("Task paths and frozen roots")
        y.plot(
            np.arange(len(a["attempt_speed"])),
            np.maximum(a["attempt_speed"], 1e-17),
            "o",
            color=blue,
            ms=4,
        )
        y.set(
            yscale="log",
            xlabel="Initialization",
            ylabel="Residual norm",
            title="All starts  ·  floor at 1e−17",
        )
        y.set_ylim(min(y.get_ylim()[0], 1e-17), max(y.get_ylim()[1], 1e-7))
        finish(
            fig,
            "Fixed points in shared task PCs",
            f"PC1 + PC2 retain {100 * sum(a['variance'][:2]):.1f}%   ·   {len(a.get('unstable_paths', []))} unstable rollouts   ·   {a.get('visual_groups', 0)} PC1/2 pairs at 4 decimals",
        )
        return True
    if name == "local_linearization":
        fig, (x, y) = panel(2, 4, 8.2)
        ev = a["eigenvalues"]
        dis = a.get("discrete", False)
        if dis:
            z = np.exp(1j * np.linspace(0, 2 * np.pi, 201))
            x.plot(z.real, z.imag, ls="--", color="0.6")
            x.set_aspect("equal")
            msg = f"Map spectral radius {max(abs(ev)):.4g}"
        else:
            x.axvline(0, ls="--", color="0.45")
            msg = f"Generator max Re λ {max(ev.real):.4g}"
        x.scatter(ev.real, ev.imag, s=21, color=blue, alpha=0.68)
        x.set(xlabel="Real part", ylabel="Imaginary part", title="Eigenvalues")
        t = a["timescales"]
        t = np.sort(t[np.isfinite(t)])[::-1]
        y.plot(np.arange(1, len(t) + 1), t, ".", color=green)
        y.set(
            title=f"Decay time  ·  {len(t)} stable modes",
            xlabel="Ordered mode",
            ylabel=unit,
        )
        return finish(
            fig,
            "Frozen local dynamics",
            msg + f"    ·    drift norm {np.linalg.norm(a['drift']):.2g}",
        )
    if name in ("transient_gain", "perturbation"):
        gain = name == "transient_gain"
        fig, (x, y, z) = panel()
        t = a["time"]
        b = a["fixed_response"] if gain else a["perturbed"] - a["control"]
        top = np.argsort(-np.max(abs(b), 0))[:10]
        x.plot(t, b[:, top], lw=1.1)
        x.set(
            title=f"{len(top)} largest unit responses",
            xlabel=unit,
            ylabel="Change in state",
        )
        scores, expl = pcs(b)
        axis_pair(y, scores, color=blue, lw=1.6)
        arrow(y, scores, blue)
        labels(y)
        y.scatter(*scores[0], c=red, s=28, zorder=4)
        y.scatter(*scores[-1], c=ink, s=22, zorder=5)
        y.set_title(f"Uncentered PCs · {100 * sum(expl[:2]):.1f}%")
        z.plot(
            t,
            np.linalg.norm(b, axis=1),
            color=red,
            lw=2.3,
            label="Fixed direction" if gain else "Nonlinear",
        )
        if gain:
            z.plot(t, a["gain"], "--", color=ink, label="Optimal at each time")
            z.axhline(1, ls=":", color="0.65")
            title = "Frozen linear response"
            msg = f"Peak {a['peak_gain']:.3g} at t={a['peak_time']:g}  ·  drift {a['drift_norm']:.2g}  ·  red start, black end"
        else:
            if "affine" in a:
                z.plot(
                    t,
                    np.linalg.norm(a["linear_delta"], axis=1),
                    "--",
                    color=ink,
                    label="Frozen linear difference",
                )
            title = "Paired nonlinear perturbation"
            msg = "Frozen input   ·   difference from unperturbed path   ·   red start, black end"
        z.set(xlabel=unit, ylabel="Euclidean norm", title="Response magnitude")
        legend(z)
        return finish(fig, title, msg)
    if name == "time_varying_gain":
        fig, (x, y) = panel(2, 3.75, 9.4)
        t = a["time"]
        x.plot(t[:-1], a["rho"], color=blue)
        x.axhline(1, color="0.6", ls=":")
        x.set(
            xlabel="Input step",
            ylabel="Spectral radius",
            title="Instantaneous stability",
        )
        for k, c, ls, l in [
            ("frozen", "0.55", "--", "Frozen at start"),
            ("gain", ink, "-", "Ordered product"),
            ("actual", red, "-", "One direction"),
            ("fd", green, "o", "Finite difference"),
        ]:
            y.plot(t, a[k], ls, color=c, label=l, ms=3, markevery=2 if k == "fd" else 1)
        y.set(
            xlabel="State step",
            ylabel="Norm gain",
            title="Propagators and nonlinear check",
            yscale="log" if min(a["actual"]) > 0 and min(a["fd"]) > 0 else "linear",
        )
        for ax in [x, y]:
            if t[0] <= a["go"] <= t[-1]:
                ax.axvline(a["go"], color=red, ls=":", label="GO")
        legend(y, ncol=2)
        return finish(
            fig,
            "Time-varying dynamics",
            f"Trial {a['trial']}   ·   max |finite difference − prediction| = {a['fd_error']:.2g}",
        )
    if name == "serial_geometry":
        n = len(a["scores"])
        cols = min(n, 5)
        rows = (n + cols - 1) // cols
        if n > 20:
            return False
        halves = "within" in a
        extra = 1 if "empirical" in a and n <= 5 else 0
        fig = plt.figure(
            figsize=(max(8, cols * 2.7), 2.65 * (rows + extra) + 3.8),
            layout="constrained",
        )
        gs = fig.add_gridspec(rows + extra + 1, cols)
        bound = max(abs(a["scores"]).max(), np.max(abs(a.get("observed", 0)))) * 1.23
        for i, z in enumerate(a["scores"]):
            x = fig.add_subplot(gs[i // cols, i % cols])
            if "observed" in a:
                raw = a["observed"][i]
                x.scatter(
                    *raw.T,
                    s=32,
                    facecolors="none",
                    edgecolors=[color(j) for j in range(len(z))],
                    lw=1.1,
                )
                for m, r in zip(z, raw):
                    x.plot(*np.stack([m, r]).T, "--", color="0.78", lw=0.7)
            axis_pair(x, np.vstack((z, z[0])), color="0.55", lw=1)
            for j, point in enumerate(z):
                x.scatter(*point, s=36, color=color(j), zorder=3)
                if len(z) <= 10:
                    x.annotate(
                        str(j + 1),
                        point,
                        xytext=(4, 3),
                        textcoords="offset points",
                        fontsize=8,
                    )
            x.set(
                aspect="equal",
                xlim=(-bound, bound),
                ylim=(-bound, bound),
                xlabel="rPC 1",
                ylabel="rPC 2",
                title=f"S{i + 1}"
                + (
                    f" · raw {100 * a['observed_fraction'][i]:.1f}%"
                    if "observed" in a
                    else f" · {100 * sum(a['explained'][i, :2]):.0f}%"
                ),
            )
        if extra:
            limit = max(1e-8, abs(a["empirical"]).max() * 1.25)
            for i, z in enumerate(a["empirical"]):
                x = fig.add_subplot(gs[rows, i])
                energy = a["empirical_energy"][i]
                if a["empirical_tie"][i]:
                    x.bar(np.arange(1, len(energy) + 1), energy, color=green)
                    x.set(
                        title=f"S{i + 1} · plane unresolved",
                        xlabel="Centroid PC",
                        ylabel="Energy fraction",
                        ylim=(0, 1),
                    )
                else:
                    axis_pair(x, np.vstack((z, z[0])), color="0.65", lw=1)
                    for j, p in enumerate(z):
                        x.scatter(*p, s=32, color=color(j), zorder=3)
                        if len(z) <= 10:
                            x.annotate(
                                str(j + 1),
                                p,
                                xytext=(4, 4 if j % 2 == 0 else -8),
                                textcoords="offset points",
                                fontsize=8,
                            )
                    x.set(
                        xlabel="Empirical PC 1",
                        ylabel="Empirical PC 2",
                        aspect="equal",
                        xlim=(-limit, limit),
                        ylim=(-limit, limit),
                        title=f"S{i + 1} · means {100 * sum(energy[:2]):.1f}%",
                    )
        bottom = gs[-1, :].subgridspec(1, 3)
        for j, (k, label, lim) in enumerate(
            [
                ("first_angle_deg", "Smallest angle (°)", 90),
                ("vaf", "Directional VAF", 1),
            ]
        ):
            x = fig.add_subplot(bottom[j])
            if a["ambiguous_plane"].any():
                x.axis("off")
                x.text(0.05, 0.5, "Nonunique PC plane\nComparison suppressed")
            else:
                matrix(x, a[k], label, lim)
        x = fig.add_subplot(bottom[-1])
        if halves and n > 1 and not a["ambiguous_plane"].any():
            for key, c, l in [("within", green, "Within"), ("between", red, "Between")]:
                z = (
                    a[key][:, :, 2:]
                    if key == "within"
                    else a[key][
                        :, np.triu_indices(n, 1)[0], np.triu_indices(n, 1)[1], 2:
                    ]
                )
                x.hist(
                    z.ravel(),
                    bins=np.linspace(0, 1.000001, 21),
                    weights=np.full(z.size, 1 / z.size),
                    alpha=0.6,
                    color=c,
                    label=l,
                )
            x.set(xlabel="VAF", ylabel="Fraction", title="Split estimates")
            legend(x)
        else:
            x.axis("off")
            x.text(0.01, 0.81, "Interpretation", weight="bold", transform=x.transAxes)
            x.text(
                0.01,
                0.68,
                (
                    "Filled: fitted item weights\nOpen: raw item means\nRaw %: energy in fitted plane\nMiddle row: means only\n"
                    if "observed" in a
                    else "Filled: item weights\n"
                )
                + ("Circular basis imposed\n" if a["harmonic"] else "")
                + (
                    "No independent split estimates"
                    if not halves
                    else "Split comparison unavailable"
                )
                + (
                    f"\nCentroid RMS: {np.linalg.norm(a['centroids']) / np.sqrt(a['centroids'].size):.3g}"
                    if "centroids" in a
                    else ""
                ),
                transform=x.transAxes,
                va="top",
                linespacing=1.6,
                fontsize=9,
            )
        return finish(
            fig,
            "Serial-position geometry",
            "First harmonic  ·  circularity is assumed, not evidence"
            if a["harmonic"]
            else "Item weights  ·  common scale, independently rotated rank planes",
        )
    if name == "trajectory_pca":
        fig, axs = panel(3, 3.9, 11.3)
        Z = a["display"]
        t = a.get("time", np.arange(Z.shape[1]))
        g = int(a.get("go", -1))
        both = str(a.get("mode", "")) == "I"
        n = int(a.get("condition_count", len(Z)))
        labs = a.get("labels")
        for i, z in enumerate(Z):
            c = (
                color(int(labs[i, 0]))
                if labs is not None and labs.ndim == 2
                else color(i % 6)
            )
            one = i % max(n, 1) == 0
            style = dict(
                color=c,
                alpha=0.95 if one else 0.29,
                lw=1.65 if one else 0.75,
                ls="--" if both and i >= n else "-",
            )
            axis_pair(axs[0], z, **style)
            if one:
                arrow(axs[0], z, c)
                if 0 <= g < len(t):
                    axs[0].scatter(*z[g], c=ink, s=26, marker="D", zorder=4)
            for j, x in enumerate(axs[1:]):
                x.plot(t, z[:, j], **style)
        labels(axs[0])
        axs[0].set_title("Shared trajectory plane")
        for j, x in enumerate(axs[1:]):
            x.set(
                xlabel="Model time" if "time" in a else "State step",
                ylabel=f"PC {j + 1}",
                title=f"PC {j + 1}  ·  {a['explained'][j] * 100:.1f}% of fit variance",
            )
            if "events" in a:
                for k, column in enumerate(a["events"].T):
                    valid = column[column >= 0]
                    if len(valid):
                        center = np.median(t[valid])
                        x.axvline(center, color="0.6", lw=0.6, ls=":")
                        if j == 0:
                            x.text(
                                center,
                                0.98 if k % 2 == 0 else 0.84,
                                f"S{k + 1}",
                                transform=x.get_xaxis_transform(),
                                fontsize=7,
                                ha="center",
                                va="top",
                            )
                x.set_xlim(
                    t[0],
                    min(t[-1], max(t[1], t[max(0, a["events"].max())] * 2.2))
                    if j == 0
                    else t[-1],
                )
            if 0 <= g < len(t):
                x.axvline(t[g], ls=":", color=ink, label="GO")
                legend(x)
        sub = (
            ("Color: first item" if labs is not None else "Trial traces")
            + ("    ·    dashed: direct LDS" if both else "")
            + ("    ·    aligned" if a["aligned"] else "")
            + ("    ·    condition mean removed" if a["demeaned"] else "")
        )
        if "events" in a:
            sub += "    ·    PC1 zoom / median readouts"
        return finish(fig, "Population trajectories", sub)
    if name == "population_flow":
        finite = "finite" in a
        fig, axs = panel(2 if finite else 1, 4.8, 9.4 if finite else 6)
        vmax = max(
            np.linalg.norm(a[k], axis=-1).max()
            for k in (["finite", "flow"] if finite else ["flow"])
        )
        for i, x in enumerate(np.atleast_1d(axs)):
            z = flow(x, a, finite and i == 0, vmax)
            x.set_title(
                "Finite loadings" if finite and i == 0 else "Gaussian mean field"
            )
            legend(x, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.19))
        fig.colorbar(z, ax=axs, label="Speed", shrink=0.73)
        return finish(
            fig,
            "Rank-two population dynamics",
            "Zero-bias surrogate  ·  continuous drift, not task rollouts"
            if a.get("surrogate") or "surrogate" in str(a.get("name", ""))
            else "Zero-mean populations  ·  numerical root samples only",
        )
    if name == "fit_populations":
        if "strict_fraction" not in a:
            return False
        fig, (x, y, z) = panel(3, 3.8)
        for ax, field, lab, title in [
            (x, "features", "labels", "Trained"),
            (y, "resampled", "sample_labels", "Resampled · draw 1"),
        ]:
            f = a[field]
            i = a["rank"]
            ax.scatter(
                f[:, 0],
                f[:, i],
                c=a[lab],
                cmap="tab10",
                s=17,
                alpha=0.8,
                vmin=0,
                vmax=9,
            )
            ax.set(xlabel="Left loading 1", ylabel="Right loading 1", title=title)
        x.sharex(y)
        x.sharey(y)
        for j in [0, 1]:
            v = np.vstack([a["features"], a["resampled"]])[:, j * a["rank"]]
            (x.set_xlim if j == 0 else x.set_ylim)(
                v.min() - 0.06 * np.ptp(v), v.max() + 0.06 * np.ptp(v)
            )
        t = a["delays"]
        w = a["strict_fraction"]
        z.plot(t, w[0], "-o", color=blue, label="Trained")
        z.plot(
            t, w[1], ls="none", marker="o", mfc="none", mec=ink, ms=8, label="Relabeled"
        )
        z.fill_between(t, w[2:].min(0), w[2:].max(0), color=red, alpha=0.22)
        z.plot(t, w[2:].mean(0), "-s", color=red, label="Draw mean")
        z.set(
            ylim=(-0.06, 1.06),
            xlabel="Delay (steps)",
            ylabel="Strict fraction",
            title="Task preservation",
        )
        legend(z)
        return finish(
            fig,
            "Joint loading resampling",
            f"{len(a['weights'])} populations   ·   {len(w) - 2} draws, min–max band   ·   {a['strict_mask'].shape[-1]} trials per delay",
        )
    if name == "parameter_sweep":
        fig, (x, y, z) = panel(3, 3.8)
        for i, v in enumerate(a["values"]):
            w = a[f"{i}_points"]
            tag = a[f"{i}_stability"]
            for key, c, m in [
                ("stable", blue, "o"),
                ("unstable", red, "x"),
                ("marginal", green, "^"),
            ]:
                p = w[tag == key]
                if len(p):
                    for ax, arr in [(x, p @ a["axis"]), (y, p.var(1))]:
                        ax.scatter(
                            np.full(len(p), v), arr, c=c, marker=m, label=key, s=22
                        )
            z.scatter(v, sum(tag == "stable"), color=blue, label="Stable")
            z.scatter(
                v,
                sum(a[f"{i}_point_type"] == "fixed"),
                facecolors="none",
                edgecolors=ink,
                s=62,
                label="Found",
            )
        for ax, msg in zip(
            [x, y, z],
            ["Leading left singular axis", "Across-unit variance", "Distinct roots"],
        ):
            ax.set(
                xlabel="Input scale" if a["mode"] == "input" else "W multiplier",
                ylabel=msg,
            )
        for ax in (x, y):
            ax.ticklabel_format(axis="y", useOffset=False, style="plain")
            ax.margins(y=0.14)
        z.set_ylim(0, max(z.get_ylim()[1] * 1.2, 1))
        legend(z)
        legend(x)
        return finish(
            fig,
            "Fixed-point scan",
            "Reference axis held fixed   ·   sampled roots only, no branch matching",
        )
    if name == "low_rank_analysis":
        fig, (x, y, z) = panel(3, 3.8)
        r = a["M"].shape[1]
        k = np.arange(1, len(a["energy"]) + 1)
        x.plot(k, a["energy"], color=blue)
        x.scatter(r, a["energy"][r - 1], color=red, zorder=4)
        x.set(
            ylim=(0, 1.05),
            xlabel="Rank",
            ylabel="Cumulative energy",
            title=f"Rank {r} · {100 * a['energy'][r - 1]:.1f}%",
        )
        im = y.imshow(
            a["overlap"],
            cmap="RdBu_r",
            norm=Normalize(-abs(a["overlap"]).max(), abs(a["overlap"]).max()),
        )
        y.set(title="Overlap  NᵀM / units", xlabel="Left mode", ylabel="Right mode")
        if r <= 6:
            for i, j in np.ndindex(r, r):
                y.text(
                    j,
                    i,
                    f"{a['overlap'][i, j]:.2f}",
                    ha="center",
                    va="center",
                    color="white"
                    if abs(a["overlap"][i, j]) > 0.6 * abs(a["overlap"]).max()
                    else ink,
                )
            y.set_xticks(range(r), range(1, r + 1))
            y.set_yticks(range(r), range(1, r + 1))
        else:
            fig.colorbar(im, ax=y, shrink=0.7)
        if "flow" in a and a["flow"].ndim == 3:
            im = flow(z, a)
            fig.colorbar(im, ax=z, shrink=0.7, label="Speed")
            if "projection" in a:
                z.set_title("Full map · PC section")
                msg = f"Out-of-plane drift norm ratio {100 * a['offplane']:.1f}%   ·   instantaneous section only"
            else:
                z.set_title("Truncated latent flow")
                msg = "Tanh model  ·  truncated dynamics"
        elif "flow" in a:
            z.plot(a["grid"].ravel(), a["flow"].ravel())
            z.set(xlabel="κ", ylabel="Drift")
            msg = "Rank-one truncation"
        else:
            z.plot(k, a["singular"], color=blue)
            z.set(xlabel="Mode", ylabel="Singular value", title="Connectivity spectrum")
            msg = "Connectivity only  ·  no latent closure assumed"
        return finish(fig, "Low-rank structure of " + str(a["field"]), msg)
    return False
