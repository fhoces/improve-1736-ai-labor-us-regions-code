# Improvement of "The Labor Market Impact of Artificial Intelligence: Evidence from US Regions" (Huang)

IMF Working Paper WP/24/199, September 2024.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the paper
by the census project, for the chain behind Table 1, column (1) (the 2SLS effect of commuting zone exposure to AI on the change in the
employment-to-population ratio from 2010 to 2021). Two steps run on public files: the industry lists of Appendix A.1 and A.2, read from the
paper's PDF, and EU adoption from Eurostat. The rest was tested on made-up files only: our code never ran on the authors' data.
Everything is in `improved/`. It holds none of the author's materials and no input data.

## Where to get the original materials

- **The paper**: https://www.imf.org/-/media/files/publications/wp/2024/english/wpiea2024199-print-pdf.pdf (save it as
  `improved/inputs/paper/wpiea2024199-print-pdf.pdf`). The author published no code and no data for it. Section 2 of the report lists the places searched.
- **Eurostat isoc_eb_ain2, 2021** (public): https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/isoc_eb_ain2/?format=SDMX-CSV&startPeriod=2021&endPeriod=2021&compressed=false
  (save it as `improved/inputs/eurostat/isoc_eb_ain2_2021.csv`).
- **Annual Business Survey, survey year 2021 (reference year 2020), by industry** (public, about 101 MB):
  https://www2.census.gov/programs-surveys/abs/data/2020/AB2000MCB01.zip.
- **County Business Patterns, county files of 1990 and 2010** (public): US Census Bureau, https://www.census.gov/programs-surveys/cbp/data/datasets.html.
- **Crosswalks of Autor and Dorn** (county, 2000 PUMAs and 2010 PUMAs to commuting zones; occupations to occ1990dd) and the offshorability
  index (public): David Dorn's data page, https://www.ddorn.net/data.htm.
- **Routine task scores of Acemoglu and Autor (2011)**: from the files published with that chapter.
- **A SIC 1987 to NAICS bridge with employment weights**: the paper names none.
- **ACS five-year samples 2006-2010 and 2017-2021**: IPUMS USA, https://usa.ipums.org, free after registration.
- **Robot installations by industry**: International Federation of Robotics (sold).
- **Chinese imports**: CEPII BACI, http://www.cepii.fr.
- **Census regions and divisions** (public): https://www2.census.gov/geo/pdfs/maps-data/maps/reference/us_regdiv.pdf, typed as
  `improved/inputs/census_divisions.csv` with the columns state, abbr, division, division_name.

File names inside the inputs folder are listed in `improved/code/settings.py`; addresses and checksums of the public files used are in
`improved/inputs/SOURCES.tsv`.

## Running

Python 3.11 with numpy, pandas and pypdf (statsmodels for the tests). From `improved/`:

    python3 code/run_all.py inputs out                    # the whole chain on the real inputs
    python3 test/make_fake.py inputs /tmp/madeup          # made-up files (needs the paper and the Eurostat table in inputs/)
    python3 code/run_all.py /tmp/madeup /tmp/madeup-out   # the whole chain on the made-up files
    python3 test/run_tests.py /tmp/madeup /tmp/madeup-out code
    python3 test/plant_errors.py /tmp/madeup code
    python3 test/compare_printed.py out/result.txt        # after a run on the real inputs: the match rule
