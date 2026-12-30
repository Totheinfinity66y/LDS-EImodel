"""Figures and report built only from reviewed measurements."""

import csv
from html import escape

import numpy as np
from PIL import Image

from .automatic import write
from .review import require

PALETTE = ("#227a79", "#cb672c", "#31619b", "#ad4970", "#7060a6", "#568739")


def section(ax, f, i):
    grid = f["grid"]
    flow = f["flow"][i]
    speed = np.linalg.norm(flow, axis=-1)
    x, y = np.moveaxis(grid, -1, 0)
    unit = flow / np.maximum(speed[..., None], 1.0e-14)
    # Constant length encodes direction only; show unnormalized in-plane speed below.
    color = ax.contourf(x, y, speed, levels=10, cmap="Blues", alpha=0.72)
    s = np.s_[::2, ::2]
    ax.quiver(
        x[s],
        y[s],
        unit[s][..., 0],
        unit[s][..., 1],
        color="#182e46",
        angles="xy",
        scale_units="width",
        scale=18,
        width=0.0045,
        pivot="middle",
    )
    ax.figure.colorbar(color, ax=ax, shrink=0.72, format="%.2g")
    ax.set(xlabel=f["axis_names"][0], ylabel=f["axis_names"][1])
    title = (
        ["Wait", "Cue onset", "Cue offset"][i]
        if len(f["inputs"]) > 1
        else "Frozen input"
    )
    ratio = f["offplane"][i]
    text = ">99.9%" if 0.999 < ratio < 1 else f"{ratio:.1%}"
    ax.set_title(f"{title}   ·   off-plane {text}", loc="left")


def draw(c, key, rows, path):
    from .plots import configure, plt, save

    z = c["results"]
    f = z.get("vector_field")
    p = z.get("trajectory_pca")
    r = z.get("fixed_points")
    full = (
        "cue_response" in z and "cue" in c["data"] and f is not None and p is not None
    )
    count = (
        6
        if full
        else (int(p is not None) + (len(f["flow"]) if f is not None else 0) or 1)
    )
    with plt.rc_context():
        configure()
        fig, axs = plt.subplots(
            2 if full else 1,
            3 if full else count,
            figsize=(15, 9) if full else (5 * count + 0.5, 4.9),
            squeeze=False,
        )
        fig.subplots_adjust(
            left=0.062 if full else 0.14 / count,
            right=0.97,
            top=0.85 if full else 0.80,
            bottom=0.14 if full else 0.22,
            wspace=0.39,
            hspace=0.54,
        )
        axes = iter(axs.ravel())
        title = "State geometry and dynamics"
        if count == 1:
            title = (
                "State geometry"
                if p is not None
                else ("Conditional field" if f is not None else "Analysis")
            )
        fig.suptitle(
            key + "    /    " + title,
            x=0.04,
            y=0.97,
            ha="left",
            fontsize=14 if count == 1 else 16,
            fontweight="bold",
        )
        if p is not None:
            a = next(axes)
            color_ids = c["data"].get("condition")
            for j, path2 in enumerate(p["scores"][:96]):
                col = (
                    PALETTE[int(color_ids[j, 0]) % 6]
                    if "factor_geometry" in z
                    else "#227a79"
                )
                a.plot(*path2.T, color=col, lw=1.35, alpha=0.75)
                a.scatter(*path2[0], color=col, s=12)
            if r is not None and "projected" in r:
                ix = (
                    np.unique(r["reached"])
                    if "reached" in r
                    else np.where(r["point_type"] == "fixed")[0]
                )
                a.scatter(
                    *r["projected"][ix].T,
                    edgecolors="#152e46",
                    facecolors="none",
                    s=52,
                    lw=1.3,
                    zorder=5,
                )
            a.set_aspect("equal", adjustable="datalim")
            a.set_title(
                "Wait trajectories" if full else "Shared trajectories", loc="left"
            )
            a.set(
                xlabel=f"PC 1   {p['explained'][0]:.1%}",
                ylabel=f"PC 2   {p['explained'][1]:.1%}",
            )
        if full:
            a = next(axes)
            a.plot(
                p["time"],
                np.maximum(p["separation"], 1e-15),
                "o-",
                color="#206c69",
                ms=4,
            )
            if p["separation"].min() > 0.01 * p["separation"].max():
                a.set_ylim(bottom=0)
            else:
                a.set_yscale("log")
            a.set(xlabel="Time after final input", ylabel="Minimum distance")
            a.set_title("Trial separation in full state space", loc="left")
            a.grid(axis="y", alpha=0.25)
            a = next(axes)
            g = z["cue_response"]
            for delay, path2, col, ls in zip(
                c["data"]["delays"], g["scores"][:, 0], PALETTE, ["-", "--", ":"]
            ):
                a.plot(*path2.T, color=col, ls=ls, label=str(delay), lw=2.2)
                a.scatter(
                    *path2[[0, 16]].T,
                    s=[38, 68],
                    marker="o",
                    facecolor="none",
                    edgecolor=col,
                )
            a.set_title("Cue response   ·   trial 1", loc="left")
            a.set(
                xlabel=f"Cue PC 1   {g['explained'][0]:.1%}",
                ylabel=f"Cue PC 2   {g['explained'][1]:.1%}",
            )
            a.legend(title="Delay", frameon=False)
        if f is not None:
            for i in range(len(f["inputs"])):
                section(next(axes), f, i)
        if f is None and p is None:
            ax = next(axes)
            if "connectivity" in z:
                y = z["connectivity"]["singular_values"].T
                ax.plot(np.arange(1, len(y) + 1), y, ".-")
                ax.set(xlabel="Index", ylabel="Singular value")
            elif r is not None and len(r["points"]):
                ax.scatter(np.arange(len(r["residual"])), r["residual"])
                ax.set(xlabel="Candidate", ylabel="Residual norm")
            else:
                ax.axis("off")
                ax.text(
                    0, 0.6, "No drawable measurement.\nSee audit.json.", fontsize=12
                )
        if full:
            fig.text(
                0.04,
                0.061,
                "Wait  ·  Colors group initial locations. Rings show reached equilibria. Distance floor 10⁻¹⁵.     Cue  ·  Delay 40 basis. Rings mark onset and offset.",
                fontsize=10,
            )
        if f is not None:
            fig.text(
                0.04,
                0.025 if full else 0.052,
                "Arrows show direction. Shading shows in-plane speed.   "
                + (
                    ""
                    if count == 1
                    else str(f["quantity"]).capitalize()
                    + ".   Conditional sections only."
                ),
                fontsize=10 if full else 8,
            )
        save(fig, path)


def render(study):
    directory = study.out / "figures"
    directory.mkdir()
    images = []
    for k, c in study.cases.items():
        draw(c, k, study.results[k], directory / k)
        images.append(k)
    return images


def group_records(study):
    groups = {}
    for name, case in study.cases.items():
        if "seed" not in case:
            continue
        ms = study.results[name]
        checks = {m: r["checks"] for m, r in ms.items() if "checks" in r}
        row = {"model": name, "group": case["group"], "seed": case["seed"]}
        if "trajectory_pca" in checks:
            row["pc12"] = checks["trajectory_pca"]["pc12"]
            pcs = case["results"]["trajectory_pca"]
            row.update(
                n90=int(pcs["n90"]),
                effective_dimension=float(pcs["effective_dimension"]),
            )
        if "vector_field" in checks:
            row.update(
                {
                    f"offplane_{j}": v
                    for j, v in enumerate(checks["vector_field"]["offplane"])
                }
            )
        if "fixed_points" in checks:
            row.update(checks["fixed_points"])
        if "perturbation" in checks:
            rec = checks["perturbation"]
            row["returned"] = rec["returns"]
            row["probes"] = rec["trials"]
        if "replay" in checks:
            row.update(
                {
                    f"delay_{t}": v
                    for t, v in zip(
                        case["data"]["delays"], checks["replay"]["successes"]
                    )
                }
            )
        groups.setdefault(case["group"], []).append(row)
    return groups


def publish(study):
    from shutil import copyfile

    out = study.out
    require(set(study.images) == set(study.cases), "model figure missing")
    for name in study.images:
        for suffix in (".png", ".pdf", ".svg"):
            path = out / "figures" / (name + suffix)
            require(path.stat().st_size > 500, "empty figure")
        with Image.open(out / "figures" / (name + ".png")) as im:
            lo, hi = im.convert("L").getextrema()
            require(hi - lo > 15, "blank figure")
    # Base API compatibility. Keep the individual NPZ files as the primary record.
    for ext in ("png", "pdf", "svg"):
        copyfile(out / "figures" / (study.images[0] + "." + ext), out / ("plot." + ext))
    arrays = {
        k + "_" + m + "_" + n: v
        for k, c in study.cases.items()
        for m, a in c["results"].items()
        for n, v in a.items()
        if n
        in (
            "flow",
            "grid",
            "scores",
            "explained",
            "singular_values",
            "points",
            "strict",
            "axes",
            "anchors",
            "inputs",
            "offplane",
            "basis",
            "center",
        )
    }
    np.savez_compressed(out / "arrays.npz", **arrays, models=np.array(study.images))
    groups = group_records(study)
    aggregate = {}
    if groups:
        allrows = [row for group in groups.values() for row in group]
        with (out / "models.csv").open("w", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(
                f, fieldnames=list(dict.fromkeys(k for row in allrows for k in row))
            )
            writer.writeheader()
            writer.writerows(allrows)
        for key, rows in groups.items():
            seeds = [r["seed"] for r in rows]
            require(len(seeds) == len(set(seeds)), "duplicate seed in group")
            stats = {}
            for col in rows[0]:
                if col in ("group", "model", "seed") or not all(col in r for r in rows):
                    continue
                v = [r[col] for r in rows]
                stats[col] = {
                    "mean": float(np.mean(v)),
                    "min": min(v),
                    "max": max(v),
                    "sd": float(np.std(v, ddof=1)) if len(v) > 1 else None,
                }
            aggregate[key] = {"seeds": seeds, "n": len(seeds), "metrics": stats}
        write(out / "groups.json", aggregate)
    completed = {
        k: sum(ms[k]["status"] == "completed" for ms in study.results.values())
        for k in study.plan["decisions"]
    }
    summary = {
        "models": len(study.cases),
        "verified": study.audit_doc["verified"],
        "completed": completed,
        "missing": study.audit_doc["missing"],
        "plan_sha256": study.lock,
    }
    build_report(study, groups, summary)
    return summary


def build_report(study, groups, summary):
    out = study.out
    html = [
        """<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Neurotools · 动力学复核</title>
<style>body{margin:auto;max-width:1120px;padding:4%;font:17px/1.65 system-ui,sans-serif;color:#162d42}a{color:#006c70}
h1,h2{line-height:1.35}h2{border-top:2px solid #c8dad9;padding-top:22px}img{width:100%;height:auto}table{border-collapse:collapse;width:100%}td,th{padding:7px;text-align:left;border-bottom:1px solid #dbe3e7}th{background:#edf6f4}div{overflow:auto}details{padding:10px 0}summary{cursor:pointer}section{break-inside:avoid}</style>"""
    ]
    html.append(
        f"<h1>{escape(study.question)}</h1><p>状态 <b>{study.status}</b>　模型 {len(study.cases)}　通过复核的分析 {summary['verified']} 项</p>"
    )
    html.append(
        '<p><a href="plan.json">运行前计划</a>　<a href="audit.json">逐项审查</a>　<a href="report.json">校验清单</a></p>'
    )
    if groups:
        html.append(
            '<p><a href="models.csv">逐模型数据</a>　<a href="groups.json">按种子汇总</a></p>'
        )
    if groups and all("delay_40" in r for rows in groups.values() for r in rows):
        html.append("<h2>等待期状态与复述</h2>")
        for key, rows in groups.items():
            n = len(rows)
            good = sum(r["delay_1000"] for r in rows)
            reached = sorted({r["reached"] for r in rows if "reached" in r})
            sites = sorted(
                {r["projected_sites"] for r in rows if "projected_sites" in r}
            )
            line = f"{key} 组（{n} 个种子）在延迟 1000 时正确复述 {good}/{24 * n} 条。"
            if len(reached) == 1:
                line += f"每个模型分别到达 {reached[0]} 个稳定点。"
            if len(sites) == 1 and sites != reached:
                line += f"这些稳态在前两个主成分上只显示为 {sites[0]} 处。"
            html.append("<p>" + line + "</p>")
        html.append(
            "<p>每行一个独立模型。每个延迟均回放相同的 24 条已见序列。正确要求等待期静默，提示后 120 时间单位内依次产生四个正确事件。未测试未见组合。每个模型单独拟合等待期主成分，时间点与条件等权。二维重叠不能判定稳态相同。</p>"
        )
        html.append(
            "<div><table><tr><th>模型</th><th>等待期前两维</th><th>抵达稳态</th><th>投影位置</th><th>延迟 40</th><th>延迟 80</th><th>延迟 1000</th></tr>"
        )
        for rows in groups.values():
            for r in rows:
                k = r["model"]
                val = f"{r['pc12']:.1%}" if "pc12" in r else "—"
                html.append(
                    f'<tr><td><a href="#{k}">{k}</a></td><td>{val}</td><td>{r.get("reached", "—")}</td><td>{r.get("projected_sites", "—")}</td>'
                    + "".join(
                        f"<td>{r['delay_' + str(i)]}/24</td>" for i in [40, 80, 1000]
                    )
                    + "</tr>"
                )
        html.append("</table></div>")
    if summary["completed"]["connectivity"] and groups:
        html.append(
            "<p>连接谱使用延迟 40 结束时的突触电流对状态的导数。加性网络中它是恒定矩阵，含乘性路由的网络中它依赖于当时的状态。数值分组与跨种子变异请查看汇总表。</p>"
        )
    if summary["completed"]["vector_field"]:
        html.append(
            "<p>箭头仅表示截面内方向，底色表示截面内速度。面外比例是未显示方向与完整变化量的范数之比。比例接近 100% 时，二维箭头只呈现很小一部分变化，不能据此判断吸引域。不同截面分别标定色阶。</p>"
        )
    for k, c in study.cases.items():
        rows = study.results[k]
        html.append(f'<section id="{k}"><h2>{k}</h2>')
        if "vector_field" in c["results"]:
            f = c["results"]["vector_field"]
            if f["offplane"][0] > 0.95:
                html.append(
                    f"<p><strong>截面限制</strong>　首个截面的面外范数占比为 {f['offplane'][0]:.3%}。请结合全维轨迹和扰动回归解释。</p>"
                )
        if "factor_geometry" in c["results"]:
            dims = rows["factor_geometry"]["checks"]
            absent = [f for f in "LDS" if dims[f + "_rank"] == 0]
            if absent:
                html.append(
                    "<p>"
                    + ", ".join(absent)
                    + " 的边缘均值差异低于分辨阈值，相关子空间夹角和跨因素投影比例未定义。</p>"
                )
        html.append(
            f'<a href="figures/{k}.pdf"><img loading="lazy" src="figures/{k}.png" alt="{k}"></a></section>'
        )
        html.append("<details><summary>查看判定、限制和数值证据</summary><div><table>")
        for m, r in rows.items():
            link = f'<a href="{k}/{m}.npz">{m}</a>' if r["status"] == "completed" else m
            html.append(
                f"<tr><td>{link}</td><td>{r['status']}</td><td>{escape(r['reason'])}</td></tr>"
            )
        html.append("</table></div></details>")
    html.append("</html>")
    (out / "report.html").write_text("\n".join(html), encoding="utf8")
