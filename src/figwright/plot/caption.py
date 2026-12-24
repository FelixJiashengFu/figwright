"""Methods caption generation for rendered data plots."""

from __future__ import annotations

from ..plot_filters import describe_filter

TESTS_ZH = {
    "Welch's t-test": "Welch t 检验",
    "Mann-Whitney U test": "Mann–Whitney U 检验",
    "one-way ANOVA": "单因素方差分析",
    "Kruskal-Wallis": "Kruskal–Wallis 检验",
    "one-way ANOVA with Tukey HSD": "单因素方差分析，事后用 Tukey HSD 比较",
    "Kruskal-Wallis with Holm-corrected Mann-Whitney U tests": "Kruskal–Wallis 检验，事后用经 Holm 校正的 Mann–Whitney U 检验比较",
}


def caption(info: dict, lang: str = "en") -> str:
    """A methods sentence describing the statistics actually computed, ready for a figure legend."""
    from .. import plot_bio

    spec = info.get("spec") or {}
    parts: list[str] = []
    err = {"sd": "SD", "sem": "SEM", "ci95": "95% CI"}.get(info.get("error") or "")
    axes = ", ".join(axis for axis in ("x", "y") if spec.get(f"log{axis}"))
    flt = info.get("filter") or {}
    removed = flt and flt["kept_rows"] < flt["total_rows"]  # a filter that keeps every row changed nothing
    if lang == "zh":
        if removed:
            rules = "；".join(describe_filter(rule, "zh") for rule in spec["filters"])
            parts.append(f"筛选后保留 {flt['kept_rows']:,} / {flt['total_rows']:,} 行（{rules}）。")
        if err:
            parts.append(f"数据以均值 ± {err} 表示。")
        if slices := info.get("slices"):
            parts.append(f"扇区为各「{slices['by']}」的「{slices['of']}」合计" + (f"，「{slices['other']}」合并了最小的 {slices['combined']} 类。" if slices["combined"] else "。"))
        st = info.get("stats") or {}
        if st.get("test"):
            ns = "、".join(f"{g['name']} n = {g['n']}" for g in st.get("groups", []))
            parts.append(f"统计检验：{TESTS_ZH.get(st['test'], st['test'])}（{ns}）。")
            om = st.get("omnibus")
            if om:
                parts.append(f"整体检验（{TESTS_ZH.get(om['test'], om['test'])}）：p = {om['p']:.3g}。")
            parts.append("ns 不显著，* p < 0.05，** p < 0.01，*** p < 0.001，**** p < 0.0001。")
        if info.get("fit"):
            f = info["fit"]
            scale = f"（log₁₀ 转换：{axes}）" if axes else ""
            parts.append(f"线性回归{scale}：r = {f['r']:.3f}，R² = {f['r2']:.3f}，p = {f['p']:.3g}，n = {f['n']}。")
        if info.get("counts") is not None and spec.get("kind") == "volcano":
            parts.append(f"阈值：|log2FC| ≥ {spec['fc_threshold']:g} 且 p < {spec['p_threshold']:g}。")
    else:
        if removed:
            parts.append(f"Filtered to {flt['kept_rows']:,} of {flt['total_rows']:,} rows ({'; '.join(flt['rules'])}).")
        if err:
            parts.append(f"Data are shown as mean ± {err}.")
        if slices := info.get("slices"):
            parts.append(f"Slices show the total of {slices['of']} for each {slices['by']}" + (f"; '{slices['other']}' adds up the {slices['combined']} smallest." if slices["combined"] else "."))
        st = info.get("stats") or {}
        if st.get("test"):
            ns = ", ".join(f"{g['name']} n = {g['n']}" for g in st.get("groups", []))
            parts.append(f"Statistics: {st['test']} ({ns}).")
            om = st.get("omnibus")
            if om:
                parts.append(f"Overall {om['test']}: p = {om['p']:.3g}.")
            parts.append("ns, not significant; * p < 0.05; ** p < 0.01; *** p < 0.001; **** p < 0.0001.")
        if info.get("fit"):
            f = info["fit"]
            scale = f" (log₁₀-transformed {axes})" if axes else ""
            parts.append(f"Linear regression{scale}: r = {f['r']:.3f}, R² = {f['r2']:.3f}, p = {f['p']:.3g}, n = {f['n']}.")
        if info.get("counts") is not None and spec.get("kind") == "volcano":
            parts.append(f"Thresholds: |log2FC| ≥ {spec['fc_threshold']:g} and p < {spec['p_threshold']:g}.")
    return ("" if lang == "zh" else " ").join(parts + plot_bio.caption(info, lang))
