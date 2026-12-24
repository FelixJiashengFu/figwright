"""The statistics printed on survival, dose-response and forest plots, against published results."""

from __future__ import annotations

import math

import numpy as np
import pytest

from figwright import biostats

# Freireich et al., Blood 1963;21:699. Weeks in remission; 0 = still in remission.
PLACEBO = ([1, 1, 2, 2, 3, 4, 4, 5, 5, 8, 8, 8, 8, 11, 11, 12, 12, 15, 17, 22, 23], [1] * 21)
SIX_MP = (
    [6, 6, 6, 6, 7, 9, 10, 10, 11, 13, 16, 17, 19, 20, 22, 23, 25, 32, 32, 34, 35],
    [1, 1, 1, 0, 1, 0, 1, 0, 0, 1, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0],
)

# Inderjit et al. 2002, the ryegrass data shipped with R's drc package: root length against ferulic acid (mM).
RYEGRASS = {
    0: [7.580000, 8.000000, 8.328571, 7.250000, 7.375000, 7.962500],
    0.94: [8.355556, 6.914286, 7.750000], 1.88: [6.871429, 6.450000, 5.922222], 3.75: [1.925000, 2.885714, 4.233333],
    7.5: [1.187500, 0.857143, 1.057143], 15: [0.687500, 0.525000, 0.825000], 30: [0.250000, 0.220000, 0.440000],
}

# Colditz et al., JAMA 1994;271:698: TB cases and non-cases, vaccinated then control.
BCG = [
    (4, 119, 11, 128), (6, 300, 29, 274), (3, 228, 11, 209), (62, 13536, 248, 12619), (33, 5036, 47, 5761),
    (180, 1361, 372, 1079), (8, 2537, 10, 619), (505, 87886, 499, 87892), (29, 7470, 45, 7232),
    (17, 1699, 65, 1600), (186, 50448, 141, 27197), (5, 2493, 3, 2338), (27, 16886, 29, 17825),
]


def bcg_log_rr():
    rows = [(math.log(a / (a + b) / (c / (c + d))), math.sqrt(1 / a - 1 / (a + b) + 1 / c - 1 / (c + d))) for a, b, c, d in BCG]
    return np.array(rows).T


def test_kaplan_meier_matches_the_published_6mp_table():
    km = biostats.kaplan_meier(*SIX_MP)
    assert km["time"].tolist() == [6, 7, 10, 13, 16, 22, 23]
    assert km["at_risk"].tolist() == [21, 17, 15, 12, 11, 7, 6]
    assert km["survival"] == pytest.approx([0.8571, 0.8067, 0.7529, 0.6902, 0.6275, 0.5378, 0.4482], abs=5e-5)
    assert (km["median"], km["median_low"], km["median_high"]) == (23, 13, None)
    placebo = biostats.kaplan_meier(*PLACEBO)
    assert (placebo["median"], placebo["median_low"], placebo["median_high"]) == (8, 4, 11)


def test_kaplan_meier_agrees_with_scipy():
    from scipy import stats

    time, event = np.array(SIX_MP[0], float), np.array(SIX_MP[1], bool)
    sample = stats.CensoredData(uncensored=time[event], right=time[~event])
    sf = stats.ecdf(sample).sf
    band = sf.confidence_interval(0.95, method="log-log")
    km = biostats.kaplan_meier(time, event)
    assert km["survival"] == pytest.approx(sf.evaluate(km["time"]))
    assert km["low"] == pytest.approx(band.low.evaluate(km["time"]))
    assert km["high"] == pytest.approx(band.high.evaluate(km["time"]))


def test_logrank_matches_the_textbook_and_scipy():
    from scipy import stats

    out = biostats.logrank([PLACEBO, SIX_MP])
    assert out["chi2"] == pytest.approx(16.793, abs=1e-3) and out["df"] == 1
    samples = [stats.CensoredData(uncensored=np.array(t, float)[np.array(e, bool)], right=np.array(t, float)[~np.array(e, bool)]) for t, e in (PLACEBO, SIX_MP)]
    assert out["p"] == pytest.approx(stats.logrank(*samples).pvalue)


def test_logrank_does_not_depend_on_group_order():
    third = ([3, 9, 14, 20, 28, 30], [1, 1, 0, 1, 0, 1])
    a = biostats.logrank([PLACEBO, SIX_MP, third])
    b = biostats.logrank([third, PLACEBO, SIX_MP])
    assert a["df"] == 2 and a["chi2"] == pytest.approx(b["chi2"])


def test_cox_hazard_ratio_matches_the_textbook():
    out = biostats.hazard_ratio(SIX_MP, PLACEBO)
    assert (out["log_hr"], out["se"]) == pytest.approx((1.572, 0.412), abs=6e-4)
    flipped = biostats.hazard_ratio(PLACEBO, SIX_MP)
    assert flipped["hr"] == pytest.approx(1 / out["hr"]) and flipped["high"] < 1


def test_no_hazard_ratio_without_events_in_both_groups():
    assert biostats.hazard_ratio(PLACEBO, ([5, 9, 12], [0, 0, 0])) is None
    assert biostats.hazard_ratio(([10, 11, 12], [1, 1, 1]), ([1, 2, 3], [1, 1, 1])) is None  # complete separation


def test_logistic_fit_matches_drc():
    dose = np.concatenate([[d] * len(v) for d, v in RYEGRASS.items()])
    fit = biostats.fit_logistic4(dose, np.concatenate(list(RYEGRASS.values())))
    # drm(rootl ~ conc, data = ryegrass, fct = LL.4()); drc's b is minus the Hill slope.
    assert fit["hill"] == pytest.approx(-2.98222, abs=1e-3)
    assert fit["bottom"] == pytest.approx(0.48141, abs=1e-3)
    assert fit["top"] == pytest.approx(7.79296, abs=1e-3)
    assert fit["ec50"] == pytest.approx(3.05795, abs=1e-3)
    assert fit["rse"] == pytest.approx(0.51963, abs=1e-4) and fit["df"] == 20
    # drc takes standard errors from the observed Hessian; Figwright, like R's nls and
    # Prism, from the Jacobian. On these data the two differ by less than 2%.
    assert fit["se"]["hill"] == pytest.approx(0.46506, rel=0.02)
    assert fit["se"]["log_ec50"] == pytest.approx(0.18573 / (3.05795 * math.log(10)), rel=0.02)


def test_logistic_standard_errors_match_scipy():
    from scipy.optimize import curve_fit

    dose = np.concatenate([[d] * len(v) for d, v in RYEGRASS.items()])
    root = np.concatenate(list(RYEGRASS.values()))
    fit = biostats.fit_logistic4(dose, root)
    _, cov = curve_fit(biostats.logistic4, dose, root, p0=[fit[k] for k in ("bottom", "top", "log_ec50", "hill")])
    ours = [fit["se"][k] for k in ("bottom", "top", "log_ec50", "hill")]
    assert ours == pytest.approx(np.sqrt(np.diag(cov)).tolist(), rel=1e-3)


@pytest.mark.parametrize("scale", [1e-9, 1.0, 1e6])
def test_logistic_fit_recovers_a_known_curve_at_any_scale(scale):
    dose = np.logspace(-3, 3, 13) * scale
    fit = biostats.fit_logistic4(dose, biostats.logistic4(dose, 2, 98, math.log10(scale) + 0.4, 1.3))
    assert fit["ec50"] / scale == pytest.approx(10**0.4, rel=1e-4)
    assert (fit["bottom"], fit["top"], fit["hill"]) == pytest.approx((2, 98, 1.3), rel=1e-4)


def test_logistic_fit_admits_what_it_cannot_know():
    dose = [1, 1, 3, 3, 10, 10, 30, 30]
    rising = biostats.fit_logistic4(dose, [1, 1.2, 2.1, 1.9, 4.2, 3.9, 9.6, 10.4])  # no upper plateau yet
    assert rising is None or not rising["inside"] or not rising["determined"] or rising["ec50_high"] > 30
    assert biostats.fit_logistic4([1, 1, 2, 2], [1, 2, 3, 4]) is None
    assert biostats.fit_logistic4(dose, [5] * 8) is None


def test_random_effects_pooling_matches_metafor():
    out = biostats.pool_random(*bcg_log_rr())
    # rma(yi, vi, data = dat, method = "DL") on metafor's dat.bcg
    assert out["q"] == pytest.approx(152.2330, abs=1e-3) and out["df"] == 12
    assert out["tau2"] == pytest.approx(0.3088, abs=1e-4)
    assert out["i2"] == pytest.approx(92.12, abs=0.01)
    assert (out["effect"], out["se"]) == pytest.approx((-0.7141, 0.1787), abs=1e-4)
    assert sum(out["weights"]) == pytest.approx(100)


def test_homogeneous_studies_pool_like_a_fixed_effect():
    out = biostats.pool_random([0.2, 0.2, 0.2], [0.1, 0.2, 0.4])
    assert out["tau2"] == 0 and out["i2"] == 0 and out["effect"] == pytest.approx(0.2)


def test_p_values_are_printed_without_false_zeroes():
    assert [biostats.p_text(p) for p in (3e-9, 0.0042, 0.049, None)] == ["p < 0.0001", "p = 0.0042", "p = 0.049", "p n/a"]
