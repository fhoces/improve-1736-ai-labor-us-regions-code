"""Steps from the public and licensed inputs to Table 1, column (1) of Huang (2024), IMF WP/24/199.

Written by the census project from the paper alone. The authors published no code.
"""
import io
import re
import zipfile

import numpy as np
import pandas as pd

import settings as S


# ------------------------------------------------------------------ reading helpers
def read_table(path, **kw):
    """Read .dta, .csv, .csv.gz, .txt, or a .zip holding one text file."""
    p = str(path)
    if p.endswith(".dta"):
        return pd.read_stata(p, convert_categoricals=False)
    if p.endswith(".zip"):
        with zipfile.ZipFile(p) as z:
            name = [n for n in z.namelist() if not n.endswith("/")][0]
            return pd.read_csv(io.BytesIO(z.read(name)), **kw)
    return pd.read_csv(p, **kw)


def expand_codes(text):
    """'311-312' -> ['311','312']; '334, 339' -> ['334','339']; '325 (ex. 3254)' -> (['325'], ['3254'])."""
    excl = re.findall(r"\(ex\.\s*(\d+)\)", text)
    text = re.sub(r"\(ex\.\s*\d+\)", "", text)
    out = []
    for part in [t.strip() for t in text.split(",") if t.strip()]:
        if "-" in part:
            a, b = part.split("-")
            out += [str(k) for k in range(int(a), int(b) + 1)]
        else:
            out.append(part)
    return out, excl


# ------------------------------------------------------------------ step 1: the paper's industry lists
def paper_industries(pdf_path):
    """Appendix A.1 (47 ABS industries) and A.2 (27 NAICS to NACE groups), read from the PDF."""
    import pypdf
    reader = pypdf.PdfReader(pdf_path)
    text = "\n".join(reader.pages[i].extract_text() for i in range(len(reader.pages)))
    a1_txt = text.split("A.1 Industry Classification in the ABS")[1].split("A.2 Crosswalk")[0]
    a2_txt = text.split("A.2 Crosswalk of NAICS and NACE Rev. 2")[1].split("\nB Heterogeneous")[0]
    a1 = []
    for line in a1_txt.splitlines():
        m = re.match(r"^(\d{1,2}) (.+?) (\d{2,4}(?:-\d{2,4})?)$", line.strip())
        if m:
            a1.append({"ind": int(m.group(1)), "label": m.group(2), "naics": m.group(3)})
    a1 = pd.DataFrame(a1).drop_duplicates("ind")
    # A.2: rows start with a number; a label may run over several lines
    a2, cur = [], None
    for line in a2_txt.splitlines():
        line = line.strip()
        m = re.match(r"^(\d{1,2}) (.+?) ((?:\d{2,4}(?:-\d{2,4})?(?: \(ex\. \d+\))?(?:, )?)+) ([A-N]\S*(?:, [A-N]\S*)?)$", line)
        if m and int(m.group(1)) == (len(a2) + 1):
            cur = {"grp": int(m.group(1)), "label": m.group(2), "naics": m.group(3).strip(), "nace": m.group(4)}
            a2.append(cur)
    a2 = pd.DataFrame(a2)
    if len(a1) != 47 or len(a2) != 27:
        raise SystemExit(f"STOP: Appendix A read {len(a1)} ABS industries and {len(a2)} EU groups; the paper prints 47 and 27.")
    for k, v in S.TEXTILE_A2_OVERRIDE.items():
        a2.loc[a2.naics == k, "naics"] = v
    return a1, a2


def naics_prefixes(code_text):
    """Printed code text -> (prefixes to include, prefixes to exclude), sectors spelled out."""
    inc, exc = expand_codes(code_text)
    full = []
    for c in inc:
        full += S.NAICS_SECTOR_SPANS.get(c, [c])
    return full, exc


def match_naics(code, inc, exc):
    """Does a NAICS code (any length, digits only) belong to a group given by prefixes?"""
    return any(code.startswith(p) for p in inc) and not any(code.startswith(p) for p in exc)


# ------------------------------------------------------------------ step 2: industry adoption
def us_adoption(abs_path, a1):
    """Percent of firms using each of the five AI technologies, averaged, for the 47 ABS industries."""
    d = read_table(abs_path, sep="|", dtype=str)
    d.columns = [c.lstrip("#") for c in d.columns]
    for col, val in S.ABS_TOTAL_FILTERS.items():
        if col in d.columns:
            d = d[d[col] == val]
    d = d[d["QDESC_LABEL"] == "TECHUSE"]
    d["FIRMS"] = pd.to_numeric(d["FIRMPDEMP"], errors="coerce")
    d["code"] = d["NAICS2017"].str.split("-").str[0]  # "44-45" -> "44"
    rows = []
    for _, r in a1.iterrows():
        members, _ = expand_codes(r.naics)
        sub = d[d["code"].isin(members)]
        found = set(sub["code"])
        if set(members) - found:
            raise SystemExit(f"STOP: ABS has no rows for NAICS {sorted(set(members) - found)} (industry {r.ind}).")
        den = sub.loc[sub.BUSCHAR == S.ABS_DENOMINATOR, "FIRMS"].sum()
        rates = {t: 100 * sub.loc[sub.BUSCHAR == b, "FIRMS"].sum() / den for t, b in S.ABS_TECHNOLOGIES.items()}
        agg = np.mean(list(rates.values())) if S.ABS_AVERAGE == "mean" else np.sum(list(rates.values()))
        rows.append({"ind": r.ind, "naics": r.naics, "label": r.label, **rates, "adoption_us": agg})
    out = pd.DataFrame(rows)
    out["shift_us"] = out["adoption_us"] - S.ADOPTION_2010
    return out


def eu_adoption(eurostat_path, a2):
    d = pd.read_csv(eurostat_path, dtype=str)
    d = d[(d.indic_is == S.EU_INDICATOR) & (d.geo == S.EU_GEO) & (d.size_emp == S.EU_SIZE) & (d.unit == S.EU_UNIT)]
    val = dict(zip(d.nace_r2, pd.to_numeric(d.OBS_VALUE, errors="coerce")))
    rows = []
    for _, r in a2.iterrows():
        code = S.EU_CODE_FIX.get(r.nace, r.nace)
        if code not in val and re.match(r"^[A-Z]\d\d-[A-Z]\d\d$", code):
            code = code.replace("-", "_")
        if code not in val:
            raise SystemExit(f"STOP: Eurostat has no value for {r.nace} (group {r.grp}).")
        rows.append({"grp": r.grp, "naics": r.naics, "nace": r.nace, "eurostat_code": code, "adoption_eu": val[code]})
    out = pd.DataFrame(rows)
    out["shift_eu"] = out["adoption_eu"] - S.ADOPTION_2010
    return out


# ------------------------------------------------------------------ step 3: county employment by industry, to commuting zones
def county_fips(state, county):
    state, county = state.astype(int), county.astype(int)
    return state * 1000 + county if S.COUNTY_KEY == "state*1000+county" else state * 100 + county


def read_cbp(path, code_col):
    d = read_table(path, dtype=str)
    d.columns = [c.lower() for c in d.columns]
    d["fips"] = county_fips(d.fipstate, d.fipscty)
    d["code"] = d[code_col].str.replace(r"[-/\\]", "", regex=True)
    emp = pd.to_numeric(d["emp"], errors="coerce").fillna(0)
    flag = d.get("empflag", pd.Series("", index=d.index)).fillna("").str.strip()
    mid = flag.map({k: (a + b) / 2 for k, (a, b) in S.CBP_FLAG_RANGES.items()})
    d["emp"] = np.where(mid.notna(), mid, emp)
    return d[["fips", "code", "emp"]]


def to_cz(df, cw_county):
    cw = read_table(cw_county)
    cw = cw.rename(columns={"cty_fips": "fips"})[["fips", "czone"]]
    m = df.merge(cw, on="fips", how="left")
    lost = m.loc[m.czone.isna(), "emp"].sum() / max(m["emp"].sum(), 1)
    if lost > 0.01:
        raise SystemExit(f"STOP: {lost:.1%} of county employment has no commuting zone; check the county key.")
    return m.dropna(subset=["czone"]).assign(czone=lambda x: x.czone.astype(int))


def us_exposure(cbp2010_path, cw_county, a1, us):
    """Equation 2: sum over the 47 ABS industries of the 2010 local employment share times the US shift."""
    d = to_cz(read_cbp(cbp2010_path, "naics"), cw_county)
    total = d[d.code == ""].groupby("czone")["emp"].sum()
    parts = []
    for _, r in a1.iterrows():
        members, _ = expand_codes(r.naics)
        sub = d[d.code.isin(members)]  # rows at the printed level: sectors "44", subsectors "311", groups "5415"
        parts.append(sub.groupby("czone")["emp"].sum().rename(r.ind))
    emp = pd.concat(parts, axis=1).fillna(0)
    den = total.reindex(emp.index) if S.SHARE_DENOMINATOR == "total" else emp.sum(axis=1)
    shares = emp.div(den, axis=0)
    shift = us.set_index("ind")["shift_us"]
    return (shares[shift.index] * shift).sum(axis=1).rename("us_exposure"), total.rename("emp_cbp2010"), d


def eu_exposure(cbp1990_path, bridge_path, cw_county, a2, eu):
    """Equation 3: sum over the 27 EU groups of the 1990 local employment share times the EU shift.
    1990 CBP is coded in SIC: employment is spread to NAICS by the bridge weights."""
    d = to_cz(read_cbp(cbp1990_path, "sic"), cw_county)
    total = d[d.code == ""].groupby("czone")["emp"].sum()
    det = d[d.code.str.fullmatch(r"\d{4}")]  # four-digit SIC rows
    br = pd.read_csv(bridge_path, dtype={"sic": str, "naics": str})
    br["weight"] = br["weight"].astype(float)
    m = det.merge(br, left_on="code", right_on="sic", how="inner")
    m["emp_naics"] = m["emp"] * m["weight"]
    parts = []
    for _, r in a2.iterrows():
        inc, exc = naics_prefixes(r.naics)
        sel = m["naics"].map(lambda c: match_naics(c, inc, exc))
        parts.append(m[sel].groupby("czone")["emp_naics"].sum().rename(r.grp))
    emp = pd.concat(parts, axis=1).reindex(total.index).fillna(0)
    den = total if S.SHARE_DENOMINATOR == "total" else emp.sum(axis=1)
    shares = emp.div(den, axis=0)
    shift = eu.set_index("grp")["shift_eu"]
    return (shares[shift.index] * shift).sum(axis=1).rename("eu_exposure")


def bartik_controls(cbp2010_long, shock_path, name):
    """Robot or import exposure: 2010 local employment shares times an industry shock, by NAICS group of the shock file."""
    sh = pd.read_csv(shock_path, dtype={"naics": str})
    total = cbp2010_long[cbp2010_long.code == ""].groupby("czone")["emp"].sum()
    out = pd.Series(0.0, index=total.index)
    for _, r in sh.iterrows():
        emp = cbp2010_long[cbp2010_long.code == r.naics].groupby("czone")["emp"].sum().reindex(total.index).fillna(0)
        out += emp / total * float(r.shock)
    return out.rename(name)


# ------------------------------------------------------------------ step 4: ACS outcome and controls
def in_ranges(x, ranges):
    return np.logical_or.reduce([(x >= a) & (x <= b) for a, b in ranges])


def acs_cz(acs_path, cw_by_year, cw_occ, occ_scores):
    use = ["YEAR", "PERWT", "STATEFIP", "PUMA", "AGE", "SEX", "RACE", "BPL", "EDUC", "EMPSTAT", "EMPSTATD", "IND1990", "OCC1990"]
    a = pd.read_csv(acs_path, usecols=use)
    out = {}
    for tag, year in S.YEARS.items():
        p = a[a.YEAR == year].copy()
        if p.empty:
            raise SystemExit(f"STOP: no ACS persons for {year}.")
        cw = read_table(cw_by_year[tag])
        key = [c for c in cw.columns if c.startswith("puma")][0]
        p[key] = p.STATEFIP * 10000 + p.PUMA
        lost = ~p[key].isin(cw[key])
        if lost.any():
            raise SystemExit(f"STOP: {lost.sum()} ACS persons of {year} have a PUMA that is not in the crosswalk; check the PUMA key.")
        p = p.merge(cw[[key, "czone", "afactor"]], on=key, how="inner")
        p["w"] = (p.PERWT if S.USE_PERSON_WEIGHTS else 1.0) * p.afactor
        if S.DROP_MILITARY:
            p = p[~p.EMPSTATD.isin(S.MILITARY_EMPSTATD)]
        wa = p[(p.AGE >= S.AGE_MIN) & (p.AGE <= S.AGE_MAX)]
        g = wa.groupby("czone")
        ep = 100 * g.apply(lambda x: (x.w * (x.EMPSTAT == 1)).sum() / x.w.sum(), include_groups=False)
        out[f"ep_{year}"] = ep
        if tag == "start":
            out["pop2010"] = p.groupby("czone")["w"].sum()
            out.update(initial_controls(p, wa, cw_occ, occ_scores))
    return pd.DataFrame(out)


def initial_controls(p, wa, cw_occ, occ_scores):
    def share(df, cond):
        df = df.assign(c=cond.astype(float))
        return df.groupby("czone").apply(lambda x: (x.w * x.c).sum() / x.w.sum(), include_groups=False)
    emp = wa[wa.EMPSTAT == 1].copy()
    occ = read_table(cw_occ)[["occ", "occ1990dd"]].rename(columns={"occ": "OCC1990"})
    sc = pd.read_csv(occ_scores)
    emp = emp.merge(occ, on="OCC1990", how="left").merge(sc, on="occ1990dd", how="left")
    flags = {}
    for col, name in [(S.ROUTINE_SCORE_COL, "sh_routine"), (S.OFFSHORE_SCORE_COL, "sh_offshore")]:
        v = emp[col]
        ok = v.notna()
        if S.PCTILE_WEIGHTS == "employment2010":
            order = np.argsort(v[ok].values)
            cw = np.cumsum(emp.w[ok].values[order]) / emp.w[ok].sum()
            cut = v[ok].values[order][np.searchsorted(cw, S.ROUTINE_PCTILE / 100)]
        else:
            cut = np.percentile(sc[col].dropna(), S.ROUTINE_PCTILE)
        flags[name] = share(emp[ok], v[ok] > cut)
    return {
        "log_pop": np.log(p.groupby("czone")["w"].sum()),
        "sh_female": share(p, p.SEX == 2),
        "sh_over65": share(p, p.AGE > 65),
        "sh_white": share(p, p.RACE == 1),
        "sh_black": share(p, p.RACE == 2),
        "sh_aian": share(p, p.RACE == 3),
        "sh_asian": share(p, p.RACE.isin([4, 5, 6])),
        "sh_foreign": share(p, p.BPL >= S.FOREIGN_BORN_BPL_MIN),
        "sh_college": share(emp, emp.EDUC >= S.COLLEGE_EDUC_MIN),
        "sh_manuf": share(emp, in_ranges(emp.IND1990, S.MANUF_IND1990)),
        "sh_light_manuf": share(emp, in_ranges(emp.IND1990, S.LIGHT_MANUF_IND1990)),
        **flags,
    }


def cz_state(cbp2010_long):
    tot = cbp2010_long[cbp2010_long.code == ""].copy()
    tot["state"] = tot.fips // 1000
    top = tot.sort_values("emp", ascending=False).drop_duplicates("czone")
    return top.set_index("czone")["state"].rename("state")


# ------------------------------------------------------------------ step 5: 2SLS (equations 4 and 5)
def tsls(y, x_endog, z_excl, W, w, cluster):
    """Weighted 2SLS, one endogenous regressor and one instrument; clustered standard errors as Stata's ivregress
    with vce(cluster): small-sample factor G/(G-1) * (N-1)/(N-K). Returns a dict."""
    n = len(y)
    sw = np.sqrt(w) if S.REGRESSION_WEIGHTS else np.ones(n)
    X = np.column_stack([x_endog, W]) * sw[:, None]
    Z = np.column_stack([z_excl, W]) * sw[:, None]
    Y = y * sw
    Xh = Z @ np.linalg.lstsq(Z, X, rcond=None)[0]
    b = np.linalg.lstsq(Xh, Y, rcond=None)[0]
    u = Y - X @ b
    k = X.shape[1]
    bread = np.linalg.inv(Xh.T @ Xh)
    groups = pd.unique(cluster)
    meat = np.zeros((k, k))
    for g in groups:
        idx = cluster == g
        s = Xh[idx].T @ u[idx]
        meat += np.outer(s, s)
    G = len(groups)
    c = G / (G - 1) * (n - 1) / (n - k)
    V = c * bread @ meat @ bread
    # first stage, same weights and clusters
    fb = np.linalg.lstsq(Z, X[:, 0], rcond=None)[0]
    fu = X[:, 0] - Z @ fb
    fbread = np.linalg.inv(Z.T @ Z)
    fmeat = np.zeros((k, k))
    for g in groups:
        idx = cluster == g
        s = Z[idx].T @ fu[idx]
        fmeat += np.outer(s, s)
    fV = c * fbread @ fmeat @ fbread
    ybar = np.sum(Y * sw) / np.sum(sw * sw)
    r2 = 1 - np.sum(u ** 2) / np.sum((Y - ybar * sw) ** 2)
    return {"beta": b[0], "se": np.sqrt(V[0, 0]), "n": n, "clusters": G, "r2": r2,
            "fs_coef": fb[0], "fs_se": np.sqrt(fV[0, 0]), "fs_F": (fb[0] / np.sqrt(fV[0, 0])) ** 2}


def regression_frame(df, divisions):
    """Census division fixed effects (one left out) and the controls; drops commuting zones with a missing value."""
    df = df.merge(divisions, on="state", how="left")
    if df.division.isna().any():
        raise SystemExit("STOP: a state has no census division.")
    dummies = pd.get_dummies(df.division, prefix="div", drop_first=True).astype(float)
    W = pd.concat([df[S.CONTROLS], dummies], axis=1)
    W.insert(0, "const", 1.0)
    keep = W.notna().all(axis=1) & df[["d_ep", "us_exposure", "eu_exposure", "pop2010"]].notna().all(axis=1)
    return df[keep], W[keep]
