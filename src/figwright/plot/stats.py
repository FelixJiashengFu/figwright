"""Statistical comparisons, spread calculations, series aggregation, and native chart data."""

from __future__ import annotations

import math
from typing import Any

from ..plot_filters import PlotError, apply_filters, is_number
from .common import MAX_LINE_GROUPS, _colors
from .spec import normalize_spec


def stars(p: float) -> str:
    if math.isnan(p):
        return "n/a"
    return "****" if p < 1e-4 else "***" if p < 1e-3 else "**" if p < 1e-2 else "*" if p < 0.05 else "ns"


def holm(pvalues: list[float]) -> list[float]:
    """Holm-Bonferroni step-down adjustment."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adj = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        adj[i] = running
    return adj


def group_values(df, x: str, y: str) -> tuple[list[str], list]:
    sub = df[[x, y]].dropna()
    grouped = sub.groupby(sub[x].astype(str), sort=False)[y]
    pairs = [(name, group.to_numpy(dtype=float)) for name, group in grouped]
    return [name for name, _ in pairs], [values for _, values in pairs]


def compare_groups(names: list[str], values: list, test: str = "parametric") -> dict:
    """Omnibus and pairwise comparisons between groups of measurements."""
    import numpy as np
    from scipy import stats as st

    out: dict[str, Any] = {"groups": [], "comparisons": [], "omnibus": None, "notes": [], "test": ""}
    for n, v in zip(names, values, strict=False):
        out["groups"].append({"name": n, "n": int(v.size), "mean": float(np.mean(v)) if v.size else float("nan"), "sd": float(np.std(v, ddof=1)) if v.size > 1 else float("nan"), "median": float(np.median(v)) if v.size else float("nan")})
    usable = [(n, v) for n, v in zip(names, values, strict=False) if v.size >= 2]
    if len(usable) < 2:
        out["notes"].append("At least two groups with two or more values each are needed for a test.")
        return out
    if any(v.size < 3 for _n, v in usable):
        out["notes"].append("Some groups have fewer than 3 values: treat the p-values as a rough guide only.")
    if len(usable) > 12:
        out["notes"].append("More than 12 groups: pairwise comparisons were skipped.")
    flat = [n for n, v in usable if float(np.ptp(v)) == 0.0]
    if flat:
        out["notes"].append(f"Every value is identical within these groups: {', '.join(flat[:6])}.")
        all_same = min(v.min() for _n, v in usable) == max(v.max() for _n, v in usable)
        if all_same or (test == "parametric" and len(flat) == len(usable)):
            out["notes"].append("The test was skipped because the data have no variation within any group.")
            return out
    if test == "parametric":
        skewed = []
        for n, v in usable:
            if 3 <= v.size <= 5000 and np.ptp(v) > 0:
                try:
                    if st.shapiro(v).pvalue < 0.05:
                        skewed.append(n)
                except ValueError:
                    pass
        if skewed:
            out["notes"].append(f"Shapiro-Wilk suggests non-normal data in: {', '.join(skewed[:6])}. Consider the non-parametric test.")

    def pair(a, b) -> float:
        try:
            if test == "parametric":
                return float(st.ttest_ind(a, b, equal_var=False).pvalue)
            return float(st.mannwhitneyu(a, b, alternative="two-sided").pvalue)
        except ValueError:
            return float("nan")

    if len(usable) == 2:
        (na, a), (nb, b) = usable
        p = pair(a, b)
        out["test"] = "Welch's t-test" if test == "parametric" else "Mann-Whitney U test"
        comp = {"a": na, "b": nb, "p": p, "p_adj": p, "stars": stars(p)}
        if test == "parametric":
            pooled = math.sqrt(((a.size - 1) * np.var(a, ddof=1) + (b.size - 1) * np.var(b, ddof=1)) / max(1, a.size + b.size - 2))
            comp["cohen_d"] = float((np.mean(a) - np.mean(b)) / pooled) if pooled > 0 else float("nan")
        out["comparisons"].append(comp)
        return out

    arrays = [v for _n, v in usable]
    try:
        if test == "parametric":
            res = st.f_oneway(*arrays)
            out["omnibus"] = {"test": "one-way ANOVA", "statistic": float(res.statistic), "p": float(res.pvalue)}
        else:
            res = st.kruskal(*arrays)
            out["omnibus"] = {"test": "Kruskal-Wallis", "statistic": float(res.statistic), "p": float(res.pvalue)}
    except ValueError as exc:
        out["notes"].append(f"The overall test could not be run ({exc}).")
    if len(usable) > 12:
        out["test"] = out["omnibus"]["test"] if out["omnibus"] else ""
        return out
    pairs = [(i, j) for i in range(len(usable)) for j in range(i + 1, len(usable))]
    if test == "parametric":
        out["test"] = "one-way ANOVA with Tukey HSD"
        try:
            tk = st.tukey_hsd(*arrays)
            for i, j in pairs:
                p = float(tk.pvalue[i, j])
                out["comparisons"].append({"a": usable[i][0], "b": usable[j][0], "p": p, "p_adj": p, "stars": stars(p)})
        except (ValueError, AttributeError) as exc:
            out["notes"].append(f"Tukey HSD could not be run ({exc}).")
    else:
        out["test"] = "Kruskal-Wallis with Holm-corrected Mann-Whitney U tests"
        raw = [pair(usable[i][1], usable[j][1]) for i, j in pairs]
        adj = holm([1.0 if math.isnan(p) else p for p in raw])
        for (i, j), p, pa in zip(pairs, raw, adj, strict=False):
            out["comparisons"].append({"a": usable[i][0], "b": usable[j][0], "p": p, "p_adj": pa, "stars": stars(pa)})
    return out


def spread(values, kind: str | None) -> float:
    import numpy as np
    from scipy import stats as st

    n = values.size
    if not kind or n < 2:
        return 0.0
    sd = float(np.std(values, ddof=1))
    if kind == "sd":
        return sd
    sem = sd / math.sqrt(n)
    if kind == "sem":
        return sem
    return float(st.t.ppf(0.975, n - 1)) * sem


def _levels(column, limit: int, unit: str = "groups") -> list[str]:
    """Protect both renderers from clutter without silently dropping data."""
    labels = column.dropna().astype(str).unique().tolist()
    if not labels:
        raise PlotError(f"No nonempty {unit} to plot.")
    if len(labels) > limit:
        raise PlotError(f"This chart supports up to {limit} {unit}. Found {len(labels)}. Filter or aggregate the table first.")
    return labels


def _bar_series(df, spec: dict) -> tuple[Any, str, list[tuple[str, str, str | None]], list[str]]:
    """Resolve what the bars are: ``(table, x column, [(legend label, y column, group value)], categories)``."""
    x = spec["x"]
    ys = spec["y"]
    if x is None:
        df = df.assign(**{"": "all"})
        x = ""
    if spec["kind"] == "bar" and len(ys) > 1:
        series: list[tuple[str, str, str | None]] = [(y, y, None) for y in ys]
    elif spec["group"]:
        df = df.dropna(subset=[spec["group"]])
        gvals = _levels(df[spec["group"]], 8)
        series = [(g, ys[0], g) for g in gvals]
    else:
        series = [(ys[0], ys[0], None)]
    cats = _levels(df[x], 40, "categories")
    return df, x, series, cats


def _line_series(df, spec: dict) -> tuple[bool, list[str], list[dict]]:
    """Mean and spread per x for every line: ``(x is numeric, category order, [{name, x, mean, err}])``.

    With a text x axis every series is placed on the same category order, so a
    series that lacks one category leaves a gap instead of sliding sideways.
    """
    import numpy as np

    x, ys, group = spec["x"], spec["y"], spec["group"]
    numeric_x = is_number(df[x])
    order = [] if numeric_x else list(dict.fromkeys(df[x].dropna().astype(str)))
    if group:
        y = ys[0]
        table = df[[x, y, group]].dropna()
        grouped = table.groupby(table[group].astype(str), sort=False)
        if len(grouped) > MAX_LINE_GROUPS:
            raise PlotError(f"A line chart supports up to {MAX_LINE_GROUPS} groups. Choose fewer groups.")
        series = ((key, part, y) for key, part in grouped)
    else:
        series = ((y, df[[x, y]].dropna(), y) for y in ys)
    out: list[dict] = []
    for name, sub, y in series:
        keys = x if numeric_x else sub[x].astype(str)
        values = sub.groupby(keys, sort=numeric_x)[y]
        means = values.mean()
        errs = means * 0.0
        if spec["error"]:
            errs = values.std().fillna(0.0)
            if spec["error"] != "sd":
                n = values.count()
                errs /= np.sqrt(n)
                if spec["error"] == "ci95":
                    from scipy import stats as st

                    errs = errs * np.where(n > 1, st.t.ppf(0.975, n - 1), 0.0)
        if not numeric_x:
            means = means.reindex(order)
            errs = errs.reindex(order, fill_value=0.0)
        xs = means.index.to_numpy(dtype=float) if numeric_x else np.arange(len(order), dtype=float)
        out.append({"name": name, "x": xs, "mean": means.to_numpy(dtype=float), "err": errs.to_numpy(dtype=float)})
    if not any(np.isfinite(line["mean"]).any() for line in out):
        raise PlotError("No rows have both an X value and a numeric Y value for this line chart.")
    return numeric_x, order, out


def _pie_totals(df, spec: dict):
    x, ycol = spec["x"], spec["y"][0]
    sub = df[[x, ycol]].dropna()
    totals = sub.assign(**{x: sub[x].astype(str)}).groupby(x, sort=False)[ycol].sum()
    if (totals < 0).any():
        raise PlotError("Pie chart category totals cannot be negative.")
    totals = totals[totals > 0]
    if totals.empty:
        raise PlotError("A pie chart needs positive values.")
    combined = max(0, len(totals) - 9) if len(totals) > 10 else 0
    if combined:
        top = totals.sort_values(ascending=False)
        totals = top.iloc[:9].copy()
        other = "other"
        while other in totals.index:
            other += " (combined)"
        totals.loc[other] = float(top.iloc[9:].sum())
    totals.attrs["combined"] = combined
    return totals


def chart_data(df, spec: dict, theme: str | None = None) -> dict | None:
    """The numbers behind a chart, for the kinds an office program can draw natively.

    Returns ``None`` for box, violin, histogram, heat map and volcano plots;
    exporters embed a picture for those. Values are plain floats (``None`` = no data).
    """
    import numpy as np

    spec = normalize_spec(spec, df)
    df, _filter_meta = apply_filters(df, spec)
    kind = spec["kind"]
    base = {"kind": kind, "title": spec["title"], "xlabel": spec["xlabel"], "ylabel": spec["ylabel"], "error": None, "logx": spec["logx"], "logy": spec["logy"], "spec": spec}

    def clean(v: float) -> float | None:
        return float(v) if math.isfinite(v) else None

    if kind == "bar":
        table, x, series, cats = _bar_series(df, spec)
        single = len(series) == 1
        rows = []
        any_err = False
        for lab, ycol, gval in series:
            sub = table if gval is None else table[table[spec["group"]].astype(str) == gval]
            lookup = dict(zip(*group_values(sub, x, ycol), strict=False))
            means, errs = [], []
            for cat in cats:
                v = lookup.get(cat)
                if v is None or not v.size:
                    means.append(None)
                    errs.append(0.0)
                    continue
                means.append(clean(float(np.mean(v))))
                errs.append(spread(v, spec["error"]))
            any_err = any_err or any(e > 0 for e in errs)
            rows.append({"name": lab, "values": means, "errors": errs})
        base.update(categories=cats, series=rows, colors=_colors(spec, theme, len(cats) if single else len(series)), vary=single, error=spec["error"] if any_err else None)
        base["xlabel"] = base["xlabel"] or x
        base["ylabel"] = base["ylabel"] or (spec["y"][0] if len(spec["y"]) == 1 else "")
        return base
    if kind == "line":
        numeric_x, order, lines = _line_series(df, spec)
        rows = []
        any_err = False
        for ln in lines:
            errs = [float(e) for e in ln["err"]]
            any_err = any_err or any(e > 0 for e in errs)
            if numeric_x:
                rows.append({"name": ln["name"], "x": [float(v) for v in ln["x"]], "values": [clean(float(v)) for v in ln["mean"]], "errors": errs})
            else:
                values: list[float | None] = [None] * len(order)
                errors = [0.0] * len(order)
                for xi, m, e in zip(ln["x"], ln["mean"], errs, strict=False):
                    values[int(xi)] = clean(float(m))
                    errors[int(xi)] = e
                rows.append({"name": ln["name"], "values": values, "errors": errors})
        base.update(categories=order, numeric_x=numeric_x, series=rows, colors=_colors(spec, theme, len(rows)), vary=False, error=spec["error"] if any_err else None)
        base["xlabel"] = base["xlabel"] or spec["x"]
        base["ylabel"] = base["ylabel"] or (spec["y"][0] if len(spec["y"]) == 1 else "")
        return base
    if kind == "scatter":
        x, ycol = spec["x"], spec["y"][0]
        sub = df[[c for c in (x, ycol, spec["group"]) if c]].dropna()
        if sub.empty:
            raise PlotError("A scatter plot needs at least one complete data point.")
        groups = _levels(sub[spec["group"]], 10) if spec["group"] else [None]
        rows = []
        for g in groups:
            part = sub if g is None else sub[sub[spec["group"]].astype(str) == g]
            rows.append({"name": g if g is not None else ycol, "x": [float(v) for v in part[x]], "values": [float(v) for v in part[ycol]], "errors": None})
        base.update(categories=[], numeric_x=True, series=rows, colors=_colors(spec, theme, len(rows)), vary=False, fit=bool(spec["fit"]) and len(rows) == 1 and not spec["logx"] and not spec["logy"])
        base["xlabel"] = base["xlabel"] or x
        base["ylabel"] = base["ylabel"] or ycol
        return base
    if kind == "pie":
        totals = _pie_totals(df, spec)
        base.update(categories=[str(k) for k in totals.index], series=[{"name": spec["y"][0], "values": [float(v) for v in totals.to_numpy(dtype=float)], "errors": None}], colors=_colors(spec, theme, len(totals)), vary=True)
        return base
    return None
