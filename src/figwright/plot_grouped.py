"""Grouped statistical comparisons, within-cluster brackets, and per-group scatter regressions."""

from __future__ import annotations

import math
from typing import Any


def grouped_bar_stats(
    df,
    x: str,
    series: list[tuple[str, str, str | None]],
    cats: list[str],
    group_col: str | None,
    test: str,
    *,
    group_values_fn,
    compare_groups_fn,
    holm_fn,
    stars_fn,
) -> dict[str, Any]:
    """Compute per-(x, series) summaries and Holm-adjusted within-category comparisons."""
    import numpy as np

    cell_values: dict[tuple[str, str], Any] = {}
    for lab, ycol, gval in series:
        sub = df if gval is None else df[df[group_col].astype(str) == gval]
        names, values = group_values_fn(sub, x, ycol)
        lookup = dict(zip(names, values, strict=False))
        for cat in cats:
            cell_values[(cat, lab)] = lookup.get(cat, np.asarray([], dtype=float))

    groups_out: list[dict[str, Any]] = []
    comparisons: list[dict[str, Any]] = []
    notes: list[str] = []
    base_test = ""

    for cat in cats:
        cat_names: list[str] = []
        cat_vals: list[Any] = []
        for lab, _ycol, _gval in series:
            v = cell_values[(cat, lab)]
            groups_out.append({
                "name": f"{cat} · {lab}" if x else lab,
                "category": cat,
                "group": lab,
                "n": int(v.size),
                "mean": float(np.mean(v)) if v.size else float("nan"),
                "sd": float(np.std(v, ddof=1)) if v.size > 1 else float("nan"),
                "median": float(np.median(v)) if v.size else float("nan"),
            })
            if v.size:
                cat_names.append(lab)
                cat_vals.append(v)

        res = compare_groups_fn(cat_names, cat_vals, test)
        if res.get("test") and not base_test:
            base_test = res["test"]
        for note in res.get("notes") or []:
            if note not in notes:
                notes.append(note)
        for comp in res.get("comparisons") or []:
            entry = dict(comp)
            entry["category"] = cat
            comparisons.append(entry)

    if comparisons:
        raw_p = [1.0 if math.isnan(c["p"]) else c["p"] for c in comparisons]
        adj_p = holm_fn(raw_p)
        for comp, pa in zip(comparisons, adj_p, strict=False):
            if math.isnan(comp["p"]):
                comp["p_adj"] = float("nan")
                comp["stars"] = stars_fn(float("nan"))
            else:
                comp["p_adj"] = pa
                comp["stars"] = stars_fn(pa)

    test_label = base_test
    if base_test and len(comparisons) > 1 and "Holm" not in base_test:
        test_label = f"{base_test} (Holm-adjusted)"

    return {
        "groups": groups_out,
        "comparisons": comparisons,
        "omnibus": None,
        "notes": notes,
        "test": test_label,
        "grouped": True,
    }


def draw_grouped_brackets(
    ax,
    positions: dict[tuple[str, str], float],
    tops: dict[tuple[str, str], float],
    comparisons: list[dict[str, Any]],
    cats: list[str],
    ink: str,
    fs: float,
    limit_per_cat: int = 3,
) -> None:
    """Draw non-overlapping significance brackets above each category cluster."""
    if not comparisons:
        return
    y0, y1 = ax.get_ylim()
    span = y1 - y0
    if span <= 0:
        span = 1.0
    step = span * 0.085
    max_top = y1

    for cat in cats:
        cat_comps = [c for c in comparisons if c.get("category") == cat]
        if not cat_comps:
            continue
        shown = [c for c in cat_comps if c["stars"] not in ("ns", "n/a")] if len(cat_comps) > 1 else list(cat_comps)
        cat_pos = {lab: pos for (c, lab), pos in positions.items() if c == cat}
        cat_tops = {lab: top for (c, lab), top in tops.items() if c == cat}
        shown = [c for c in shown if c["a"] in cat_pos and c["b"] in cat_pos]
        shown.sort(key=lambda c: (abs(cat_pos[c["a"]] - cat_pos[c["b"]]), 1.0 if math.isnan(c["p_adj"]) else c["p_adj"]))
        shown = shown[:limit_per_cat]
        if not shown:
            continue
        levels: list[tuple[float, float, float]] = []
        for c in shown:
            a, b = sorted((cat_pos[c["a"]], cat_pos[c["b"]]))
            in_span = [cat_tops[n] for n, p in cat_pos.items() if a - 1e-9 <= p <= b + 1e-9]
            if not in_span:
                continue
            base = max(in_span) + step * 0.45
            for la, lb, ly in levels:
                if not (b < la or a > lb) and base < ly + step:
                    base = ly + step
            levels.append((a, b, base))
            ax.plot([a, a, b, b], [base, base + step * 0.25, base + step * 0.25, base], color=ink, linewidth=0.95, clip_on=False)
            ax.text(
                (a + b) / 2,
                base + step * 0.28,
                c["stars"],
                ha="center",
                va="bottom",
                fontsize=fs if c["stars"] != "ns" else max(6, fs - 1),
                color=ink,
            )
            max_top = max(max_top, base + step * 0.95)
    if max_top > y1:
        ax.set_ylim(y0, max_top)


def draw_scatter_fits(
    ax,
    sub,
    x: str,
    ycol: str,
    groups: list[str | None],
    group_col: str | None,
    colors: list[str],
    spec: dict[str, Any],
    ink: str,
    fs: float,
    lw: float | None,
    info: dict[str, Any],
) -> None:
    """Fit and draw linear regression(s) on a scatter axes, ungrouped or per-group."""
    import numpy as np
    from scipy import stats as st

    if not spec.get("fit"):
        return

    if not group_col:
        visible = sub[sub[x] > 0] if spec["logx"] else sub
        visible = visible[visible[ycol] > 0] if spec["logy"] else visible
        if len(visible) >= 3 and visible[x].nunique() > 1:
            fit_x = np.log10(visible[x]) if spec["logx"] else visible[x]
            fit_y = np.log10(visible[ycol]) if spec["logy"] else visible[ycol]
            lr = st.linregress(fit_x.astype(float), fit_y.astype(float))
            xs = np.linspace(float(fit_x.min()), float(fit_x.max()), 60)
            line = lr.intercept + lr.slope * xs
            ax.plot(
                10**xs if spec["logx"] else xs,
                10**line if spec["logy"] else line,
                color=ink,
                linewidth=lw or 1.4,
                linestyle="--",
                zorder=4,
            )
            ptxt = "p < 0.0001" if lr.pvalue < 1e-4 else f"p = {lr.pvalue:.3g}"
            ax.text(
                0.03,
                0.97,
                f"r = {lr.rvalue:.3f}, R² = {lr.rvalue**2:.3f}\n{ptxt}, n = {len(visible)}",
                transform=ax.transAxes,
                ha="left",
                va="top",
                fontsize=fs - 1,
                color=ink,
            )
            info["fit"] = {
                "slope": float(lr.slope),
                "intercept": float(lr.intercept),
                "r": float(lr.rvalue),
                "r2": float(lr.rvalue**2),
                "p": float(lr.pvalue),
                "n": len(visible),
            }
        else:
            info.setdefault("notes", []).append("The fit needs at least three visible points and two distinct X values.")
        return

    fits: list[dict[str, Any]] = []
    for i, g in enumerate(groups):
        part = sub[sub[group_col].astype(str) == g]
        visible = part[part[x] > 0] if spec["logx"] else part
        visible = visible[visible[ycol] > 0] if spec["logy"] else visible
        if len(visible) < 3 or visible[x].nunique() <= 1:
            continue
        fit_x = np.log10(visible[x]) if spec["logx"] else visible[x]
        fit_y = np.log10(visible[ycol]) if spec["logy"] else visible[ycol]
        lr = st.linregress(fit_x.astype(float), fit_y.astype(float))
        xs = np.linspace(float(fit_x.min()), float(fit_x.max()), 60)
        line = lr.intercept + lr.slope * xs
        ax.plot(
            10**xs if spec["logx"] else xs,
            10**line if spec["logy"] else line,
            color=colors[i],
            linewidth=lw or 1.4,
            linestyle="--",
            zorder=4,
        )
        fits.append({
            "group": str(g),
            "color": colors[i],
            "slope": float(lr.slope),
            "intercept": float(lr.intercept),
            "r": float(lr.rvalue),
            "r2": float(lr.rvalue**2),
            "p": float(lr.pvalue),
            "n": len(visible),
        })
    if fits:
        info["fits"] = fits
    else:
        info.setdefault("notes", []).append("The fit needs at least three visible points and two distinct X values.")
