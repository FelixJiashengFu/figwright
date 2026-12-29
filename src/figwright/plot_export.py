"""Tabular CSV exports, filtered dataframe helpers, and CLI summary formatting for charts."""

from __future__ import annotations

import csv
import io
import math
from typing import Any

from .plot_filters import PlotError, apply_filters, is_number, normalize_filters


def _col_resolver(columns: list[str]):
    lower = {str(c).lower(): str(c) for c in columns}

    def resolve(value: Any) -> str | None:
        if value is None or value == "":
            return None
        v = str(value)
        if v in columns:
            return v
        return lower.get(v.lower().strip())

    return resolve


def filter_dataframe(df, raw_filters: Any) -> tuple[Any, dict]:
    """Normalize and apply raw filter rules to a DataFrame without rendering a chart."""
    cols = [str(c) for c in df.columns]
    numeric = [c for c in cols if is_number(df[c])]
    normalized = normalize_filters(raw_filters, _col_resolver(cols), numeric, cols)
    return apply_filters(df, {"filters": normalized})


def _dict_rows_to_csv(rows: list[dict[str, Any]]) -> bytes:
    if not rows:
        return b""
    fieldnames: list[str] = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        cleaned = {}
        for k in fieldnames:
            v = row.get(k, "")
            if v is None or (isinstance(v, float) and not math.isfinite(v)):
                cleaned[k] = ""
            else:
                cleaned[k] = v
        writer.writerow(cleaned)
    return buf.getvalue().encode("utf-8")


def stats_rows_from_info(info: dict) -> list[dict[str, Any]]:
    """Flatten computed chart statistics (stats, fit, counts, analysis) into tabular dict rows."""
    rows: list[dict[str, Any]] = []
    spec = info.get("spec") or {}

    if st := info.get("stats"):
        for g in st.get("groups") or []:
            rows.append({
                "section": "group_summary",
                "name": g.get("name", ""),
                "n": g.get("n"),
                "mean": g.get("mean"),
                "sd": g.get("sd"),
                "sem": g.get("sem"),
                "median": g.get("median"),
                "q25": g.get("q25"),
                "q75": g.get("q75"),
                "test": st.get("test", ""),
            })
        if om := st.get("omnibus"):
            rows.append({
                "section": "omnibus",
                "test": om.get("test", ""),
                "statistic": om.get("statistic", om.get("stat")),
                "p": om.get("p"),
            })
        for c in st.get("comparisons") or []:
            rows.append({
                "section": "comparison",
                "group_a": c.get("a", ""),
                "group_b": c.get("b", ""),
                "p": c.get("p"),
                "p_adj": c.get("p_adj"),
                "stars": c.get("stars", ""),
                "test": st.get("test", ""),
            })

    if fit := info.get("fit"):
        rows.append({
            "section": "fit",
            "n": fit.get("n"),
            "slope": fit.get("slope"),
            "intercept": fit.get("intercept"),
            "r": fit.get("r"),
            "r2": fit.get("r2"),
            "p": fit.get("p"),
        })

    if counts := info.get("counts"):
        fc_thr = spec.get("fc_threshold")
        p_thr = spec.get("p_threshold")
        for key in ("up", "down", "not_significant"):
            if key in counts:
                rows.append({
                    "section": "volcano_counts",
                    "category": key,
                    "count": counts[key],
                    "fc_threshold": fc_thr,
                    "p_threshold": p_thr,
                })

    if analysis := info.get("analysis"):
        kind = analysis.get("kind")
        if kind == "hist":
            items = [("Overall", analysis.get("overall"))] if analysis.get("overall") else []
            for g in analysis.get("groups") or []:
                items.append((g.get("name", ""), g))
            for label, item in items:
                if not item:
                    continue
                q25, q75 = item.get("q25"), item.get("q75")
                iqr = (q75 - q25) if isinstance(q25, (int, float)) and isinstance(q75, (int, float)) else None
                rows.append({
                    "section": "histogram",
                    "group": label,
                    "n": item.get("n"),
                    "bins": item.get("bins"),
                    "min": item.get("min"),
                    "max": item.get("max"),
                    "mean": item.get("mean"),
                    "sd": item.get("sd"),
                    "median": item.get("median"),
                    "q25": q25,
                    "q75": q75,
                    "iqr": iqr,
                })
        elif kind == "survival":
            if lr := analysis.get("logrank"):
                rows.append({"section": "survival_logrank", "chi2": lr.get("chi2"), "df": lr.get("df"), "p": lr.get("p")})
            if hr := analysis.get("hr"):
                rows.append({
                    "section": "survival_hr",
                    "of": hr.get("of"),
                    "to": hr.get("to"),
                    "hr": hr.get("hr"),
                    "ci_low": hr.get("low"),
                    "ci_high": hr.get("high"),
                    "p": hr.get("p"),
                })
            for g in analysis.get("groups") or []:
                rows.append({
                    "section": "survival_group",
                    "group": g.get("name"),
                    "n": g.get("n"),
                    "events": g.get("events"),
                    "median": g.get("median"),
                    "ci_low": g.get("low"),
                    "ci_high": g.get("high"),
                })
        elif kind == "dose":
            for c in analysis.get("curves") or []:
                rows.append({
                    "section": "dose_curve",
                    "curve": c.get("name"),
                    "ec50": c.get("ec50"),
                    "ec50_low": c.get("ec50_low"),
                    "ec50_high": c.get("ec50_high"),
                    "hill": c.get("hill"),
                    "r2": c.get("r2"),
                    "trusted": c.get("trusted"),
                    "unit": analysis.get("unit", ""),
                })
        elif kind == "forest" and analysis.get("pooled"):
            p = analysis["pooled"]
            rows.append({
                "section": "forest_pooled",
                "k": analysis.get("k"),
                "effect": p.get("effect"),
                "ci_low": p.get("low"),
                "ci_high": p.get("high"),
                "p": p.get("p"),
                "i2": p.get("i2"),
                "tau2": p.get("tau2"),
                "q": p.get("q"),
                "df": p.get("df"),
                "q_p": p.get("q_p"),
            })
    return rows


def export_filtered_csv(df, spec: dict) -> tuple[bytes, dict]:
    """Apply normalized spec filters and return filtered rows as UTF-8 CSV bytes."""
    from . import plot

    norm = plot.normalize_spec(spec or {}, df)
    filtered_df, filter_meta = apply_filters(df, norm)
    data = plot.table_csv(filtered_df).encode("utf-8")
    return data, {"spec": norm, "filter": filter_meta, "rows": len(filtered_df), "columns": len(filtered_df.columns)}


def export_stats_csv(df, spec: dict, theme: str | None = None) -> tuple[bytes, dict]:
    """Compute chart statistics and return them as UTF-8 CSV bytes."""
    from . import plot

    _svg, info = plot.render_plot(df, spec or {}, theme, "svg")
    rows = stats_rows_from_info(info)
    if not rows:
        raise PlotError("This chart has no computed statistics to export.")
    return _dict_rows_to_csv(rows), {**info, "rows": len(rows)}


def export_volcano_hits_csv(df, spec: dict) -> tuple[bytes, dict]:
    """Return significant volcano plot hits sorted by significance with direction ('up' or 'down')."""
    import numpy as np

    from . import plot

    norm = plot.normalize_spec(spec or {}, df)
    if norm["kind"] != "volcano":
        raise PlotError("Volcano hit list export is only available for volcano plots.")
    filtered_df, filter_meta = apply_filters(df, norm)
    x, pcol = norm["x"], norm["y"][0]
    sub = filtered_df.dropna(subset=[x, pcol]).copy()
    p = sub[pcol].to_numpy(dtype=float)
    fc = sub[x].to_numpy(dtype=float)
    ok = (p > 0) & (p <= 1) & np.isfinite(fc)
    if not ok.any():
        raise PlotError("The p-value column has no values between 0 and 1.")
    sub = sub.iloc[np.nonzero(ok)[0]].copy()
    p, fc = p[ok], fc[ok]
    sig = p < norm["p_threshold"]
    up = sig & (fc > 0) & (fc >= norm["fc_threshold"])
    down = sig & (fc < 0) & (fc <= -norm["fc_threshold"])
    hits_mask = up | down
    if not hits_mask.any():
        raise PlotError("No significant volcano hits match the current thresholds.")
    hits_idx = np.nonzero(hits_mask)[0]
    order = np.lexsort((-np.abs(fc[hits_idx]), p[hits_idx]))
    ordered_idx = hits_idx[order]
    hits_df = sub.iloc[ordered_idx].copy()
    dir_col = "direction" if "direction" not in hits_df.columns else "volcano_direction"
    logp_col = "neg_log10_p" if "neg_log10_p" not in hits_df.columns else "volcano_neg_log10_p"
    hits_df[dir_col] = np.where(up[ordered_idx], "up", "down")
    hits_df[logp_col] = np.round(-np.log10(p[ordered_idx]), 6)
    data = plot.table_csv(hits_df).encode("utf-8")
    counts = {"up": int(up.sum()), "down": int(down.sum()), "not_significant": int((~hits_mask).sum())}
    return data, {"spec": norm, "filter": filter_meta, "rows": len(hits_df), "counts": counts}


EXPORT_KINDS = ("csv", "stats_csv", "volcano_hits_csv")


def export_table_data(df, spec: dict, kind: str, theme: str | None = None) -> tuple[bytes, dict]:
    """Dispatch tabular CSV exports by kind ('csv', 'stats_csv', 'volcano_hits_csv')."""
    fmt = str(kind or "csv").lower().strip().lstrip(".")
    if fmt == "csv":
        return export_filtered_csv(df, spec)
    if fmt == "stats_csv":
        return export_stats_csv(df, spec, theme)
    if fmt == "volcano_hits_csv":
        return export_volcano_hits_csv(df, spec)
    raise PlotError(f"Unknown tabular export format {fmt!r}. Available: {', '.join(EXPORT_KINDS)}.")


def _fmt_stat(v: Any) -> str:
    if v is None:
        return "-"
    if isinstance(v, float):
        return f"{v:.3g}" if 0 < abs(v) < 0.01 else f"{v:g}"
    return str(v)


def format_table_summary(df, columns: list[dict], filter_meta: dict | None = None) -> str:
    """Format column summary lines for CLI --describe output including range, central tendency, and missingness."""
    if filter_meta and filter_meta.get("active"):
        header = f"{len(df):,} of {filter_meta['total_rows']:,} rows (filtered) x {len(columns)} columns"
    else:
        header = f"{len(df):,} rows x {len(columns)} columns"
    lines = [
        header,
        f"{'Column':<20} {'Type':<7} {'Unique':>7} {'Filled':>7} {'Miss':>6}  {'Min':>9} {'Max':>9} {'Mean':>9} {'Median':>9}  Examples",
        "-" * 112,
    ]
    for c in columns:
        ex = ", ".join(str(v) for v in (c.get("examples") or []))
        lines.append(
            f"{str(c['name'])[:20]:<20} {c['type']:<7} {c['unique']:>7} {c['rows']:>7} {c.get('missing', 0):>6}  "
            f"{_fmt_stat(c.get('min')):>9} {_fmt_stat(c.get('max')):>9} {_fmt_stat(c.get('mean')):>9} {_fmt_stat(c.get('median')):>9}  {ex}"
        )
    return "\n".join(lines)
