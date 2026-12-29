"""Plant nine errors, one at a time, in a copy of code/ and see that the run stops or a check fails.

usage: python3 test/plant_errors.py <fake inputs folder> <code folder>
"""
import os
import shutil
import subprocess
import sys
import tempfile

fake, code = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
ERRORS = [
    ("wrong filter: armed forces kept", "DROP_MILITARY = True", "DROP_MILITARY = False"),
    ("wrong weight: person weights ignored", "USE_PERSON_WEIGHTS = True", "USE_PERSON_WEIGHTS = False"),
    ("wrong merge key: county FIPS as state*100+county", 'COUNTY_KEY = "state*1000+county"', 'COUNTY_KEY = "state*100+county"'),
    ("wrong aggregation: five ABS rates summed", 'ABS_AVERAGE = "mean"', 'ABS_AVERAGE = "sum"'),
    ("wrong weight: regression unweighted", "REGRESSION_WEIGHTS = True", "REGRESSION_WEIGHTS = False"),
    # added by the second check: errors that the generator's truth file cannot see
    ("wrong weight: 2010 population of working age only", 'out["pop2010"] = p.groupby("czone")["w"].sum()', 'out["pop2010"] = wa.groupby("czone")["w"].sum()'),
    ("wrong cluster: state of the smallest county", 'top = tot.sort_values("emp", ascending=False)', 'top = tot.sort_values("emp", ascending=True)'),
    ("wrong merge key: robot shares on two-digit rows", "emp = cbp2010_long[cbp2010_long.code == r.naics]", "emp = cbp2010_long[cbp2010_long.code == r.naics[:2]]"),
    ("wrong aggregation: routine cut-off unweighted", 'PCTILE_WEIGHTS = "employment2010"', 'PCTILE_WEIGHTS = "unweighted"'),
]
caught = 0
for name, old, new in ERRORS:
    tmp = tempfile.mkdtemp()
    c2 = os.path.join(tmp, "code")
    shutil.copytree(code, c2, ignore=shutil.ignore_patterns("__pycache__"))
    sp = os.path.join(c2, "settings.py")
    if old not in open(sp).read():
        sp = os.path.join(c2, "pipeline.py")
    s = open(sp).read()
    assert old in s, old
    open(sp, "w").write(s.replace(old, new))
    out = os.path.join(tmp, "out")
    run = subprocess.run([sys.executable, "-I", os.path.join(c2, "run_all.py"), fake, out], capture_output=True, text=True)
    if run.returncode != 0:
        how = "run stopped: " + run.stderr.strip().splitlines()[-1][:120]
        ok = True
    else:
        t = subprocess.run([sys.executable, "-I", os.path.join(here, "run_tests.py"), fake, out, c2], capture_output=True, text=True)
        fails = [ln.split("\t")[1] for ln in t.stdout.splitlines() if ln.startswith("FAILED")]
        ok = t.returncode != 0
        how = "checks failed: " + "; ".join(fails) if ok else "NOT CAUGHT"
    caught += ok
    print(f"{'CAUGHT' if ok else 'MISSED'}\t{name}\t{how}")
    shutil.rmtree(tmp)
print(f"{caught} of {len(ERRORS)} planted errors caught")
sys.exit(0 if caught == len(ERRORS) else 1)
