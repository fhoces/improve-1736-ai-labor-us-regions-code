# Improvement report: The labor market impact of AI across US commuting zones

| | |
|---|---|
| Study | The Labor Market Impact of Artificial Intelligence: Evidence from US Regions |
| Authors | Yueling Huang, 2024 |
| Version used | IMF Working Paper WP/24/199, September 2024, https://www.imf.org/en/publications/wp/issues/2024/09/13/the-labor-market-impact-of-artificial-intelligence-evidence-from-us-regions-554845 |
| Census score before | 2 of 6: method described in detail; no code or data published |
| Census score after | 3 of 6: code written from the paper, from the public and licensed records it names to Table 1, column (1), tested on made-up files; mark "our code, never run on the authors' data" |
| Date | 28 December 2026 |
| Done by | Claude Opus 5.5, under the census project's improvement protocol |
| Cost | 7.88 dollars at API list prices: 4.04 for the searches, the code and its checks and 3.84 for the second check and this repository |

## 1. Summary
The paper estimates that one standard deviation more exposure to AI lowered the employment rate of a US commuting zone by 0.98 percentage points from 2010 to 2021 (Table 1, column (1): -7.511, standard error 3.067, 722 zones), but the author published no code or data. This repository adds code that goes from the records the paper names to that coefficient, with every choice the paper leaves open as a named switch, tested on made-up files that mimic the real ones. The new score means the full chain now exists as code, but it has not been run on the real data. The worker records the paper names come from IPUMS, which needs a sign-in, and the robot data are sold. A run without the robot control would be another estimate.

## 2. What the authors published
The paper only. No code, data or result files. Places searched on 28 December 2026: the author's GitHub account (one repository, last changed in November 2022, about another paper), a GitHub repository search (no match), and a DataCite search by title, authors and DOI, which covers Harvard Dataverse, openICPSR, Zenodo, Dryad, Mendeley Data and figshare (no match). The census searches of 22 and 23 December found nothing either. A later version of the paper (May 2025, "Local vs. Aggregate Effect") prints the same Table 1 and no materials.

## 3. What was improved
Code of the whole chain, in `code/`, run by one command. It reads Appendix A.1 (47 US industries) and A.2 (27 NAICS to NACE groups) from the paper's PDF at run time. It computes US industry adoption from the Annual Business Survey as the average share of firms using five AI technologies, and EU adoption from Eurostat. It builds the two exposures of equations 2 and 3 from County Business Patterns (2010 and 1990) and the county to commuting zone crosswalk, and the outcome and controls from IPUMS ACS person records. It ends with the weighted 2SLS of equations 4 and 5 with census division fixed effects and errors clustered by state. It prints the coefficient, its standard error, N, R-squared, the first stage and the translation into percentage points per standard deviation.

Two steps ran on real public files. The industry lists were read from the paper itself. EU adoption for the 27 groups came from Eurostat's 2021 table (for example 28.17 percent of firms in computer programming and data processing).

Tests, in `test/`: a generator of made-up files in the layout of the real ones, a separate computation of the exposures and employment rates, and checks of the 2SLS function against statsmodels.

## 4. How it was checked
- 31 checks on made-up files, all passed (`out/checks.txt`). The exposures and employment rates of all 722 made-up zones agree with a separate computation to 1e-8. So do the 2010 population used as the regression weight, the 15 controls and the state of each zone, against code written apart by the second check. US adoption agrees for all 47 industries. The 2SLS coefficient equals a weighted two-step regression. The clustered standard error and first-stage F equal those of statsmodels. The 2SLS function, run on the generator's own zone values with no controls, recovers a planted effect of -7.5 as -8.18 (within two standard errors). N is 722.
- Nine planted errors, each caught (`out/planted-errors.txt`): armed forces kept, person weights ignored, a wrong county key, the five ABS rates summed instead of averaged, an unweighted regression, the regression weight taken from working-age persons only, each zone given the state of its smallest county, robot shares taken from the wrong rows, and an unweighted cut-off for routine occupations. The second check added the last four, and the checks that catch them. Before, these four errors passed every check.
- A run from a clean copy in a new folder gave identical output files.
- On made-up persons the end-to-end coefficient is 15.5 (standard error 11.6), against a planted -7.5. The second check split it. The planted part of the outcome alone gives -8.45 (1.22) through the whole chain. The rest, the sampling noise of about 450 made-up persons a zone a year, gives +24.1 (11.6). Over 22 other draws of the made-up files the noise part averages +0.7. So the 15.5 is noise of the made-up data, not an error between persons and zones. It is reported as a diagnostic, not a check.
- The second check wrote its own version of the chain from the paper and the frozen note, before reading this code. With the same two conventions (the midpoint of a size class, and the military left out of the population) it gives the same coefficient, 15.471 (11.579).
- A second check by another agent, on 28 December 2026, passed. It found no error in the code that makes the number. It found four errors that the checks could not catch (in the regression weight, the zone states, the robot shares and the routine cut-off), and added checks for them. It also made the run stop when an ACS person has no commuting zone, where it used to drop the person without a word. The main number on made-up files did not move (15.471).

## 5. What it does not do
It does not reproduce -7.511 or 0.976: it has never run on the real worker records. It does not compute the industry shocks of robots (IFR) or Chinese imports (BACI), and these steps are not tested beyond the share times shock sum. It reads them from files, as the paper takes them by citation of Acemoglu and Restrepo (2020). The routine and offshorability scores of occupations are also read from files, not computed. It covers column (1) of Table 1 only: the 1995 shares, the falsification test and the other tables are not coded. Made-up data say nothing about the result.

## 6. Choices the paper does not state
All are in `out/choices.tsv` and `code/settings.py`, with the place in the paper. The ones most likely to move the number:
- the ABS release (survey year 2021, reference year 2020);
- the mapping of 1990 SIC employment to NAICS (a bridge with employment weights; the paper prints none);
- how suppressed CBP cells are filled (the midpoint of the size class);
- which ACS samples are used (the 5-year samples of 2010 and 2021);
- which industries count as light manufacturing (our reading);
- the state of a commuting zone that spans two states;
- whether the standard deviation behind 0.976 is weighted.

The textile group of Appendix A.2 is printed as NAICS 313, while its label and A.1 give 313 to 316. The code uses 313 to 316.

Three more, added by the second check: the five ABS technologies follow Section 2.1 and footnote 11 (the notes of Figure 1 name a different five); the Eurostat table is the release of December 2026, not the one of 2024; industries that Appendix A.1 does not list (hospitals, nursing care, motion pictures, broadcasting) get no US adoption.

## 7. How to get the data
The repository holds no data.
- The paper: IMF, free.
- Eurostat isoc_eb_ain2, 2021: free, by the Eurostat API.
- Annual Business Survey, survey year 2021, by industry: Census Bureau file AB2000MCB01.zip (about 101 MB), free. It was not downloaded in this improvement because of its size.
- County Business Patterns, county files for 1990 and 2010: Census Bureau, free.
- Crosswalks of Autor and Dorn (county, PUMA 2000 and PUMA 2010 to commuting zone; occupations) and the offshorability index: David Dorn's data page, free.
- Routine task scores of Acemoglu and Autor (2011): from their published files.
- A SIC 1987 to NAICS bridge with employment weights: not named by the paper.
- ACS 5-year samples of 2010 and 2021: IPUMS USA, free after registration. The Census Bureau's own PUMS files are public without registration, but they use other variable names.
- Robots: International Federation of Robotics, sold.
- Chinese imports: CEPII BACI.

## 8. How to run it
Python 3.11 with pandas, numpy, pypdf (and statsmodels for the tests). From the folder `improved/`, with the inputs in `inputs/`:
- `python3 code/run_all.py <inputs folder> [<output folder>]`. File names inside the inputs folder are listed in `code/settings.py`. A missing input stops the run with its name.
- Tests: `python3 test/make_fake.py <inputs folder> <fake folder>` (it needs the paper's PDF and the Eurostat table in the inputs folder), then `python3 code/run_all.py <fake folder> <out>`, then `python3 test/run_tests.py <fake folder> <out> code`, and `python3 test/plant_errors.py <fake folder> code`.
- After a run on real data: `python3 test/compare_printed.py <out>/result.txt` applies the match rule (N 722 first, then within 4 percent of -7.511 and rounding to -7.5).

## 9. Files
- `code/`: settings, pipeline and driver.
- `test/`: generator of made-up files, checks, separate reference code for the weight, controls and states of the zones (`zone_columns_ref.py`), planted errors, comparison with the printed numbers.
- `out/`: checks, planted errors, choices, and the outputs of the run on made-up files (the zone table is left out: the commands above make it).
- `log/frozen.txt`: the choices, written before the code.
- `inputs/SOURCES.tsv`: the public files used, with addresses and hashes. The files themselves are not in the repository.

## Note of 29 December 2026: the 10 percent match rule

On 29 December 2026 the project lead changed the census project's match rule: a re-run number matches when it is within 10 percent of the printed number and in the same direction. The condition that it also round to the printed digits was dropped, and a printed bound is compared as the printed number. The rules for a match stated in this file are those in force when it was written (within 4 percent, and in some cases rounding to the printed digits). Under the new rule the level of this study, 3 of 6, does not change.
