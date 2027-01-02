# Q37 · Rating fixtures

This study adapts O*NET® 27.0 and 30.3 Database ratings from the U.S. Department of Labor, Employment and Training Administration, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). O*NET® is a trademark of USDOL/ETA. Changes include matching titles, selecting a release delta, masking unavailable values, encoding hundredths and experimental thresholding. USDOL/ETA has not approved, endorsed or tested these modifications. See the [O*NET Resource Center](https://www.onetcenter.org/database.html) and [release archive](https://www.onetcenter.org/db_releases.html).

The five SHA-256 digests in [source.json](source.json) follow this argument order. Download individual spreadsheets from the pinned mirrors.

1. [27.0 Skills](https://github.com/hannahgtsui/Project-Econ-326/blob/17b799c9fdaca78af212a673e9d1421a3b39fb85/Econ326_Data/db_27_0_excel/Skills.xlsx)
2. [27.0 Work Activities](https://github.com/hannahgtsui/Project-Econ-326/blob/17b799c9fdaca78af212a673e9d1421a3b39fb85/Econ326_Data/db_27_0_excel/Work%20Activities.xlsx)
3. [30.3 Essential Skills](https://github.com/Hfish21/onet-data-ingestion/blob/372ee78f0cceb15fdf6ae15a3fa6b6164f745262/db_30_3_excel/Essential%20Skills.xlsx)
4. [30.3 Transferable Skills](https://github.com/Hfish21/onet-data-ingestion/blob/372ee78f0cceb15fdf6ae15a3fa6b6164f745262/db_30_3_excel/Transferable%20Skills.xlsx)
5. [30.3 Work Activities](https://github.com/Hfish21/onet-data-ingestion/blob/372ee78f0cceb15fdf6ae15a3fa6b6164f745262/db_30_3_excel/Work%20Activities.xlsx)

Run [four_input.py](../../../../tools/rbf-field/four_input.py) with the five paths in order, using Python 3 and openpyxl without optimization. It verifies the original workbooks and each of the 66,272 old Importance bits. Each JSON payload is base64 of zlib-compressed little-endian unsigned 16-bit values and a digest of the uncompressed bytes. Rows align to Q26. Columns alternate IM and LV, skills then activities. A value of 65535 means missing. Explicit suppression or Level marked not relevant excludes the rating. Entire masked rows in the delta are ineligible. The 629 unchanged titles have no changes among comparable available values. The 243 included titles have at least one changed rating.
