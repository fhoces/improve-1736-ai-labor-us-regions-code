"""Checks of every step on made-up inputs, against values computed by separate code (test/make_fake.py) or by statsmodels.

usage: python3 test/run_tests.py <fake inputs folder> <output folder of run_all on it> <code folder> [<checks file>]
Exit code 1 when any check fails. Each check prints its pair of numbers.
"""
import os
import sys

import numpy as np
import pandas as pd

fake, out, code = sys.argv[1], sys.argv[2], sys.argv[3]
checks_file = sys.argv[4] if len(sys.argv) > 4 else None
sys.path.insert(0, code)
import pipeline as P  # noqa: E402
import settings as S  # noqa: E402

here = os.path.dirname(os.path.abspath(__file__))
lines, failed = [], 0


def check(name, ours, ref, tol):
    global failed
    ok = bool(np.all(np.abs(np.asarray(ours, float) - np.asarray(ref, float)) <= tol))
    failed += not ok
    o = np.asarray(ours, float).ravel()
    r = np.asarray(ref, float).ravel()
    gap = float(np.max(np.abs(o - r))) if o.size else float("nan")
    lines.append(f"{'PASSED' if ok else 'FAILED'}\t{name}\tours {o[0]:.6g}\treference {r[0]:.6g}\tlargest gap {gap:.3g}\t(n={o.size}, tolerance {tol})")


# 1. the paper's industry lists, read from the PDF, against the codes typed in test/a1_codes.csv
a1, a2 = P.paper_industries(os.path.join(fake, S.FILES["paper"]))
t1 = pd.read_csv(os.path.join(here, "a1_codes.csv"), dtype=str)
same = [P.expand_codes(n)[0] == m.split(";") for n, m in zip(a1.naics, t1.members)]
check("A.1: 47 industries, NAICS members as typed", [len(a1), sum(same)], [47, 47], 0)
t2 = pd.read_csv(os.path.join(here, "a2_codes.csv"), dtype=str)
same2 = [P.naics_prefixes(n)[0] == p.split(";") for n, p in zip(a2.naics, t2.prefixes)]
check("A.2: 27 groups, NAICS prefixes as typed", [len(a2), sum(same2)], [27, 27], 0)

# 2. industry adoption
us = pd.read_csv(os.path.join(out, "industry_us.tsv"), sep="\t")
tu = pd.read_csv(os.path.join(fake, "truth_us_adoption.tsv"), sep="\t")
m = us.merge(tu, on="ind", suffixes=("", "_truth"))
check("US adoption by ABS industry (average of five rates)", m.adoption_us, m.adoption_us_truth, 1e-9)
eu = pd.read_csv(os.path.join(out, "industry_eu.tsv"), sep="\t")
es = pd.read_csv(os.path.join(fake, S.FILES["eurostat"]), dtype=str)
es = es[(es.indic_is == "E_AI_TANY") & (es.geo == "EU27_2020") & (es.size_emp == "GE10") & (es.unit == "PC_ENT")]
ref = t2.eurostat_code.map(dict(zip(es.nace_r2, es.OBS_VALUE.astype(float))))
check("EU adoption by group (Eurostat 2021, real file)", eu.adoption_eu, ref, 1e-12)

# 3. commuting zone table against the separate computation
cz = pd.read_csv(os.path.join(out, "cz_table.tsv"), sep="\t")
tr = pd.read_csv(os.path.join(fake, "truth.tsv"), sep="\t")
mm = tr.merge(cz, on="czone", how="left", suffixes=("_truth", ""))
check("commuting zones in the table", [len(cz)], [len(tr)], 0)
for col in ["us_exposure", "eu_exposure", "ep_2010", "ep_2021"]:
    check(f"{col} by commuting zone", mm[col].fillna(-999), mm[col + "_truth"], 1e-8)

# 3b. regression weight, controls and state of each zone, against test/zone_columns_ref.py (code written apart, by the second check)
sys.path.insert(0, here)
import zone_columns_ref  # noqa: E402
zr = zone_columns_ref.reference(fake)
cz_i = cz.set_index("czone")
for col in ["pop2010", "state"] + S.CONTROLS:
    a_, b_ = cz_i[col].reindex(zr.index), zr[col]
    check(f"{col} by commuting zone (separate code)", a_.fillna(-999), b_, 1e-6 * max(1.0, float(np.abs(b_).max())))

# 4. the 2SLS function
rng = np.random.default_rng(7)
n = 722
w = rng.uniform(1, 50, n)
cl = rng.integers(0, 49, n)
z = rng.normal(size=n)
Wm = np.column_stack([np.ones(n), rng.normal(size=(n, 3))])
x = 0.8 * z + Wm[:, 1] + rng.normal(size=n)
y = -2 * x + Wm[:, 2] + rng.normal(size=n) + 0.5 * (x - 0.8 * z)
r = P.tsls(y, x, z, Wm, w, cl)
sw = np.sqrt(w)
Zs, Xs = np.column_stack([z, Wm]) * sw[:, None], np.column_stack([x, Wm]) * sw[:, None]
xhat = Zs @ np.linalg.lstsq(Zs, Xs[:, 0], rcond=None)[0]
b2 = np.linalg.lstsq(np.column_stack([xhat, Wm * sw[:, None]]), y * sw, rcond=None)[0][0]
check("2SLS coefficient against weighted two-step OLS", [r["beta"]], [b2], 1e-9)
import statsmodels.api as sm  # noqa: E402
ols = sm.WLS(y, np.column_stack([x, Wm]), weights=w).fit(cov_type="cluster", cov_kwds={"groups": cl})
r_ols = P.tsls(y, x, x, Wm, w, cl)  # instrument = regressor: 2SLS is weighted OLS
check("clustered SE against statsmodels WLS (instrument = regressor)", [r_ols["se"]], [ols.bse[0]], 1e-9)
fs = sm.WLS(x, np.column_stack([z, Wm]), weights=w).fit(cov_type="cluster", cov_kwds={"groups": cl})
check("first-stage F against statsmodels WLS clustered t squared", [r["fs_F"]], [fs.tvalues[0] ** 2], 1e-6)
# recovery of the planted effect at the commuting zone level (no sampling noise of persons)
div = pd.read_csv(os.path.join(fake, S.FILES["divisions"]))
pop = cz.set_index("czone").pop2010.reindex(tr.czone).values
rr = P.tsls(tr.planted_change_pp.values, tr.us_exposure.values, tr.eu_exposure.values, np.ones((len(tr), 1)), pop,
            cz.set_index("czone").state.reindex(tr.czone).values)
check(f"planted effect -7.5 recovered from the made-up zones (within 2 SE = {2 * rr['se']:.3f})", [rr["beta"]], [-7.5], 2 * rr["se"])

# 5. the gate
res = open(os.path.join(out, "result.txt")).read()
check("N in the regression equals 722", [int(res.split("regression: ")[1].split(" ")[0])], [722], 0)

txt = "\n".join(lines) + f"\n{len(lines) - failed} of {len(lines)} checks passed\n"
print(txt, end="")
if checks_file:
    open(checks_file, "w").write(txt)
sys.exit(1 if failed else 0)
