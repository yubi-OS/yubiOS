# Source and changes

This study adapts the [O*NET® 27.0 Database](https://www.onetcenter.org/db_releases.html) from the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), developed by the National Center for O*NET Development. Used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). O*NET® is a trademark of USDOL/ETA. USDOL/ETA has not reviewed or endorsed this adaptation.

The [Work Activities data dictionary](https://www.onetcenter.org/dictionary/27.0/excel/work_activities.html) documents the occupation, activity, scale and suppression fields. The input is the [workbook in this pinned public mirror](https://github.com/hannahgtsui/Project-Econ-326/blob/17b799c9fdaca78af212a673e9d1421a3b39fb85/Econ326_Data/db_27_0_excel/Work%20Activities.xlsx). The [manifest](occupations.json) records its SHA-256.

[Extraction](../../../../tools/rbf-field/repair_input.py) selects the importance scale, excludes incomplete occupations and those with a recommended suppression, and converts each rating to a threshold bit. A blank suppression flag is retained. The experiment adds splits, embeddings, fitted scores and comparisons. No individual worker data are used.
