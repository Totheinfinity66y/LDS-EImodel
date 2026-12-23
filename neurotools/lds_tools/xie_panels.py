"""Independent Xie et al. (Science 2022) Fig. 2 renderers.

Use draw_a, draw_bc, draw_d for data. publication digitizes the published
summaries, never substitutes digitized points for trial-level measurements.
"""

from pathlib import Path
import hashlib, csv, json
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib import font_manager
from matplotlib.ticker import FuncFormatter

INK = "#231f20"
ITEMS = ["#0a6eb0", "#e87b26", "#329746", "#c82d28", "#8b65a2", "#87584d"]
ORDER = ("1-3", "3-1", "1-2", "2-1", "2-3", "3-2", "1-1", "2-2", "3-3")
COLORS = [
    "#87936d",
    "#beda94",
    "#9acbe9",
    "#7998c9",
    "#cf8665",
    "#f1b298",
    "#805020",
    "#737171",
    "#b5b5b6",
]
PAIRS = ((0, 1), (1, 2), (0, 2))
NAMES = [
    "Fig2A_rank1",
    "Fig2A_rank2",
    "Fig2A_rank3",
    "Fig2B_angle",
    "Fig2C_VAF",
    "Fig2D_index",
    "Fig2D_item",
]
FONT = next(
    (
        n
        for n in ["Helvetica", "Arial", "Liberation Sans"]
        if n in {f.name for f in font_manager.fontManager.ttflist}
    ),
    "DejaVu Sans",
)
S = 2.6


def _fig(w, h):
    return plt.figure(
        figsize=(w * S / 72, h * S / 72), facecolor="white", layout="none"
    )


def _save(fig, out, name):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with matplotlib.rc_context(
        {
            "savefig.bbox": None,
            "pdf.fonttype": 42,
            "svg.fonttype": "none",
            "font.family": FONT,
        }
    ):
        for ext in ("png", "pdf", "svg"):
            fig.savefig(
                out / (name + "." + ext), dpi=300, facecolor="white", bbox_inches=None
            )
    plt.close(fig)


def _csv(p, head, rows):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)


def _axes(fig, rect):
    a = fig.add_axes(rect)
    a.grid(False)
    a.tick_params(
        direction="out",
        length=S,
        width=0.5 * S,
        pad=1.8 * S,
        labelsize=6 * S,
        colors=INK,
    )
    for name, sp in a.spines.items():
        sp.set_visible(name in ("left", "bottom"))
        sp.set_color(INK)
        sp.set_linewidth(0.5 * S)
    a.set_facecolor("white")
    for lab in (
        a.xaxis.label,
        a.yaxis.label,
        *a.get_xticklabels(),
        *a.get_yticklabels(),
    ):
        lab.set_fontfamily(FONT)
        lab.set_color(INK)
    return a


def _t(x, y, s, ax, size=6, c=INK, **kw):
    return ax.text(
        x,
        y,
        s,
        color=c,
        fontsize=size * S,
        fontfamily=FONT,
        ha="center",
        va="center",
        clip_on=False,
        **kw,
    )


def _num(z):
    return f"{z:.3g}" if z else "0"


def _finite(x, name, shape):
    x = np.asarray(x, float)
    if x.shape != shape or not np.isfinite(x).all():
        raise ValueError(f"{name} must be finite with shape {shape}")
    return x


def _nice(x):
    if x <= 1e-15:
        return 1.0
    base = 10.0 ** np.floor(np.log10(x))
    return min(q * base for q in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10) if q * base >= x)


def _space(z, out, index, scale, early=None):
    item = index == 6
    side = 56 if item else 67
    leftpad = 11 if item else 6.75 if index == 0 else 2.49
    bottompad = 5.4 if item else 2.0
    left = leftpad + 23 + max(0, len(_num(scale)) - 1) * 3.65
    bottom = bottompad + 21
    w, h = (
        left + side + 10 + max(0, len(_num(scale)) - 3) * 2,
        bottom + side + (8 if item else 20),
    )
    fig = _fig(w, h)
    a = _axes(fig, [left / w, bottom / h, side / w, side / h])
    a.set_aspect("equal", adjustable="box")
    a.set_xlim(-scale, scale)
    a.set_ylim(-scale, scale)
    ticks = [-scale, 0, scale]
    a.set_xticks(ticks, [_num(t) for t in ticks])
    a.set_yticks(ticks, [_num(t) for t in ticks])
    a.spines["bottom"].set_position(("outward", bottompad * S))
    a.spines["left"].set_position(("outward", leftpad * S))
    a.set_xlabel("Item dim1" if item else "rPC1", fontsize=7 * S, labelpad=1 * S)
    a.set_ylabel("Item dim2" if item else "rPC2", fontsize=7 * S, labelpad=1 * S)
    if not item:
        _t(0.5, 1.17, f"Rank-{index + 1} subspace", a, 7, transform=a.transAxes)
    if early is not None:
        a.scatter(
            *early.T,
            s=(5.4 * S) ** 2,
            c=ITEMS,
            alpha=[0.44, 0.52, 0.53][index],
            lw=0,
            clip_on=False,
        )
    a.plot(
        *z[[0, 1, 2, 3, 4, 5, 0]].T,
        lw=(0.75 if item else 0.5) * S,
        color="#9e9f9f" if item else "#727172",
        clip_on=False,
    )
    a.scatter(
        *z.T,
        s=(5.4 * S) ** 2,
        c=ITEMS
        if not item
        else ["#2a6ea7", "#e57938", "#4b9747", "#bf3735", "#8367a3", "#845751"],
        lw=0,
        clip_on=False,
        zorder=4,
    )
    if index == 2:
        prior = []
        fig.canvas.draw()
        for i, (x, y) in enumerate(z):
            dx, dy = [(2, -6), (-2, 5), (1, 6), (6, 1), (7, 2), (4, -6)][i]
            for a1, b1 in [(dx, dy)] + [
                (r * np.cos(t), r * np.sin(t))
                for r in (6, 10, 14, 18)
                for t in np.linspace(0, 2 * np.pi, 16, endpoint=False)
            ]:
                point = np.array([x, y]) / scale * 33.5 + [a1, b1]
                if (
                    abs(point).max() <= 35
                    and min(np.linalg.norm(z / scale * 33.5 - point, axis=1)) > 4.8
                    and all(np.linalg.norm(v - point) > 5.8 for v in prior)
                ):
                    break
            prior.append(point)
            _t(*(point / 33.5 * scale), str(i + 1), a, 6, zorder=6)
    _save(fig, out, NAMES[index])


def draw_a(scores, early, out_dir, scale=None):
    """Rotated late scores and optional sample-onset projections on the SAME axes."""
    z = _finite(scores, "scores", (3, 6, 2))
    e = None if early is None else _finite(early, "early", (3, 6, 2))
    m = max(abs(z).max(), abs(e).max() if e is not None else 0.0)
    if scale is None:
        scale = _nice(m * 1.03)
    if scale <= 0 or m > 1.15 * scale:
        raise ValueError("Axis range would obscure items")
    for j in range(3):
        _space(z[j], out_dir, j, scale, None if e is None else e[j])
    _csv(
        Path(out_dir) / "Fig2A.csv",
        ["rank", "item", "rPC1", "rPC2", "onset1", "onset2"],
        (
            [r + 1, j + 1, *z[r, j], *(e[r, j] if e is not None else ("", ""))]
            for r in range(3)
            for j in range(6)
        ),
    )


def _angle(mean, sd, out):
    fig = _fig(124, 106)
    a = _axes(fig, [0.191, 0.17, 0.659, 0.656])
    above = "#d35027"
    below = "#898989"
    low = min(10, 10 * np.floor((mean - sd).min() / 10))
    hi = max(90, 10 * np.ceil((mean + sd).max() / 10))
    a.set(xlim=(0.7, 3.3), ylim=(low, hi))
    a.tick_params(axis="both", colors=below, direction="in")
    a.spines["left"].set_color(below)
    a.spines["bottom"].set_color("#737171")
    a.set_xticks([1, 2, 3], ["1-1", "2-2", "3-3"])
    a.set_xlabel("Control", fontsize=7 * S, labelpad=1 * S, color=below)
    a.set_ylabel("Principal angle (deg)", fontsize=7 * S, labelpad=1.6 * S)
    ticks = np.arange(10, 91, 20) if (low, hi) == (10, 90) else np.linspace(low, hi, 6)
    a.set_yticks(ticks, [_num(t) for t in ticks])
    for m, s, c in zip(mean, sd, [above, below]):
        a.errorbar(
            [1, 2, 3],
            m,
            yerr=s,
            fmt="-",
            lw=0.75 * S,
            capsize=1.48 * S,
            capthick=0.75 * S,
            color=c,
            clip_on=False,
        )
    top = a.secondary_xaxis("top")
    right = a.secondary_yaxis("right")
    top.set_xticks([1, 2, 3], ["1-2", "2-3", "1-3"])
    right.set_yticks(ticks, [_num(t) for t in ticks])
    top.set_xlabel(
        "Between subspaces",
        color=above,
        fontsize=7 * S,
        fontfamily=FONT,
        labelpad=1.8 * S,
    )
    for ax in (top, right):
        ax.tick_params(
            direction="in",
            colors=above,
            length=S,
            width=0.5 * S,
            labelsize=6 * S,
            pad=1 * S,
        )
        for sp in ax.spines.values():
            sp.set_color(above)
            sp.set_linewidth(0.5 * S)
    _save(fig, out, NAMES[3])
    _csv(
        Path(out) / "Fig2B.csv",
        ["pair", "angle_deg", "sd_deg"],
        zip(["1-2", "2-3", "1-3", "1-1", "2-2", "3-3"], mean.ravel(), sd.ravel()),
    )


def _vaf(counts, out, *, published=False):
    """A break is allowed only if no occupied bin intersects the omitted interval."""
    n = counts.sum(1)
    if not np.all(n == n[0]) or not n[0] or counts.shape != (9, 200):
        raise ValueError("nine normalized samples required")
    freq = counts / n[:, None]
    cut = (
        not counts[:, 30:114].any()
        and counts[:, :30].any()
        and counts[:, 114:].any()
        and not counts[:, 184:].any()
    )
    x = np.arange(200) * 0.005
    X = np.where(x >= 0.57, x - 0.40026, x) if cut else x
    xmin, xmax = (-0.02744, 0.521) if cut else (-0.014, 1.014)
    # Preserve published scales whenever supported and legible. A nearly
    # collapsed network may put all nine distributions in just one bin.
    viewticks = np.arange(11) * 0.1
    if not cut:
        occupied_bins = np.flatnonzero(counts.sum(0))
        lo = occupied_bins[0] * 0.005
        hi = (occupied_bins[-1] + 1) * 0.005
        if hi - lo < 0.37:
            step = 0.01 if hi - lo < 0.04 else 0.02 if hi - lo < 0.10 else 0.05
            viewticks = (
                np.arange(
                    max(0, int(np.floor(lo / step)) - 1),
                    min(round(1 / step), int(np.ceil(hi / step)) + 1) + 1,
                )
                * step
            )
            xmin, xmax = viewticks[0] - step * 0.22, viewticks[-1] + step * 0.22
    yhi = (
        1.0
        if freq.max() > 0.90000001
        else 0.9
        if freq.max() > 0.40
        else min(0.5, _nice(freq.max() * 1.05))
    )
    legend_above = any(
        freq[:, i].max() > 0.63 * yhi and 0.22 < (X[i] - xmin) / (xmax - xmin) < 0.89
        for i in range(200)
    )
    h = 98 + 29 * legend_above
    pad = 10 if yhi <= 0.1 else 4 if yhi < 0.9 else 0
    fig = _fig(235 + pad, h)
    a = _axes(fig, [(25 + pad) / (235 + pad), 21 / h, 207.18 / (235 + pad), 72 / h])
    a.set(xlim=(xmin, xmax), ylim=(0, yhi))
    a.tick_params(axis="y", direction="in")
    a.set_xlabel("VAF ratio", fontsize=7 * S, labelpad=1.5 * S)
    a.set_ylabel("Proportion", fontsize=7 * S, labelpad=1.5 * S)
    ticks = [0.0, 0.1, 0.6, 0.7, 0.8, 0.9] if cut else viewticks
    a.set_xticks(
        [v - 0.40026 if cut and v > 0.5 else v for v in ticks], [_num(v) for v in ticks]
    )
    ticks = [0.1, 0.3, 0.5, 0.7, 0.9] if yhi == 0.9 else np.linspace(0, yhi, 6)[1:]
    a.set_yticks(ticks, [_num(t) for t in ticks])
    if cut:
        a.spines["bottom"].set_visible(False)
        a.plot(
            [xmin, 0.1518, 0.1571, 0.1611, 0.1678, xmax],
            [0, 0, 0.062, -0.054, 0, 0],
            color=INK,
            linewidth=0.5 * S,
            clip_on=False,
            zorder=4,
        )
    groups = [(0, 1), (2, 3), (4, 5), (6,), (7,), (8,)]
    if not published:
        groups = [(i,) for i in range(9)]
    # If unrelated pair-groups occupy the same bin, split the bin into lanes.
    # Each directed pair keeps its independent probability height, never a sum.
    occupied = np.stack([freq[list(k)].max(0) > 0 for k in groups])
    widths = 0.005 / np.maximum(1, occupied.sum(0))
    coords = [X + widths * occupied[:i].sum(0) for i in range(len(groups))]
    for group, keys in enumerate(groups):
        for j in keys:
            v = freq[j]
            nz = np.flatnonzero(v)
            a.bar(
                coords[group][nz],
                v[nz],
                width=widths[nz],
                align="edge",
                lw=0,
                color=COLORS[j],
                zorder=1,
            )
    for i, c in enumerate(["#8eaf60", "#538cc4", "#dd8665"] if published else []):
        v = freq[2 * i : 2 * i + 2].min(0)
        nz = np.flatnonzero(v)
        a.bar(
            coords[i][nz],
            v[nz],
            width=widths[nz],
            align="edge",
            color=c,
            lw=0,
            zorder=2,
        )
    for j, k in enumerate(ORDER):
        x0 = [0.249, 0.423, 0.591, 0.758][min(3, j // 2)]
        y0 = (1.37 if legend_above else 0.938) - (j % 2 if j < 6 else j - 6) * (
            0.115 if j < 6 else 0.125
        )
        a.add_patch(
            Rectangle(
                (x0, y0 - 0.0266),
                0.0617,
                0.0532,
                fc=COLORS[j],
                lw=0,
                transform=a.transAxes,
                clip_on=False,
            )
        )
        _t(x0 + 0.088, y0, k, a, 6, transform=a.transAxes)
    _save(fig, out, NAMES[4])
    _csv(
        Path(out) / "Fig2C.csv",
        ["pair", "bin", "left", "right", "n", "count", "proportion"],
        (
            [k, b, b * 0.005, (b + 1) * 0.005, int(n[i]), int(counts[i, b]), freq[i, b]]
            for i, k in enumerate(ORDER)
            for b in range(200)
        ),
    )
    return bool(cut)


def draw_bc(vaf, angles, out_dir):
    """Both arrays are [repeats,3,3]; same-rank diagonal is half 1 to half 2."""
    n = len(vaf)
    if n < 2:
        raise ValueError("repeated splits required")
    v = _finite(vaf, "vaf", (n, 3, 3))
    a = _finite(angles, "angles", (n, 3, 3))
    if v.min() < -1e-10 or v.max() > 1 + 1e-10 or a.min() < 0 or a.max() > 90.0000001:
        raise ValueError("VAF or angle outside its domain")
    mat = np.array([[a[:, i, j] for i, j in PAIRS], [a[:, i, i] for i in range(3)]])
    _angle(mat.mean(2), mat.std(2, ddof=1), out_dir)
    counts = []
    for key in ORDER:
        i, j = (int(k) - 1 for k in key.split("-"))
        values = np.minimum(1.0, np.maximum(0.0, v[:, i, j]))
        counts.append(np.histogram(values, bins=np.linspace(0.0, 1.0, 201))[0])
    return _vaf(np.array(counts), out_dir)


def _gain(mean, sd, out):
    fig = _fig(89, 96)
    a = _axes(fig, [0.38, 0.225, 0.528, 0.66])
    x = np.arange(1, 4)
    if (mean - sd).min() >= 0.52 and (mean + sd).max() <= 1.07:
        a.set_ylim(0.52, 1.07)
        a.set_yticks([0.6, 0.8, 1], ["0.6", "0.8", "1.0"])
    else:
        a.yaxis.set_major_formatter(FuncFormatter(lambda t, _: _num(t)))
        a.margins(y=0.1)
    a.errorbar(
        x,
        mean,
        yerr=sd,
        fmt="-",
        lw=0.75 * S,
        capsize=1.6 * S,
        capthick=0.75 * S,
        color="#2373b2",
    )
    a.set_xlim(0.7, 3.3)
    a.set_xticks(x)
    a.spines["bottom"].set_bounds(1, 3)
    a.spines["bottom"].set_position(("outward", 3 * S))
    a.set_xlabel("Rank", fontsize=7 * S, labelpad=1 * S)
    a.set_ylabel("Modulation index", fontsize=7 * S, labelpad=1 * S)
    _save(fig, out, NAMES[5])
    _csv(Path(out) / "Fig2D_index.csv", ["rank", "index", "sd"], zip(x, mean, sd))


def draw_d(mi, template, out_dir):
    """mi[r,k] is mean(1/sigma) over halves for split r and rank k. Template is normalized."""
    mi = _finite(mi, "mi", (len(mi), 3))
    if len(mi) < 2 or mi[:, 0].mean() <= 0:
        raise ValueError("provide >1 split with positive reference")
    mi = mi / mi[:, 0].mean()
    _gain(mi.mean(0), mi.std(0, ddof=1), out_dir)
    z = _finite(template, "template", (6, 2))
    _space(z, out_dir, 6, _nice(abs(z).max() * 1.03))
    _csv(
        Path(out_dir) / "Fig2D_item.csv",
        ["item", "dim1", "dim2"],
        ([j + 1, *q] for j, q in enumerate(z)),
    )


def _early(ds, start, order):
    # Six overlapping circles were flattened into cubic arcs in the PDF.
    # A cardinal tangent gives two center candidates, only one recurs.
    clusters = []
    for d in ds[start : start + 31]:
        for seg in d["items"]:
            if seg[0] != "c":
                continue
            for a, b in [(seg[1], seg[2]), (seg[-1], seg[-2])]:
                dx, dy = a - b
                if (abs(dx) < 1e-6 and abs(dy) > 0.1) or (
                    abs(dy) < 1e-6 and abs(dx) > 0.1
                ):
                    for sign in (-1, 1):
                        m = [
                            a.x + sign * 2.7 * np.sign(dy),
                            a.y + sign * 2.7 * np.sign(dx),
                        ]
                        for cl in clusters:
                            if np.linalg.norm(np.subtract(cl[0], m)) < 0.01:
                                cl.append(m)
                                break
                        else:
                            clusters.append([m])
    centers = np.array(
        [np.mean(c, 0) for c in sorted(clusters, key=len, reverse=True)[:6]]
    )
    # Order by spatial position: avoids ties in cluster frequency. Colors
    # assigned by visible crescents. Occlusion makes these estimates.
    return centers[centers[:, 0].argsort()[order]]


def _digitize_hist(ds):
    # The published fills separate overlap areas and single-color areas.
    # A height of .8 pt corresponds to one split (1% of probability).
    def pc(y):
        return round((514.525 - y) / 0.8)

    def H(i):
        return pc(ds[i]["rect"].y0)

    def V(i, j, k=1):
        return pc(ds[i]["items"][j][k].y)

    def bars(i):
        return [pc(s[1].y0) for s in ds[i]["items"] if s[0] == "re"]

    def fill(i, values):
        r = ds[i]["rect"]
        x0 = (
            round((r.x0 - 181.485) / 1.88928)
            if r.x0 < 240
            else 120 + round((r.x0 - 256.905) / 1.88928)
        )
        m = np.zeros(200, dtype=int)
        m[x0 : x0 + len(values)] = values
        return m

    c = np.array(
        [
            fill(328, [H(328), H(332)]),
            fill(333, [H(333), H(331)]),
            fill(350, [H(350), H(346), H(344)]),
            fill(348, [H(348), H(348)]),
            fill(341, [H(341), V(339, 2), H(338), H(330), H(335), H(334)]),
            fill(341, [H(341), H(339), H(337), H(336), H(335), H(334)]),
            fill(327, bars(327)),
            fill(329, bars(329)),
            fill(342, bars(342) + [V(342, 5)] * 2),
        ]
    )
    if not np.all(c.sum(1) == 100):
        raise ValueError("Unrecognized vector geometry")
    return c


def publication(pdf_path, out_dir):
    """Recover published summary statistics from a pinned copy of the PDF."""
    import fitz

    pdf = Path(pdf_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    if digest != "95102ec0bf278bfbb94693ae36927b1d031fd9267c2f3d44a0094c44fd60ca85":
        raise ValueError("Use the 9-page NYU PDF of Xie et al., 2022")
    with fitz.open(pdf) as doc:
        p = doc[2]
        ds = p.get_drawings()
        if len(ds) != 385:
            raise ValueError(
                "Unexpected PyMuPDF drawing index; review before digitizing"
            )
        meta = dict(
            source="https://www.cns.nyu.edu/wanglab/publications/pdf/xie.science2022.pdf",
            sha256=digest,
            provenance="Digitized published summaries, not trial-level measurements. Onset estimates from occluded marker arcs are approximate.",
            page=3,
            method="Vector paths in points. 0.8 pt per histogram count. B/D read means and error bars from line endpoints. A/D read closed-path centers.",
            zenodo="https://zenodo.org/records/5739376",
            raw_access="restricted",
        )
        starts = [207, 262, 308, 358]
        centers = [
            (202.599, 381.027),
            (299.709, 381.026),
            (394.587, 381.026),
            (527.167, 473.902),
        ]

        def coords(x, j):
            scale = 5.5833 if j != 3 else 4.66667
            return (np.asarray(x) - centers[j]) / [scale, -scale]

        z = []
        for j, start in enumerate(starts):
            z.append(
                coords(
                    [
                        [
                            (d["rect"].x0 + d["rect"].x1) / 2,
                            (d["rect"].y0 + d["rect"].y1) / 2,
                        ]
                        for d in ds[start : start + 6]
                    ],
                    j,
                )
            )
        early = np.stack(
            [
                coords(_early(ds, i, order), j)
                for j, (i, order) in enumerate(
                    [
                        (168, [4, 5, 3, 1, 0, 2]),
                        (223, [3, 2, 0, 5, 1, 4]),
                        (269, [1, 2, 4, 5, 0, 3]),
                    ]
                )
            ]
        )
        draw_a(np.array(z[:3]), early, out, scale=6)

        def line(k):
            it = ds[k]["items"]
            return np.array([it[0][1].y, it[0][2].y, it[1][2].y])

        def err(ks):
            return np.array([ds[k]["rect"].height for k in ks])

        _angle(
            90 - (np.stack([line(135), line(154)]) - 349.526) / 0.86655,
            np.stack([err([129, 130, 131]), err([148, 149, 150])]) / 0.86655,
            out,
        )
        _vaf(_digitize_hist(ds), out, published=True)
        _gain(1 - (line(372) - 448.507) / 119.60, err([373, 377, 381]) / 119.60, out)
        _space(z[3], out, 6, 6)
        _csv(
            out / "Fig2D_item.csv",
            ["item", "dim1", "dim2"],
            ([j + 1, *q] for j, q in enumerate(z[3])),
        )
        (out / "provenance.json").write_text(
            json.dumps(meta, indent=2), encoding="utf8"
        )


if __name__ == "__main__":
    import sys

    publication(sys.argv[1], sys.argv[2])
