"""Compare a result.txt from a run on the real inputs with Table 1, column (1) of the paper, by the frozen match rule.

usage: python3 test/compare_printed.py <result.txt>
Printed values (Table 1, column (1), printed page 16): -7.511 (3.067), N 722, first stage 0.075 (0.010), F 58.2; text: 0.976 per SD.
"""
import re
import sys

t = open(sys.argv[1]).read()
num = lambda key: float(re.search(key + r"[^:]*: (-?[\d.]+)", t).group(1))
b, se, n = num("USExposure coefficient"), num("standard error"), int(num("N commuting zones"))
ok_n = n == 722
ok_b = abs(b - -7.511) <= 0.04 * 7.511 and round(b, 1) == -7.5
print(f"N {n} against 722: {'passed' if ok_n else 'failed (first gate)'}")
print(f"coefficient {b:.3f} (SE {se:.3f}) against -7.511 (3.067): {'match' if ok_b and ok_n else 'miss'}")
print(f"coefficient times SD: {re.search(r'times SD \(percentage points\): (-?[\d.]+)', t).group(1)} against -0.976 (side number)")
