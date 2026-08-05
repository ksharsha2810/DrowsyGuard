# Competitor Landscape Newsletter for OU Quality VPs

A Streamlit application that analyzes FDA MAUDE adverse events and recall
data, rolls manufacturers up to their parent company, maps products to
Operating Units (OUs), predicts future recall risk using your company's
internal GPT model, and generates a monthly OU-specific newsletter with
open tracking.

> **New to this project?** Read `PROJECT_IMPLEMENTATION_GUIDE.txt` first —
> it is a complete, beginner-friendly, step-by-step walkthrough.
> `USER_MANUAL.txt` explains how end users (OU Quality VPs) use the app.
> `DEVELOPER_GUIDE.txt` explains the architecture for future developers.

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Add your credentials
#    Open config.py and paste your BASE_URL and API_KEY

# 3. Add your data files
#    data/ae/ae_202601.xlsx ... ae_202606.xlsx
#    data/recall/recall_202601.xlsx ... recall_202606.xlsx
#    data/mapping/FDA.xlsx
#    data/mapping/Firm_Mapping.xlsx
#    data/mapping/Pcode_OU_Mapping.xlsx

# 4. Run the app
streamlit run app.py
```

The app opens at http://localhost:8501

## Folder Structure

```
CompetitorNewsletter/
├── app.py                      Main entry point + shared cached data loading
├── config.py                   Credentials, paths, tunable constants
├── requirements.txt
├── README.md
├── PROJECT_IMPLEMENTATION_GUIDE.txt   Step-by-step build/run guide (beginner-friendly)
├── USER_MANUAL.txt                    End-user (OU VP) guide
├── DEVELOPER_GUIDE.txt                Architecture/maintenance guide
│
├── data/
│   ├── ae/          ae_YYYYMM.xlsx monthly adverse event files
│   ├── recall/      recall_YYYYMM.xlsx multi-sheet recall workbooks
│   └── mapping/     FDA.xlsx, Firm_Mapping.xlsx, Pcode_OU_Mapping.xlsx
│
├── pages/           One file per Streamlit page (sidebar navigation)
├── modules/         All business logic (no UI code)
├── assets/          Static assets (logos, etc.)
├── logs/            app.log (auto-created)
├── output/          Reserved for future exports
└── usage/           usage_logs.csv, feedback_log.csv (auto-created)
```

## No Git Required

This project does not use git or version control tooling. Just copy the
`CompetitorNewsletter/` folder wherever you want to run it, install
dependencies, and run `streamlit run app.py`.

## Credentials

Only `BASE_URL` and `API_KEY` are required today (paste them into
`config.py`). `DEPLOYMENT_NAME` and `API_VERSION` are optional fields for
a future Azure-OpenAI-style gateway — leave them as `None` until your
team provides them; nothing else needs to change when you fill them in.


2026-08-06 02:33:22,856 | WARNING | modules.preprocessing | ae_202601.xlsx is missing expected columns: ['event_id', 'manufacturer', 'product_code', 'device_name']
2026-08-06 02:33:22,874 | INFO | modules.data_loader | Loaded 33856 rows from ae_202601.xlsx (Jan 2026)
2026-08-06 02:33:39,857 | WARNING | modules.preprocessing | ae_202602.xlsx is missing expected columns: ['event_id', 'manufacturer', 'product_code', 'device_name']
2026-08-06 02:33:39,857 | INFO | modules.data_loader | Loaded 36782 rows from ae_202602.xlsx (Feb 2026)
2026-08-06 02:33:54,410 | WARNING | modules.preprocessing | ae_202603.xlsx is missing expected columns: ['event_id', 'manufacturer', 'product_code', 'device_name']
2026-08-06 02:33:54,412 | INFO | modules.data_loader | Loaded 48381 rows from ae_202603.xlsx (Mar 2026)
2026-08-06 02:34:08,268 | WARNING | modules.preprocessing | ae_202604.xlsx is missing expected columns: ['event_id', 'manufacturer', 'product_code', 'device_name']
2026-08-06 02:34:08,268 | INFO | modules.data_loader | Loaded 49195 rows from ae_202604.xlsx (Apr 2026)
2026-08-06 02:34:19,244 | WARNING | modules.preprocessing | ae_202605.xlsx is missing expected columns: ['event_id', 'manufacturer', 'product_code', 'device_name']
2026-08-06 02:34:19,246 | INFO | modules.data_loader | Loaded 42770 rows from ae_202605.xlsx (May 2026)
2026-08-06 02:34:33,539 | WARNING | modules.preprocessing | ae_202606.xlsx is missing expected columns: ['event_id', 'manufacturer', 'product_code', 'device_name']
2026-08-06 02:34:33,539 | INFO | modules.data_loader | Loaded 48030 rows from ae_202606.xlsx (Jun 2026)
2026-08-06 02:34:34,978 | INFO | modules.preprocessing | Removed 257 duplicate rows (subset=None)
2026-08-06 02:34:35,578 | INFO | modules.data_loader | AE master dataset assembled: 258757 total rows from 6 files
2026-08-06 02:34:36,899 | INFO | modules.data_loader | Sheet 'Sheet2' in recall_202601.xlsx is empty, skipping.
2026-08-06 02:34:36,899 | WARNING | modules.preprocessing | recall_202601.xlsx::Sheet1 is missing expected columns: ['recalled_firm', 'product_code']
2026-08-06 02:34:36,899 | INFO | modules.data_loader | Loaded 47 rows from recall_202601.xlsx sheet 'Sheet1' (Jan 2026)
2026-08-06 02:34:55,951 | WARNING | modules.preprocessing | recall_202602.xlsx::Sheet1 is missing expected columns: ['recalled_firm', 'product_code']
2026-08-06 02:34:55,951 | INFO | modules.data_loader | Loaded 75 rows from recall_202602.xlsx sheet 'Sheet1' (Feb 2026)
2026-08-06 02:34:55,955 | WARNING | modules.preprocessing | recall_202602.xlsx::Sheet2 is missing expected columns: ['recalled_firm', 'product_code']
2026-08-06 02:34:55,955 | INFO | modules.data_loader | Loaded 75 rows from recall_202602.xlsx sheet 'Sheet2' (Feb 2026)
2026-08-06 02:34:55,955 | WARNING | modules.preprocessing | recall_202602.xlsx::Sheet3 is missing expected columns: ['recalled_firm', 'product_code']
2026-08-06 02:34:56,074 | INFO | modules.data_loader | Loaded 101235 rows from recall_202602.xlsx sheet 'Sheet3' (Feb 2026)
2026-08-06 02:34:58,266 | WARNING | modules.preprocessing | recall_202603.xlsx::Sheet1 is missing expected columns: ['recalled_firm', 'product_code']
2026-08-06 02:34:58,266 | INFO | modules.data_loader | Loaded 28 rows from recall_202603.xlsx sheet 'Sheet1' (Mar 2026)
2026-08-06 02:34:58,266 | WARNING | modules.preprocessing | recall_202603.xlsx::Sheet2 is missing expected columns: ['recalled_firm', 'product_code']
2026-08-06 02:34:58,378 | INFO | modules.data_loader | Loaded 101235 rows from recall_202603.xlsx sheet 'Sheet2' (Mar 2026)
2026-08-06 02:34:58,424 | WARNING | modules.preprocessing | recall_202604.xlsx::Sheet1 (2) is missing expected columns: ['recalled_firm', 'product_code']
2026-08-06 02:34:58,427 | INFO | modules.data_loader | Loaded 59 rows from recall_202604.xlsx sheet 'Sheet1 (2)' (Apr 2026)
2026-08-06 02:34:58,428 | WARNING | modules.preprocessing | recall_202604.xlsx::Sheet1 is missing expected columns: ['recalled_firm', 'product_code']
2026-08-06 02:34:58,428 | INFO | modules.data_loader | Loaded 59 rows from recall_202604.xlsx sheet 'Sheet1' (Apr 2026)
2026-08-06 02:34:58,452 | WARNING | modules.preprocessing | recall_202605.xlsx::Sheet1 is missing expected columns: ['recalled_firm', 'product_code']
2026-08-06 02:34:58,461 | INFO | modules.data_loader | Loaded 58 rows from recall_202605.xlsx sheet 'Sheet1' (May 2026)
2026-08-06 02:34:58,485 | WARNING | modules.preprocessing | recall_202606.xlsx::Sheet1 is missing expected columns: ['recalled_firm', 'product_code']
2026-08-06 02:34:58,485 | INFO | modules.data_loader | Loaded 79 rows from recall_202606.xlsx sheet 'Sheet1' (Jun 2026)
2026-08-06 02:34:58,774 | INFO | modules.preprocessing | Removed 129332 duplicate rows (subset=None)
2026-08-06 02:34:58,785 | INFO | modules.data_loader | Recall master dataset assembled: 73618 total rows from 10 file/sheet combinations
2026-08-06 02:34:58,887 | INFO | modules.data_loader | Loaded Firm Mapping mapping file: 357 rows, columns=['firm', 'recalling_firm_name']
2026-08-06 02:35:05,378 | INFO | modules.data_loader | Loaded FDA mapping file: 39568 rows, columns=['fei_number', 'recalling_firm_name', 'product_type', 'product_classification', 'status', 'distribution_pattern', 'recalling_firm_city', 'recalling_firm_state', 'recalling_firm_country', 'center_classification_date', 'reason_for_recall', 'product_description', 'event_id', 'event_classification', 'product_id', 'center', 'recall_details']
2026-08-06 02:35:05,397 | INFO | modules.data_loader | Loaded Product Code -> OU mapping file: 301 rows, columns=['fda_product_code_pe_pli_pm', 'ou']
2026-08-06 02:35:05,843 | WARNING | modules.manufacturer_mapping | Column 'manufacturer' not present; cannot apply parent company mapping.
2026-08-06 02:35:07,108 | INFO | modules.analytics | Created new usage log file at C:\CompetitorNewsletter\usage\usage_logs.csv
