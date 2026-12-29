"""Every choice the paper leaves open, with its place in the paper. See log/frozen.txt and out/choices.tsv.

Paper: Huang (2024), "The Labor Market Impact of Artificial Intelligence: Evidence from US Regions", IMF WP/24/199.
"""

# ---- file names inside the inputs folder (paths come from the command line) ----
FILES = {
    "paper": "paper/wpiea2024199-print-pdf.pdf",          # IMF PDF; Appendix A.1 and A.2 are read from it
    "eurostat": "eurostat/isoc_eb_ain2_2021.csv",          # Eurostat isoc_eb_ain2, SDMX-CSV, 2021
    "abs": "abs/AB2000MCB01.zip",                          # Census ABS, survey year 2021 (reference year 2020), by industry
    "cbp2010": "cbp/cbp10co.zip",                          # County Business Patterns 2010, county file (NAICS)
    "cbp1990": "cbp/cbp90co.zip",                          # County Business Patterns 1990, county file (SIC)
    "cw_county": "crosswalks/cw_cty_czone.dta",            # Autor and Dorn: county to commuting zone
    "cw_puma2010sample": "crosswalks/cw_puma2000_czone.dta",  # Autor and Dorn: 2000 PUMAs to commuting zones (ACS 2006-2010)
    "cw_puma2021sample": "crosswalks/cw_puma2010_czone.dta",  # Autor and Dorn: 2010 PUMAs to commuting zones (ACS 2017-2021)
    "cw_occ": "crosswalks/occ1990_occ1990dd.dta",          # Dorn: IPUMS OCC1990 to occ1990dd
    "occ_scores": "crosswalks/occ1990dd_scores.csv",       # routine score (Acemoglu and Autor 2011) and offshorability (Autor and Dorn 2013)
    "sic_bridge": "crosswalks/sic87_naics_bridge.csv",     # SIC 1987 to NAICS, with employment weights
    "acs": "acs/usa_extract.csv.gz",                       # IPUMS USA extract, ACS 5-year samples 2010 and 2021
    "robots": "shocks/robots_shock.csv",                   # industry shock of robots 2010-2021 (IFR), by NAICS group
    "imports": "shocks/imports_shock.csv",                 # industry shock of Chinese imports 2010-2021 (BACI), by NAICS group
    "divisions": "census_divisions.csv",                   # Census Bureau regions and divisions, state FIPS to division
}

# ---- AI adoption, US (Section 2.1, printed pages 5 and 6) ----
ABS_TECHNOLOGIES = {           # BUSCHAR code of "In use" for each of the five technologies named in Section 2.1
    "AGV": "E03B01", "machine_learning": "E03C01", "machine_vision": "E03D01",
    "natural_language_processing": "E03E01", "voice_recognition": "E03I01",
}
ABS_DENOMINATOR = "A1"         # "All firms" ("Together with information on the total number of firms by industry"); option: "E03?TR" total reporting
ABS_AVERAGE = "mean"           # "take the average industry-level adoption rate across AI technologies"; planted error: "sum"
ABS_TOTAL_FILTERS = {"SEX": "001", "ETH_GROUP": "001", "RACE_GROUP": "00", "VET_GROUP": "001",
                     "EMPSZFI": "001", "URSZFI": "001", "GEO_ID": "0100000US"}  # national, all firms; applied when the column exists
ADOPTION_2010 = 0.0            # footnote 9: AI adoption in 2010 is zero in every industry

# ---- AI adoption, EU (Section 2.1, printed page 6) ----
EU_INDICATOR = "E_AI_TANY"     # "at least one of the following AI technologies"
EU_GEO = "EU27_2020"
EU_SIZE = "GE10"
EU_UNIT = "PC_ENT"
EU_CODE_FIX = {"C13-15": "C13-C15", "D, E": "D_E"}  # A.2 labels written as Eurostat codes; other "Cxx-Cyy" pairs of two divisions become "Cxx_Cyy"
TEXTILE_A2_OVERRIDE = {"313": "313-316"}  # A.2 prints 313 for group 2, whose label names apparel and leather; A.1 gives 313-316. Option: {}

# ---- NAICS sectors written with one code in the paper (NAICS definition, not the paper's) ----
NAICS_SECTOR_SPANS = {"31": ["31", "32", "33"], "44": ["44", "45"], "48": ["48", "49"]}

# ---- local employment shares (equations 2 and 3) ----
SHARE_DENOMINATOR = "total"    # total county employment (all-industries row); option "classified": sum over the industries of the classification
CBP_FLAG_RANGES = {"A": (0, 19), "B": (20, 99), "C": (100, 249), "E": (250, 499), "F": (500, 999), "G": (1000, 2499),
                   "H": (2500, 4999), "I": (5000, 9999), "J": (10000, 24999), "K": (25000, 49999), "L": (50000, 99999),
                   "M": (100000, 100000)}  # Census CBP employment-size flags; a suppressed cell gets the midpoint
COUNTY_KEY = "state*1000+county"  # five-digit county FIPS; planted error: "state*100+county"

# ---- ACS (Section 2.2, printed page 7) ----
AGE_MIN, AGE_MAX = 16, 65      # "aged 16-65"
MILITARY_EMPSTATD = [13, 14, 15]  # armed forces, dropped ("I drop individuals in the military")
DROP_MILITARY = True           # planted error: False
USE_PERSON_WEIGHTS = True      # "using census weights"; planted error: False
YEARS = {"start": 2010, "end": 2021}
FOREIGN_BORN_BPL_MIN = 150     # IPUMS BPL 150 and above: born outside the United States
COLLEGE_EDUC_MIN = 10          # IPUMS EDUC 10 (4 years of college) and 11 (5+ years)
MANUF_IND1990 = [(100, 392)]
LIGHT_MANUF_IND1990 = [(132, 152), (160, 172), (220, 222)]  # our reading: textiles, apparel, paper, printing, leather (not printed)
ROUTINE_PCTILE = 66            # footnotes 7 and 8: above the 66th percentile
ROUTINE_SCORE_COL = "routine_score"
OFFSHORE_SCORE_COL = "offshore"
PCTILE_WEIGHTS = "employment2010"  # employment-weighted percentile with 2010 employment; option "unweighted"

# ---- regression (Section 3.3, printed page 14) ----
REGRESSION_WEIGHTS = True      # "weighted by commuting zone population in 2010"; planted error: False
CZ_STATE_RULE = "largest_county_cbp2010"  # state of the commuting zone: its county with the largest 2010 CBP employment
SD_WEIGHTED = False            # standard deviation behind the 0.976 translation: unweighted; option True
CONTROLS = ["log_pop", "sh_female", "sh_over65", "sh_white", "sh_black", "sh_aian", "sh_asian", "sh_foreign",
            "sh_college", "sh_manuf", "sh_light_manuf", "sh_routine", "sh_offshore", "robot_exposure", "import_exposure"]
EXPECTED_N = 722               # "There are 722 commuting zones in total"
