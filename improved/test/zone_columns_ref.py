"""Reference values of the commuting zone columns that the generator's truth file does not hold: the regression weight
(2010 population), the 15 controls and the state of each zone. Written apart from code/pipeline.py, by the second check,
from the paper and log/frozen.txt. Used by test/run_tests.py.
"""
import zipfile

import numpy as np
import pandas as pd

MIDPOINT = {"A": (0, 19), "B": (20, 99), "C": (100, 249), "E": (250, 499), "F": (500, 999), "G": (1000, 2499), "H": (2500, 4999),
            "I": (5000, 9999), "J": (10000, 24999), "K": (25000, 49999), "L": (50000, 99999), "M": (100000, 100000)}
ARMED = [13, 14, 15]


def _cbp2010(root):
    z = zipfile.ZipFile(f"{root}/cbp/cbp10co.zip")
    d = pd.read_csv(z.open(z.namelist()[0]), dtype=str)
    e = pd.to_numeric(d.emp, errors="coerce").fillna(0).astype(float)
    f = d.empflag.fillna("").str.strip()
    e[f != ""] = f[f != ""].map(lambda k: sum(MIDPOINT[k]) / 2)
    d["e"] = e
    d["cty"] = d.fipstate.astype(int) * 1000 + d.fipscty.astype(int)
    cw = pd.read_stata(f"{root}/crosswalks/cw_cty_czone.dta")
    d["cz"] = d.cty.map(dict(zip(cw.cty_fips.astype(int), cw.czone.astype(int))))
    d["code"] = d.naics.str.strip("-/")
    return d


def reference(root):
    c = _cbp2010(root)
    tot = c[c.naics == "------"]
    L = tot.groupby("cz").e.sum()
    out = pd.DataFrame(index=L.index)
    big = tot.sort_values("e", ascending=False).groupby("cz").head(1)
    out["state"] = big.set_index("cz").cty // 1000
    for f, name in [("robots_shock.csv", "robot_exposure"), ("imports_shock.csv", "import_exposure")]:
        s = pd.read_csv(f"{root}/shocks/{f}", dtype={"naics": str})
        part = c.merge(s, left_on="code", right_on="naics")
        out[name] = (part.e * part.shock).groupby(part.cz).sum().reindex(L.index, fill_value=0) / L

    a = pd.read_csv(f"{root}/acs/usa_extract.csv.gz")
    a = a[(a.YEAR == 2010) & ~a.EMPSTATD.isin(ARMED)]
    cw = pd.read_stata(f"{root}/crosswalks/cw_puma2000_czone.dta")
    a = a.merge(cw, left_on=a.STATEFIP * 10000 + a.PUMA, right_on="puma2000")
    a["w"] = a.PERWT * a.afactor

    def sh(df, cond):
        return (df.w * cond).groupby(df.czone).sum() / df.w.groupby(df.czone).sum()
    pop = a.w.groupby(a.czone).sum()
    out["pop2010"] = pop
    out["log_pop"] = np.log(pop)
    for name, cond in [("sh_female", a.SEX == 2), ("sh_over65", a.AGE > 65), ("sh_white", a.RACE == 1), ("sh_black", a.RACE == 2),
                       ("sh_aian", a.RACE == 3), ("sh_asian", a.RACE.isin([4, 5, 6])), ("sh_foreign", a.BPL >= 150)]:
        out[name] = sh(a, cond)
    w = a[a.AGE.between(16, 65) & (a.EMPSTAT == 1)].copy()
    out["sh_college"] = sh(w, w.EDUC.isin([10, 11]))
    out["sh_manuf"] = sh(w, w.IND1990.between(100, 392))
    out["sh_light_manuf"] = sh(w, w.IND1990.between(132, 152) | w.IND1990.between(160, 172) | w.IND1990.between(220, 222))
    occ = pd.read_stata(f"{root}/crosswalks/occ1990_occ1990dd.dta")
    sc = pd.read_csv(f"{root}/crosswalks/occ1990dd_scores.csv").set_index("occ1990dd")
    w["dd"] = w.OCC1990.map(dict(zip(occ.occ, occ.occ1990dd)))
    for col, name in [("routine_score", "sh_routine"), ("offshore", "sh_offshore")]:
        s = w.dd.map(sc[col])
        k = s.notna()
        by = w.w[k].groupby(s[k]).sum().sort_index()
        cut = by.index[np.searchsorted(by.cumsum().values / by.sum(), 0.66)]  # employment-weighted 66th percentile
        out[name] = sh(w[k], s[k] > cut)
    return out
