"""Charts for the thesis from the saved results: `make bench-plots`.

Reads docs/measurements/*.csv and *.json, writes a PNG per experiment next to them and prints
the tables used in docs/measurements.md.
"""

import csv
import json
import re
from collections import defaultdict
from typing import Any

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from bench.sql import OUT_DIR

# A colour-blind-safe order; the first three also stay distinct from each other in print.
SERIES = ["#257de0", "#f47230", "#00b894"]
TEXT, MUTED, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update(
    {
        "figure.dpi": 150,
        "font.size": 9,
        "axes.edgecolor": MUTED,
        "axes.labelcolor": TEXT,
        "axes.titlesize": 10,
        "axes.titleweight": "bold",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "legend.frameon": False,
        "lines.linewidth": 2,
        "lines.markersize": 5,
    }
)

Rows = list[dict[str, str]]


def _ms(value: float, _: object = None) -> str:
    return f"{value:g} ms"


def _value(ms: float) -> str:
    """Bar labels: two significant digits are as precise as these measurements are."""
    if ms >= 10:
        return f"{ms:.0f} ms"
    return f"{ms:.1f} ms" if ms >= 1 else f"{ms:.2f} ms"


def _sql() -> dict[int, Rows]:
    by_size: dict[int, Rows] = {}
    for path in sorted(OUT_DIR.glob("sql-*.csv")):
        with path.open() as file:
            rows = list(csv.DictReader(file))
        by_size[int(rows[0]["rows"])] = rows
    return by_size


def _label(rows: int) -> str:
    return f"{rows // 1_000_000}M" if rows >= 1_000_000 else f"{rows // 1000}k"


def pagination(by_size: dict[int, Rows]) -> None:
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    lines: list[tuple[str, list[int], list[float]]] = []
    for rows, results in by_size.items():
        for variant in ("offset", "keyset, index on created_at"):
            points = [
                r for r in results if r["experiment"] == "pagination" and r["variant"] == variant
            ]
            name = "OFFSET" if variant == "offset" else "keyset"
            lines.append(
                (f"{name}, {_label(rows)} mentors", [int(float(p["x"])) for p in points],
                 [float(p["median_ms"]) for p in points])
            )  # fmt: skip
    lines.sort(key=lambda line: (not line[0].startswith("OFFSET"), line[0]))
    styles = [("-", SERIES[1]), ("--", SERIES[1]), ("-", SERIES[0]), ("--", SERIES[0])]
    for (name, xs, ys), (style, colour) in zip(lines, styles, strict=False):
        ax.plot(xs, ys, style, color=colour, marker="o", label=name)
    ax.set(xscale="log", yscale="log", xlabel="Page number (20 per page)", ylabel="Query time")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:,.0f}"))
    ax.yaxis.set_major_formatter(FuncFormatter(_ms))
    ax.set_title("Catalog page: OFFSET slows down with depth, keyset does not", loc="left")
    ax.legend(loc="upper left")
    _save(fig, "pagination.png")


def geo(by_size: dict[int, Rows]) -> None:
    rows = max(by_size)
    results = [r for r in by_size[rows] if r["experiment"] in {"geo radius", "geo nearest 20"}]
    groups = ["10 km", "50 km", "200 km", "nearest 20"]

    def key(r: dict[str, str]) -> str:
        return "nearest 20" if r["experiment"] == "geo nearest 20" else f"{r['x']} km"

    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    width = 0.38
    for i, variant in enumerate(("GiST index", "no index")):
        values = {key(r): float(r["median_ms"]) for r in results if r["variant"] == variant}
        xs = [g + (i - 0.5) * width for g in range(len(groups))]
        bars = ax.bar(xs, [values[g] for g in groups], width * 0.94, color=SERIES[i], label=variant)
        ax.bar_label(
            bars, labels=[_value(values[g]) for g in groups], fontsize=7, color=TEXT, padding=2
        )
    ax.set_xticks(range(len(groups)), [f"radius {g}" if "km" in g else g for g in groups])
    ax.set(yscale="log", ylabel="Query time")
    ax.set_ylim(top=ax.get_ylim()[1] * 20)
    ax.yaxis.set_major_formatter(FuncFormatter(_ms))
    ax.grid(axis="x", visible=False)
    ax.set_title(f"Mentors near Kyiv, {_label(rows)} profiles: GiST index vs none", loc="left")
    ax.legend(loc="upper left", ncols=2)
    _save(fig, "geo.png")


def _load(name: str) -> dict[str, Any] | None:
    path = OUT_DIR / f"{name}.json"
    if not path.exists():
        return None
    data: dict[str, Any] = json.loads(path.read_text())
    return data


def capacity() -> list[tuple[int, int, float, float, float, float]]:
    runs: dict[int, list[tuple[int, float, float, float, float]]] = defaultdict(list)
    for path in OUT_DIR.glob("capacity-*.json"):
        match = re.fullmatch(r"capacity-(\d+)x-(\d+)", path.stem)
        data = _load(path.stem)
        if match is None or data is None:
            continue
        m = data["metrics"]
        duration = m["http_req_duration{scenario:visits}"]["values"]
        visits = m["iterations"]["values"]["count"]
        dropped = m.get("dropped_iterations", {}).get("values", {}).get("count", 0)
        failed = m["http_req_failed{scenario:visits}"]["values"]["rate"]
        runs[int(match[1])].append(
            (int(match[2]), duration["p(50)"], duration["p(95)"],
             100 * failed, 100 * dropped / max(visits + dropped, 1))
        )  # fmt: skip
    if not runs:
        return []

    fig, (top, bottom) = plt.subplots(2, 1, figsize=(6.4, 5), sharex=True, height_ratios=[2, 1])
    table = []
    for i, (replicas, points) in enumerate(sorted(runs.items())):
        points.sort()
        rates = [p[0] for p in points]
        label = f"{replicas} API container" + ("s" if replicas > 1 else "")
        top.plot(rates, [p[2] for p in points], color=SERIES[i], marker="o", label=label)
        bottom.plot(rates, [p[3] + p[4] for p in points], color=SERIES[i], marker="o", label=label)
        table += [(replicas, *p) for p in points]
    top.axhline(500, color=MUTED, linewidth=1, linestyle=":")
    top.annotate("goal: p95 < 500 ms", (top.get_xlim()[0], 500), xytext=(4, 4),
                 textcoords="offset points", color=MUTED, fontsize=7)  # fmt: skip
    top.set(yscale="log", ylabel="p95 response time")
    top.yaxis.set_major_formatter(FuncFormatter(_ms))
    top.set_title("Mixed catalog traffic: p95 against the arrival rate", loc="left")
    top.legend(loc="upper left")
    bottom.set(xlabel="Visits arriving per second", ylabel="Failed or dropped, %")
    _save(fig, "capacity.png")
    return table


def cache() -> dict[str, dict[str, float]]:
    data = _load("cache")
    if data is None:
        return {}
    stats = ("p(50)", "p(95)", "p(99)")
    values = {
        s: {k: data["metrics"][f"http_req_duration{{scenario:{s}}}"]["values"][k] for k in stats}
        for s in ("hit", "miss")
    }
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    width = 0.38
    for i, (scenario, label) in enumerate(
        (("hit", "Redis cache hit"), ("miss", "cache miss: Postgres"))
    ):
        xs = [g + (i - 0.5) * width for g in range(len(stats))]
        ys = [values[scenario][k] for k in stats]
        bars = ax.bar(xs, ys, width * 0.94, color=SERIES[i], label=label)
        ax.bar_label(bars, labels=[_value(y) for y in ys], fontsize=7, color=TEXT, padding=2)
    ax.set_xticks(range(len(stats)), ["p50", "p95", "p99"])
    ax.set(yscale="log", ylabel="Response time")
    ax.set_ylim(top=ax.get_ylim()[1] * 20)
    ax.yaxis.set_major_formatter(FuncFormatter(_ms))
    ax.grid(axis="x", visible=False)
    ax.set_title("Catalog page over HTTP, 1M mentors: with and without the cache", loc="left")
    ax.legend(loc="upper left", ncols=2)
    _save(fig, "cache.png")
    return values


def _save(fig: Figure, name: str) -> None:
    fig.tight_layout()
    fig.savefig(OUT_DIR / name)
    plt.close(fig)
    print(f"→ {OUT_DIR / name}")


def _tables(by_size: dict[int, Rows]) -> None:
    for rows, results in by_size.items():
        print(f"\n### {_label(rows)} mentors\n\n| Experiment | Variant | x | Median | Plan |")
        print("|---|---|---:|---:|---|")
        for r in results:
            cells = [r["experiment"], r["variant"], r["x"], f"{r['median_ms']} ms", r["plan"]]
            print("| " + " | ".join(cells) + " |")


def main() -> None:
    by_size = _sql()
    if by_size:
        pagination(by_size)
        geo(by_size)
        _tables(by_size)
    if table := capacity():
        print("\n| Containers | Rate/s | p50 | p95 | Failed % | Dropped % |")
        print("|---:|---:|---:|---:|---:|---:|")
        for replicas, rate, p50, p95, failed, dropped in sorted(table):
            print(f"| {replicas} | {rate} | {p50:.1f} | {p95:.1f} | {failed:.2f} | {dropped:.2f} |")
    if values := cache():
        print("\n| | p50 | p95 | p99 |\n|---|---:|---:|---:|")
        for scenario, stats in values.items():
            print(f"| {scenario} | " + " | ".join(f"{v:.1f} ms" for v in stats.values()) + " |")


if __name__ == "__main__":
    main()
