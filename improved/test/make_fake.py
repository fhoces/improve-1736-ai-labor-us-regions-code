"""Write a made-up inputs folder in the layout of the real files, and a truth file computed here by separate code.

usage: python3 test/make_fake.py <real inputs folder> <fake inputs folder> [seed]
The real inputs folder gives the two public files used as they are: the paper's PDF and the Eurostat table.
Everything else is invented: ABS, CBP, crosswalks, ACS persons, shocks. Made-up data never count for a level.
"""
import os
import shutil
import sys
import zipfile

import numpy as np
import pandas as pd

real, fake = sys.argv[1], sys.argv[2]
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1736
rng = np.random.default_rng(seed)
for sub in ["paper", "eurostat", "abs", "cbp", "crosswalks", "acs", "shocks"]:
    os.makedirs(os.path.join(fake, sub), exist_ok=True)
shutil.copy(os.path.join(real, "paper/wpiea2024199-print-pdf.pdf"), os.path.join(fake, "paper/"))
shutil.copy(os.path.join(real, "eurostat/isoc_eb_ain2_2021.csv"), os.path.join(fake, "eurostat/"))
shutil.copy(os.path.join(real, "census_divisions.csv"), os.path.join(fake, "census_divisions.csv"))
div = pd.read_csv(os.path.join(real, "census_divisions.csv"))
states = [s for s in div.state if s not in (2, 15)]  # the 722 commuting zones cover the lower 48 and DC

# ---------------------------------------------------------------- geography
N_CZ = 722
cz_ids = np.sort(rng.choice(np.arange(100, 40000), N_CZ, replace=False))
cz_state = dict(zip(cz_ids, rng.choice(states, N_CZ)))
counties, cty_cz = [], {}
used = set()
for cz in cz_ids:
    for _ in range(rng.integers(1, 8)):
        st = cz_state[cz] if rng.random() > 0.05 else rng.choice(states)  # a few counties across a state line
        while True:
            c = int(st) * 1000 + int(rng.integers(1, 200)) * 2 - 1
            if c not in used:
                break
        used.add(c)
        counties.append(c)
        cty_cz[c] = cz
pd.DataFrame({"cty_fips": counties, "czone": [cty_cz[c] for c in counties]}).to_stata(
    os.path.join(fake, "crosswalks/cw_cty_czone.dta"), write_index=False)

# ---------------------------------------------------------------- industries (codes at the levels CBP prints)
sectors2 = ["11", "21", "22", "23", "42", "44", "48", "52", "53", "55", "56", "61", "71", "72", "81"]
manuf3 = ["311", "312", "313", "314", "315", "316", "321", "322", "323", "324", "325", "326", "327",
          "331", "332", "333", "334", "335", "336", "337", "339"]
info3 = ["511", "512", "515", "517", "518", "519"]
prof4 = [f"54{k}" for k in range(11, 20)]
health3 = ["621", "622", "623", "624"]
detail = sectors2 + manuf3 + info3 + prof4 + health3
size_cz = {cz: float(rng.lognormal(10, 1.2)) for cz in cz_ids}
cz_tilt = {cz: rng.dirichlet(np.ones(len(detail)) * 0.12) for cz in cz_ids}


def cbp_label(code, sic=False):
    if sic:
        return code
    return code + "-" * (6 - len(code)) if len(code) == 2 else code + "/" * (6 - len(code))


flags = {"A": 9.5, "B": 59.5, "C": 174.5, "E": 374.5, "F": 749.5}


def flag_for(e):
    for k, (a, b) in {"A": (0, 19), "B": (20, 99), "C": (100, 249), "E": (250, 499), "F": (500, 999)}.items():
        if a <= e <= b:
            return k
    return None


rows10, truth_emp10 = [], {}
for c in counties:
    cz = cty_cz[c]
    emp = rng.multinomial(int(size_cz[cz] * rng.uniform(0.2, 1.0)) + 50, cz_tilt[cz] * 0.7 + rng.dirichlet(np.ones(len(detail))) * 0.3)
    e = dict(zip(detail, emp))
    pub = {}
    for code in detail:
        v = int(e[code])
        f = flag_for(v) if (rng.random() < 0.08 and v < 1000) else None
        pub[code] = (f, v)
    sec = {"31": manuf3, "51": info3, "54": prof4, "62": health3}
    for s, members in sec.items():
        pub[s] = (None, int(sum(e[m] for m in members)))
    unclassified = int(rng.integers(0, 30))
    total = int(sum(e.values())) + unclassified
    st, ct = c // 1000, c % 1000
    rows10.append((st, ct, "------", "", total))
    rows10.append((st, ct, "99----", "", unclassified))
    for code, (f, v) in pub.items():
        rows10.append((st, ct, cbp_label(code), f or "", 0 if f else v))
    truth_emp10[c] = {"total": total, **{k: (flags[f] if f else v) for k, (f, v) in pub.items()}}
cbp10 = pd.DataFrame(rows10, columns=["fipstate", "fipscty", "naics", "empflag", "emp"])
cbp10["fipstate"] = cbp10.fipstate.map(lambda x: f"{x:02d}")
cbp10["fipscty"] = cbp10.fipscty.map(lambda x: f"{x:03d}")
cbp10.insert(4, "emp_nf", np.where(cbp10.empflag != "", "D", "G"))
cbp10["qp1"] = (cbp10.emp * 9).astype(int)
cbp10["ap"] = (cbp10.emp * 40).astype(int)
cbp10["est"] = (cbp10.emp // 12 + 1).astype(int)
with zipfile.ZipFile(os.path.join(fake, "cbp/cbp10co.zip"), "w") as z:
    z.writestr("cbp10co.txt", cbp10.to_csv(index=False))

# ---------------------------------------------------------------- 1990 CBP in SIC, and a SIC to NAICS bridge
naics6 = []
for code in detail:
    for k in range(2):
        naics6.append(code + "".join(str(rng.integers(1, 9)) for _ in range(6 - len(code))))
naics6 += ["325411", "325412", "325199"]  # pharmaceuticals and other chemicals, for the "325 (ex. 3254)" rule
sics = [f"{k:04d}" for k in rng.choice(np.arange(100, 9999), 70, replace=False)]
bridge = []
for s in sics:
    k = int(rng.integers(1, 4))
    tgt = rng.choice(naics6, k, replace=False)
    w = rng.dirichlet(np.ones(k))
    bridge += [(s, t, round(float(x), 6)) for t, x in zip(tgt, w)]
bridge = pd.DataFrame(bridge, columns=["sic", "naics", "weight"])
bridge["weight"] = bridge.groupby("sic")["weight"].transform(lambda x: x / x.sum())
bridge.to_csv(os.path.join(fake, "crosswalks/sic87_naics_bridge.csv"), index=False)
sic_links = {s_: [(next(i for i, d in enumerate(detail) if n_.startswith(d)), w_)
                  for n_, w_ in zip(g.naics, g.weight)] for s_, g in bridge.groupby("sic")}
rows90, truth_emp90 = [], {}
for c in counties:
    cz = cty_cz[c]
    p = np.array([sum(w_ * cz_tilt[cz][j] for j, w_ in sic_links[s_]) for s_ in sics]) + 0.002
    p = 0.7 * p / p.sum() + 0.3 * rng.dirichlet(np.ones(len(sics)))
    emp = rng.multinomial(int(size_cz[cz] * rng.uniform(0.15, 0.9)) + 40, p)
    st, ct = c // 1000, c % 1000
    tot = int(emp.sum()) + int(rng.integers(0, 20))
    rows90.append((st, ct, "----", "", tot))
    t = {"total": tot}
    for s, v in zip(sics, emp):
        v = int(v)
        f = flag_for(v) if (rng.random() < 0.08 and v < 1000) else None
        rows90.append((st, ct, s, f or "", 0 if f else v))
        t[s] = flags[f] if f else v
        rows90.append((st, ct, s[:2] + "--", "", v))  # two-digit rows, to be ignored
    truth_emp90[c] = t
cbp90 = pd.DataFrame(rows90, columns=["FIPSTATE", "FIPSCTY", "SIC", "EMPFLAG", "EMP"]).drop_duplicates(["FIPSTATE", "FIPSCTY", "SIC"])
cbp90["FIPSTATE"] = cbp90.FIPSTATE.map(lambda x: f"{x:02d}")
cbp90["FIPSCTY"] = cbp90.FIPSCTY.map(lambda x: f"{x:03d}")
cbp90["EST"] = (cbp90.EMP // 10 + 1).astype(int)
with zipfile.ZipFile(os.path.join(fake, "cbp/cbp90co.zip"), "w") as z:
    z.writestr("cbp90co.txt", cbp90.to_csv(index=False))

a1 = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "a1_codes.csv"), dtype=str)  # printed codes, typed for the test only
a2 = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "a2_codes.csv"), dtype=str)
es = pd.read_csv(os.path.join(real, "eurostat/isoc_eb_ain2_2021.csv"), dtype=str)
es = es[(es.indic_is == "E_AI_TANY") & (es.geo == "EU27_2020") & (es.size_emp == "GE10") & (es.unit == "PC_ENT")]
es_val = dict(zip(es.nace_r2, es.OBS_VALUE.astype(float)))
eu_val = {g: es_val[c] for g, c in zip(a2.grp, a2.eurostat_code)}

# ---------------------------------------------------------------- ABS by industry, in the layout of AB2000MCB02
hdr = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "abs_header.txt")).read().strip().split("|")
techs = {"E03B01": "AGV or AGV systems: In use", "E03C01": "Machine learning: In use", "E03D01": "Machine vision: In use",
         "E03E01": "Natural language processing: In use", "E03I01": "Voice recognition software: In use",
         "E03G01": "Robotics: In use", "E03C02": "Machine learning: In testing, but not in use", "E03CTR": "Machine learning: Total reporting"}
abs_codes = (["11", "21", "22", "23", "31-33", "42", "44-45", "48-49", "51", "52", "53", "54", "55", "56", "61", "62", "71", "72", "81"]
             + manuf3 + info3 + prof4 + health3)


def eu_of(code):
    c = code.split("-")[0]
    for _, r in a2.iterrows():
        if any(c.startswith(q) or q.startswith(c) for q in r.prefixes.split(";")):
            return eu_val[r.grp]
    return None


level = [(eu_of(c) / 6 + rng.normal(0, 0.4)) if eu_of(c) else rng.uniform(0.2, 3.0) for c in abs_codes]
abs_rows, truth_firms = [], {}
for code, lv in zip(abs_codes, level):
    for geo, size in [("0100000US", "001"), ("0100000US", "612"), ("0400000US06", "001")]:
        firms = int(rng.integers(2000, 400000))
        rec = {"A1": firms}
        for b in techs:
            rec[b] = int(firms * min(0.5, max(0.0, rng.normal(lv, 0.4))) / 100)
        if geo == "0100000US" and size == "001":
            truth_firms[code.split("-")[0]] = rec
        for b, n in rec.items():
            r = dict.fromkeys(hdr, "")
            r.update({"#GEO_ID": geo, "GEO_LABEL": "United States", "NAICS2017": code, "SEX": "001", "ETH_GROUP": "001",
                      "RACE_GROUP": "00", "VET_GROUP": "001", "EMPSZFI": size, "QDESC": "B42", "QDESC_LABEL": "TECHUSE",
                      "BUSCHAR": b, "BUSCHAR_LABEL": "All firms" if b == "A1" else techs[b], "YEAR": "2020", "FIRMPDEMP": str(n)})
            abs_rows.append(r)
        r = dict.fromkeys(hdr, "")
        r.update({"#GEO_ID": geo, "NAICS2017": code, "SEX": "001", "ETH_GROUP": "001", "RACE_GROUP": "00", "VET_GROUP": "001",
                  "EMPSZFI": size, "QDESC": "B41", "QDESC_LABEL": "CLOUDSERV", "BUSCHAR": "E03C01", "FIRMPDEMP": "999999"})
        abs_rows.append(r)  # another question with the same BUSCHAR code, to be ignored
with zipfile.ZipFile(os.path.join(fake, "abs/AB2000MCB01.zip"), "w") as z:
    z.writestr("AB2000MCB01.dat", pd.DataFrame(abs_rows, columns=hdr).to_csv(sep="|", index=False))

# ---------------------------------------------------------------- shocks, occupations
pd.DataFrame({"naics": ["311", "336", "333", "334"], "shock": rng.uniform(0.5, 3, 4).round(4)}).to_csv(
    os.path.join(fake, "shocks/robots_shock.csv"), index=False)
pd.DataFrame({"naics": ["313", "315", "334", "337", "339"], "shock": rng.uniform(0.1, 2, 5).round(4)}).to_csv(
    os.path.join(fake, "shocks/imports_shock.csv"), index=False)
occs = np.arange(3, 890, 3)
dd = occs - occs % 9
pd.DataFrame({"occ": occs, "occ1990dd": dd}).to_stata(os.path.join(fake, "crosswalks/occ1990_occ1990dd.dta"), write_index=False)
ud = np.unique(dd)
pd.DataFrame({"occ1990dd": ud, "routine_score": rng.normal(0, 1, len(ud)).round(4),
              "offshore": rng.normal(0, 1, len(ud)).round(4)}).to_csv(os.path.join(fake, "crosswalks/occ1990dd_scores.csv"), index=False)

# ---------------------------------------------------------------- PUMA crosswalks (2000 PUMAs for 2010, 2010 PUMAs for 2021)
def puma_cw(offset):
    rows = []
    for st in states:
        czs = [cz for cz in cz_ids if cz_state[cz] == st]
        k = 100 + offset
        for cz in czs:
            for _ in range(rng.integers(1, 3)):
                if rng.random() < 0.15 and len(czs) > 1:
                    other = rng.choice([o for o in czs if o != cz])
                    a = round(float(rng.uniform(0.3, 0.8)), 4)
                    rows += [(st * 10000 + k, cz, a), (st * 10000 + k, other, round(1 - a, 4))]
                else:
                    rows.append((st * 10000 + k, cz, 1.0))
                k += 100
    return pd.DataFrame(rows, columns=["puma", "czone", "afactor"])


cw00 = puma_cw(0).rename(columns={"puma": "puma2000"})
cw10 = puma_cw(1).rename(columns={"puma": "puma2010"})
cw00.to_stata(os.path.join(fake, "crosswalks/cw_puma2000_czone.dta"), write_index=False)
cw10.to_stata(os.path.join(fake, "crosswalks/cw_puma2010_czone.dta"), write_index=False)

# ---------------------------------------------------------------- truth: exposures, by separate code
techs5 = ["E03B01", "E03C01", "E03D01", "E03E01", "E03I01"]
us_rate = {}
for _, r in a1.iterrows():
    members = r.members.split(";")
    den = sum(truth_firms[m]["A1"] for m in members)
    us_rate[r.ind] = sum(100 * sum(truth_firms[m][b] for m in members) / den for b in techs5) / 5
cz_emp10, cz_emp90 = {}, {}
for c in counties:
    cz = cty_cz[c]
    t = cz_emp10.setdefault(cz, {})
    for k, v in truth_emp10[c].items():
        t[k] = t.get(k, 0) + v
    t = cz_emp90.setdefault(cz, {})
    for k, v in truth_emp90[c].items():
        t[k] = t.get(k, 0) + v
bridge_val = []
for _, br in bridge.iterrows():
    v = 0.0
    for _, r in a2.iterrows():
        if any(br.naics.startswith(p) for p in r.prefixes.split(";")) and not (isinstance(r.exclude, str) and br.naics.startswith(r.exclude)):
            v += eu_val[r.grp]
    bridge_val.append((br.sic, br.weight, v))
truth = {}
for cz in cz_ids:
    e = cz_emp10[cz]
    usx = sum(sum(e.get(m, 0) for m in r.members.split(";")) / e["total"] * us_rate[r.ind] for _, r in a1.iterrows())
    e9 = cz_emp90[cz]
    eux = sum(e9.get(s_, 0) * w_ * v_ for s_, w_, v_ in bridge_val) / e9["total"]
    truth[cz] = {"us_exposure": usx, "eu_exposure": eux}

# ---------------------------------------------------------------- ACS persons, with a planted effect of USExposure
BETA_TRUE = -7.5
ux = np.array([truth[cz]["us_exposure"] for cz in cz_ids])
uxz = (ux - ux.mean()) / ux.std()
ep0 = {cz: float(rng.uniform(0.55, 0.8)) for cz in cz_ids}
change = {cz: (BETA_TRUE * (truth[cz]["us_exposure"] - ux.mean()) + rng.normal(0, 0.3)) / 100 for cz in cz_ids}
mil_rate = {cz: 0.01 + 0.08 * (z > 1) for cz, z in zip(cz_ids, uxz)}  # more soldiers where exposure is high
recs = []
for year, cw, key in [(2010, cw00, "puma2000"), (2021, cw10, "puma2010")]:
    first = cw.drop_duplicates(key)
    for _, pr in first.iterrows():
        cz = int(pr.czone)
        n = int(rng.integers(200, 400))
        st, puma = int(pr[key]) // 10000, int(pr[key]) % 10000
        age = rng.integers(0, 95, n)
        p_emp = ep0[cz] + (change[cz] if year == 2021 else 0)
        emp = rng.random(n) < p_emp
        mil = (rng.random(n) < mil_rate[cz]) & (age >= 18) & (age <= 50)
        wa = (age >= 16)
        empstat = np.where(~wa, 0, np.where(emp | mil, 1, np.where(rng.random(n) < 0.15, 2, 3)))
        empstatd = np.where(empstat == 0, 0, np.where(mil, 14, np.where(empstat == 1, 10, np.where(empstat == 2, 20, 30))))
        perwt = np.where(empstat == 1, rng.integers(20, 200, n), rng.integers(5, 120, n))
        recs.append(pd.DataFrame({
            "YEAR": year, "MULTYEAR": year - rng.integers(0, 5, n), "SAMPLE": year * 100 + 4, "SERIAL": rng.integers(1, 10**7, n),
            "PERNUM": 1, "PERWT": perwt, "STATEFIP": st, "PUMA": puma, "AGE": age, "SEX": rng.integers(1, 3, n),
            "RACE": rng.choice([1, 1, 1, 2, 3, 4, 6, 7, 8], n), "BPL": rng.choice([6, 36, 48, 200, 210, 500], n),
            "EDUC": rng.integers(0, 12, n), "EMPSTAT": empstat, "EMPSTATD": empstatd,
            "IND1990": np.where(empstat == 1, rng.choice(np.arange(10, 900, 3), n), 0),
            "OCC1990": np.where(empstat == 1, rng.choice(occs, n), 999)}))
acs = pd.concat(recs, ignore_index=True)
acs.to_csv(os.path.join(fake, "acs/usa_extract.csv.gz"), index=False, compression="gzip")

# truth of the outcome, by separate code: person loop per commuting zone through the crosswalk
for year, cw, key in [(2010, cw00, "puma2000"), (2021, cw10, "puma2010")]:
    a = acs[acs.YEAR == year]
    a = a[(a.AGE >= 16) & (a.AGE <= 65) & ~a.EMPSTATD.isin([13, 14, 15])]
    a = a.assign(k=a.STATEFIP * 10000 + a.PUMA)
    by_puma = {k: (float((g.PERWT * (g.EMPSTAT == 1)).sum()), float(g.PERWT.sum())) for k, g in a.groupby("k")}
    num, den = {}, {}
    for pk, cz_, af in zip(cw[key], cw.czone, cw.afactor):
        n_, d_ = by_puma.get(pk, (0.0, 0.0))
        num[cz_] = num.get(cz_, 0) + n_ * af
        den[cz_] = den.get(cz_, 0) + d_ * af
    for cz in cz_ids:
        truth[cz][f"ep_{year}"] = 100 * num[cz] / den[cz]
for cz in cz_ids:
    truth[cz]["planted_change_pp"] = 100 * change[cz]
pd.DataFrame.from_dict(truth, orient="index").rename_axis("czone").reset_index().to_csv(
    os.path.join(fake, "truth.tsv"), sep="\t", index=False, float_format="%.10f")
with open(os.path.join(fake, "truth_us_adoption.tsv"), "w") as fh:
    fh.write("ind\tadoption_us\n" + "".join(f"{k}\t{v:.10f}\n" for k, v in us_rate.items()))
print(f"made-up inputs written to {fake}: {N_CZ} commuting zones, {len(counties)} counties, {len(acs)} persons; true beta {BETA_TRUE}")
