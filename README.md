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
