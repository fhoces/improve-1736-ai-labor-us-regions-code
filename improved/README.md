# Code written from the paper: the labor market impact of AI across US commuting zones

The report is [../IMPROVEMENT-REPORT.md](../IMPROVEMENT-REPORT.md). The commands are in its section 8.

- `code/settings.py`: every open choice, with its place in the paper.
- `code/pipeline.py`: Appendix A.1 and A.2 read from the paper's PDF; US adoption from the Annual Business Survey; EU adoption from Eurostat; the exposures of equations 2 and 3 from County Business Patterns; the outcome and controls from ACS person records; the weighted 2SLS of equations 4 and 5.
- `code/run_all.py`: runs every step and writes `result.txt`.
- `test/make_fake.py`, `test/run_tests.py`, `test/zone_columns_ref.py`, `test/plant_errors.py`: made-up files with a planted effect, the checks against separate code, and the planted errors.
- `test/compare_printed.py`: the match rule against Table 1, column (1), for a run on the real inputs.
- `log/frozen.txt`: the choices and the match rule, written before any run.
