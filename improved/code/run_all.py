"""Run every step: python3 code/run_all.py <inputs folder> [<output folder>]

Writes the industry shifts, the commuting zone table and Table 1, column (1) (coefficient, standard error, N,
first stage, R-squared) with the 0.976-style translation. Stops with a message when an input is missing.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pipeline as P  # noqa: E402
import settings as S  # noqa: E402


def main(inp, out):
    f = {k: os.path.join(inp, v) for k, v in S.FILES.items()}
    missing = [f"{k}: {v}" for k, v in f.items() if not os.path.exists(v)]
    if missing:
        raise SystemExit("STOP: missing inputs (see IMPROVEMENT-REPORT.md, section 7):\n  " + "\n  ".join(missing))
    os.makedirs(out, exist_ok=True)

    a1, a2 = P.paper_industries(f["paper"])
    us = P.us_adoption(f["abs"], a1)
    eu = P.eu_adoption(f["eurostat"], a2)
    us.to_csv(os.path.join(out, "industry_us.tsv"), sep="\t", index=False, float_format="%.10f")
    eu.to_csv(os.path.join(out, "industry_eu.tsv"), sep="\t", index=False, float_format="%.10f")

    usx, emp2010, cbp10 = P.us_exposure(f["cbp2010"], f["cw_county"], a1, us)
    eux = P.eu_exposure(f["cbp1990"], f["sic_bridge"], f["cw_county"], a2, eu)
    rob = P.bartik_controls(cbp10, f["robots"], "robot_exposure")
    imp = P.bartik_controls(cbp10, f["imports"], "import_exposure")
    acs = P.acs_cz(f["acs"], {"start": f["cw_puma2010sample"], "end": f["cw_puma2021sample"]}, f["cw_occ"], f["occ_scores"])
    acs["d_ep"] = acs[f"ep_{S.YEARS['end']}"] - acs[f"ep_{S.YEARS['start']}"]
    cz = pd.concat([usx, eux, rob, imp, emp2010, P.cz_state(cbp10), acs], axis=1)
    cz.index.name = "czone"
    cz = cz.reset_index()
    cz.to_csv(os.path.join(out, "cz_table.tsv"), sep="\t", index=False, float_format="%.10f")

    div = pd.read_csv(f["divisions"])[["state", "division"]]
    df, W = P.regression_frame(cz, div)
    r = P.tsls(df.d_ep.values, df.us_exposure.values, df.eu_exposure.values, W.values, df.pop2010.values, df.state.values)
    x = df.us_exposure
    if S.SD_WEIGHTED:
        m = np.average(x, weights=df.pop2010)
        sd = np.sqrt(np.average((x - m) ** 2, weights=df.pop2010))
    else:
        sd = x.std(ddof=1)
    iqr = x.quantile(0.75) - x.quantile(0.25)
    lines = [
        f"N commuting zones in the regression: {r['n']} (expected {S.EXPECTED_N}){'' if r['n'] == S.EXPECTED_N else '  GATE FAILED'}",
        f"clusters (states): {r['clusters']}",
        f"USExposure coefficient (2SLS): {r['beta']:.3f}",
        f"standard error, clustered by state: {r['se']:.3f}",
        f"R-squared: {r['r2']:.2f}",
        f"first-stage coefficient: {r['fs_coef']:.3f} ({r['fs_se']:.3f})",
        f"first-stage F: {r['fs_F']:.1f}",
        f"SD of USExposure: {sd:.4f}; coefficient times SD (percentage points): {r['beta'] * sd:.3f}",
        f"interquartile gap of USExposure: {iqr:.4f}; coefficient times gap (percentage points): {r['beta'] * iqr:.3f}",
    ]
    with open(os.path.join(out, "result.txt"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return r


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: python3 code/run_all.py <inputs folder> [<output folder>]")
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out"))
