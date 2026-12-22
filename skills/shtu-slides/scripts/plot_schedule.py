"""Rebuild the example figures using Matplotlib 3.10. One trace symbol is 1 ms."""

import json
from collections import deque
from itertools import groupby
from pathlib import Path

import matplotlib as mpl
from matplotlib import font_manager
from matplotlib.figure import Figure
from matplotlib.patches import Polygon, Rectangle

OUT = Path(__file__).resolve().parents[1] / "assets" / "figures"
INK, GRAY, GRID = "#1E293B", "#52647B", "#D6DFE7"
TEAL, RUST, BLUE = "#08766D", "#B44B1A", "#365B99"
COLORS = {"A": BLUE, "B": TEAL, "C": RUST}
POLICIES = {"FIFO": ("o", INK), "SJF": ("s", TEAL), "RR": ("^", RUST)}


def save(fig, stem, data):
    meta = {"Date": None, "Description": json.dumps(data)}
    for ext in ("svg", "png"):
        fig.savefig(OUT / f"{stem}.{ext}", dpi=540, metadata=meta)


def round_robin(traces, quantum):
    queue = deque((job, traces["FIFO"].count(job)) for job in COLORS)
    order = ""
    while queue:
        job, left = queue.popleft()
        run = min(quantum, left)
        order += job * run
        if left > run:
            queue.append((job, left - run))
    return order


def metrics(trace):
    return {job: [trace.index(job), trace.rindex(job) + 1] for job in COLORS}


def means(trace):
    return [sum(xs) / len(xs) for xs in zip(*metrics(trace).values())]


def panel(width, height, xmax, ymax):
    fig = Figure(figsize=(width, height))
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, xmax), ylim=(0, ymax))
    ax.set_axis_off()
    return fig, ax


def segment(ax, x, y, w, h, color, edge="none"):
    ax.add_patch(Rectangle((x, y), w, h, fc=color, ec=edge, lw=0.8))


def label(ax, x, y, text, color=INK, size=9, weight="normal", align="center"):
    ax.text(
        x, y, text, ha=align, va="center", fontsize=size, color=color, weight=weight
    )


def arrow(ax, start, end, color=GRAY, style="-|>"):
    ax.annotate(
        "",
        xy=end,
        xytext=start,
        arrowprops={
            "arrowstyle": style,
            "lw": 0.92,
            "color": color,
            "shrinkA": 0,
            "shrinkB": 0,
        },
    )


def processor(ax, x, y):
    """Axonometric package for the qualitative dispatch diagram only."""

    def point(u, v, z):
        return x + 0.84 * (u - v), y + 0.405 * (u + v) + z

    def face(corners, fill, edge=INK, width=0.45):
        ax.add_patch(Polygon([point(*p) for p in corners], fc=fill, ec=edge, lw=width))

    def layer(r, z, h, surface, side, front):
        face([(-r, -r, z), (r, -r, z), (r, -r, z + h), (-r, -r, z + h)], side)
        face([(-r, -r, z), (-r, r, z), (-r, r, z + h), (-r, -r, z + h)], front)
        face([(-r, -r, z + h), (r, -r, z + h), (r, r, z + h), (-r, r, z + h)], surface)

    for u in range(-24, 25, 5):
        for v in range(-24, 25, 5):
            px, py = point(u, v, -6)
            ax.add_patch(
                Rectangle((px - 1, py), 2, 6, fc="#D39A43", ec="#926C34", lw=0.24)
            )
    layer(30, 0, 4, "#C0DED5", "#528C81", "#87B3A4")
    for sign in (-1, 1):
        for i in range(-16, 17, 4):
            for rotate in (False, True):
                path = [
                    (i, sign * 16),
                    (i, sign * 21),
                    (i * 1.35, sign * 25),
                    (i * 1.35, sign * 28),
                ]
                xy = [point(v, u, 4) if rotate else point(u, v, 4) for u, v in path]
                ax.add_patch(
                    Polygon(xy, closed=False, fill=False, ec="#508C80", lw=0.36)
                )
    layer(18, 4, 6, "#274867", "#172D45", "#375B79")
    for u, v, w, h, col in [
        (-16, -16, 19, 19, "#9CBEDD"),
        (5, -16, 11, 19, "#79B2AF"),
        (-16, 5, 12, 11, "#6093BD"),
        (-2, 5, 18, 11, "#A7C6DB"),
    ]:
        face(
            [(u, v, 10), (u + w, v, 10), (u + w, v + h, 10), (u, v + h, 10)],
            col,
            "#DBF2FF",
            0.36,
        )


def model(traces):
    """Show demand on its own scale, separate from the schematic queue."""
    fig, ax = panel(4.5, 2.97, 450, 297)
    label(
        ax, 10, 272, "(a)   作业所需的 CPU 时间", size=10, weight="bold", align="left"
    )
    for job, y in zip(COLORS, [236, 207, 178]):
        value = traces["FIFO"].count(job)
        label(ax, 25, y, job, COLORS[job], 10, "bold")
        segment(ax, 50, y - 6, 52 * value, 12, COLORS[job])
        label(ax, 62 + 52 * value, y, f"{value} ms", COLORS[job], align="left")
    ax.plot([50, 50], [166, 248], lw=0.8, c=GRAY)
    ax.plot([10, 440], [149, 149], lw=0.6, c=GRID)
    label(
        ax,
        10,
        127,
        "(b)   初始就绪队列与调度路径",
        size=10,
        weight="bold",
        align="left",
    )
    for y in (59, 93):
        ax.plot([31, 168], [y, y], lw=0.9, color=GRAY)
    for x, job in zip((56, 100, 144), "CBA"):
        label(ax, x, 76, job, COLORS[job], 11, "bold")
    for x in (78, 122):
        ax.plot([x, x], [59, 93], color=GRID, lw=0.7)
    label(ax, 54, 45, "队尾", GRAY, 8)
    label(ax, 146, 45, "队首", GRAY, 8)
    arrow(ax, (172, 76), (238, 76), INK)
    label(ax, 205, 91, "调度")
    processor(ax, 295, 74)
    label(ax, 295, 117, "CPU", INK, 9, "bold")
    arrow(ax, (353, 76), (392, 76), INK)
    label(ax, 416, 76, "完成")
    ax.plot([295, 295, 15, 15], [46, 11, 11, 76], lw=1, ls=(0, (4, 2)), color=TEAL)
    arrow(ax, (15, 76), (29, 76), TEAL)
    label(ax, 185, 24, "时间片耗尽且作业未完成", TEAL, 8)
    save(fig, "model", traces)


def definition(traces):
    fig, ax = panel(7.2, 1.63, 10.6, 2.4)
    start, finish = metrics(traces["FIFO"])["B"]
    x0 = 1.28
    x1, x2 = x0 + start, x0 + finish
    segment(ax, x0, 1.04, start, 0.24, "#E4EBF4")
    segment(ax, x1, 1.04, finish - start, 0.24, TEAL)
    label(ax, (x0 + x1) / 2, 1.16, "就绪队列中等待", GRAY, 8.5)
    label(ax, (x1 + x2) / 2, 1.16, "运行", "white", 8.5, "bold")
    for x, name, var, t in [
        (x0, "到达", "A", 0),
        (x1, "首次运行", "S", start),
        (x2, "完成", "F", finish),
    ]:
        ax.plot([x, x], [0.26 if x != x1 else 0.75, 1.54], color=GRAY, lw=0.72, ls=":")
        ax.plot(x, 1.29, "o", ms=4.8, mfc=INK, mec="white", mew=0.6)
        label(ax, x, 2.10, name, INK, 9.5, "bold")
        label(ax, x, 1.74, "$" + rf"{var}_B={t}\ \mathrm{{ms}}$", GRAY)
    for x, y, var, c in [(x1, 0.75, "R", BLUE), (x2, 0.24, "T", TEAL)]:
        arrow(ax, (x0, y), (x, y), c, "<->")
        ax.text(
            (x + x0) / 2,
            y,
            "$" + rf"{var}_B={x - x0:.0f}\ \mathrm{{ms}}$",
            color=c,
            ha="center",
            va="center",
            fontsize=9.5,
            bbox={"facecolor": "white", "edgecolor": "none", "pad": 2},
        )
    save(fig, "events", traces)


def timeline(traces):
    """Intervals and event markers on identical axes for all policies."""
    fig = Figure(figsize=(7.35, 2.75))
    ax = fig.add_axes([0.10, 0.20, 0.855, 0.70], xlim=(0, 9), ylim=(-0.5, 2.6))
    ax.set_xticks(range(10))
    ax.set_xlabel("时间  (ms)", labelpad=4)
    ax.set_yticks([2, 1, 0], list(traces), fontweight="bold")
    ax.grid(axis="x", lw=0.65, color=GRID, ls=(0, (2, 2)))
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0, pad=8)
    ax.spines[["top", "right", "left"]].set_visible(False)
    for y, (policy, trace) in zip((2, 1, 0), traces.items()):
        x = 0
        for job, group in groupby(trace):
            end = x + len(list(group))
            c = COLORS[job]
            segment(ax, x, y - 0.16, end - x, 0.32, c + "18", c)
            label(ax, (x + end) / 2, y, job, c, 9, "bold")
            if policy == "RR":
                for t in range(x + 1, end):
                    ax.plot([t, t], [y - 0.16, y + 0.16], lw=0.7, ls=":", color=c)
            x = end
        start, finish = metrics(trace)["B"]
        for t, symbol, dx in [(start, "S", -0.10), (finish, "F", 0.10)]:
            ax.plot(
                t,
                y + 0.16,
                "o" if symbol == "S" else "D",
                ms=4.8,
                color=TEAL,
                mec="white",
                mew=0.6,
                clip_on=False,
            )
            label(ax, t + dx, y + 0.39, "$" + rf"{symbol}_B={t}$", TEAL, 8.5)
    save(fig, "timeline", traces)


def sweep(traces):
    points = {q: means(round_robin(traces, q)) for q in range(1, 7)}
    fig = Figure(figsize=(4.5, 3.05))
    ax = fig.add_axes([0.135, 0.18, 0.81, 0.76], xlim=(0.72, 6.3), ylim=(0, 9))
    ax.set_xticks(list(points))
    ax.set_yticks([0, 2, 4, 6, 8])
    ax.set_xlabel("时间片长度  (ms)")
    ax.set_ylabel("平均时间  (ms)")
    ax.grid(axis="y", lw=0.6, color=GRID)
    ax.spines[["top", "right"]].set_visible(False)
    for i, (name, c, marker, ls) in enumerate(
        [("响应时间", TEAL, "o", "-"), ("周转时间", RUST, "s", "--")]
    ):
        ys = [pair[i] for pair in points.values()]
        ax.plot(
            list(points),
            ys,
            color=c,
            marker=marker,
            lw=1.3,
            ls=ls,
            ms=5,
            mec="white",
            mew=0.55,
        )
        label(ax, 2, ys[1] + 0.79, name, c, 9, "bold")
        for q in (1, 6) if i == 0 else (1, 5, 6):
            label(
                ax,
                q + 0.02,
                ys[q - 1] + (-0.55 if i == 0 else 0.62),
                f"{ys[q - 1]:.2f}",
                c,
                8,
            )
    save(fig, "quantum", {"traces": traces, "means": points})


def outcomes(traces):
    """Vertical offsets separate identical observations within each job."""
    fig = Figure(figsize=(7.35, 3.16))
    data = {policy: metrics(seq) for policy, seq in traces.items()}
    for j, title in enumerate(["(a)   响应时间", "(b)   周转时间"]):
        ax = fig.add_axes(
            [0.09 + 0.483 * j, 0.245, 0.395, 0.61],
            xlim=(-0.31, 9.38),
            ylim=(-0.63, 3.56),
        )
        ax.set_xticks(range(10))
        for row in (1, 3):
            ax.axhspan(row - 0.48, row + 0.48, facecolor="#F3F6F9", zorder=-2)
        ax.set_yticks([3, 2, 1, 0], ["A", "B", "C", "均值"])
        ax.set_title(title, loc="left", fontsize=10, fontweight="bold", pad=9)
        ax.set_xlabel("时间  (ms)", labelpad=2)
        ax.grid(axis="x", color=GRID, lw=0.6, ls=(0, (2, 2)))
        ax.axhline(0.54, color=GRID, lw=0.85)
        ax.tick_params(axis="y", length=0, pad=5)
        ax.spines[["top", "left", "right"]].set_visible(False)
        for k, (policy, (marker, c)) in enumerate(POLICIES.items()):
            xs = [times[j] for times in data[policy].values()]
            mean = sum(xs) / len(xs)
            ys = [y + (1 - k) * 0.23 for y in (3, 2, 1)] + [(1 - k) * 0.30]
            ax.text(
                mean + 0.23, ys[-1], f"{mean:.2f}", va="center", fontsize=8, color=c
            )
            ax.plot(
                xs + [mean],
                ys,
                marker=marker,
                ls="none",
                ms=6.2,
                mec="white",
                mew=0.55,
                color=c,
                label=policy if j == 0 else "_nolegend_",
            )
    fig.legend(
        loc="lower center",
        ncol=3,
        frameon=False,
        fontsize=9,
        columnspacing=2.4,
        handlelength=1,
        handletextpad=0.35,
        borderaxespad=0,
    )
    save(
        fig,
        "outcomes",
        {"traces": traces, "means": {k: means(s) for k, s in traces.items()}},
    )


if __name__ == "__main__":
    data = json.loads((OUT / "schedules.json").read_text(encoding="utf-8"))
    assert data["RR"] == round_robin(data, 1)
    assert all(sorted(s) == sorted(data["FIFO"]) for s in data.values())
    fonts = {f.name for f in font_manager.fontManager.ttflist}
    cjk = next(
        (
            f
            for f in [
                "Source Han Sans CN",
                "Noto Sans CJK SC",
                "Microsoft YaHei",
                "PingFang SC",
            ]
            if f in fonts
        ),
        None,
    )
    if not cjk:
        raise SystemExit(
            "Install Source Han Sans CN or Noto Sans CJK SC to regenerate the figures."
        )
    with mpl.rc_context(
        {
            "font.family": ["DejaVu Sans", cjk],
            "font.size": 9,
            "axes.labelcolor": INK,
            "axes.titlecolor": INK,
            "axes.edgecolor": GRAY,
            "axes.linewidth": 0.7,
            "xtick.color": GRAY,
            "ytick.color": INK,
            "xtick.major.size": 3,
            "svg.fonttype": "path",
            "svg.hashsalt": "shtu-schedule",
            "mathtext.fontset": "stix",
        }
    ):
        for draw in (model, definition, timeline, sweep, outcomes):
            draw(data)
