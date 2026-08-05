"""
config.py
=========
Central configuration module for the Competitor Landscape Newsletter app.

WHY THIS FILE EXISTS
---------------------
Every module that needs credentials, file paths, or tunable constants should
import from HERE instead of hardcoding values. This keeps secrets out of
business logic and makes it trivial to change environments (dev/test/prod)
later without touching application code.

>>> WHAT YOU NEED TO DO RIGHT NOW <<<
Paste your API key and base URL into the two variables marked "PASTE HERE"
below. Everything else has safe defaults and will work out of the box.

DEPLOYMENT_NAME and API_VERSION are intentionally left as None / commented
guidance for now, per your instruction — you don't have those yet. The LLM
client (modules/llm_client.py, built later) will be written to work with
just BASE_URL + API_KEY, and will only require DEPLOYMENT_NAME/API_VERSION
if you later switch to an Azure-OpenAI-style endpoint that needs them. When
you get those values, just fill them in here — no other file will need to
change.
"""

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# 1. LLM / GPT MODEL CREDENTIALS
# ---------------------------------------------------------------------------
# >>> PASTE HERE <<<
# Your company's internal GPT gateway base URL, e.g.
#   "https://internal-gpt-gateway.mycompany.com/v1"
BASE_URL: str = ""

# >>> PASTE HERE <<<
# Your API key for that gateway.
API_KEY: str = ""

# --- NOT AVAILABLE YET — leave as None until your team provides these ------
# If your gateway turns out to be Azure-OpenAI-style, you will eventually
# need a deployment name (the model "deployment" you were granted) and an
# API version string (e.g. "2024-05-01-preview"). Leave these as None for
# now; modules/llm_client.py checks for None and adapts automatically.
DEPLOYMENT_NAME: str | None = None   # e.g. "gpt-4o-deployment"
API_VERSION: str | None = None       # e.g. "2024-05-01-preview"

# Also allow overriding via environment variables, so credentials never have
# to be committed to disk in plain text if you'd rather export them as env
# vars instead of pasting above. Env vars win if both are set.
BASE_URL = os.getenv("NEWSLETTER_LLM_BASE_URL", BASE_URL)
API_KEY = os.getenv("NEWSLETTER_LLM_API_KEY", API_KEY)
DEPLOYMENT_NAME = os.getenv("NEWSLETTER_LLM_DEPLOYMENT_NAME", DEPLOYMENT_NAME)
API_VERSION = os.getenv("NEWSLETTER_LLM_API_VERSION", API_VERSION)

# ---------------------------------------------------------------------------
# 2. PROJECT PATHS
# ---------------------------------------------------------------------------
# BASE_DIR resolves to the CompetitorNewsletter/ folder regardless of where
# the app is launched from, so relative paths never break.
BASE_DIR: Path = Path(__file__).resolve().parent

DATA_DIR: Path = BASE_DIR / "data"
AE_DIR: Path = DATA_DIR / "ae"
RECALL_DIR: Path = DATA_DIR / "recall"
MAPPING_DIR: Path = DATA_DIR / "mapping"

LOGS_DIR: Path = BASE_DIR / "logs"
OUTPUT_DIR: Path = BASE_DIR / "output"
USAGE_DIR: Path = BASE_DIR / "usage"
ASSETS_DIR: Path = BASE_DIR / "assets"

# Specific mapping files (adjust filenames here if yours differ — every
# other module reads the filename from this config, never hardcoded).
FDA_MAPPING_FILE: Path = MAPPING_DIR / "FDA.xlsx"
FIRM_MAPPING_FILE: Path = MAPPING_DIR / "Firm_Mapping.xlsx"
PCODE_OU_MAPPING_FILE: Path = MAPPING_DIR / "Pcode_OU_Mapping.xlsx"

# Analytics / usage tracking
USAGE_LOG_FILE: Path = USAGE_DIR / "usage_logs.csv"
FEEDBACK_LOG_FILE: Path = USAGE_DIR / "feedback_log.csv"

# Ensure runtime directories exist on import (data/mapping dirs are expected
# to already contain your Excel files, so we don't force-create those — but
# logs/output/usage are safe to auto-create).
for _dir in (LOGS_DIR, OUTPUT_DIR, USAGE_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# 3. APPLICATION CONSTANTS
# ---------------------------------------------------------------------------
APP_TITLE: str = "Competitor Landscape Newsletter"
APP_ICON: str = "📊"

# 5-digit Event ID is the join key between AE and Recall datasets.
EVENT_ID_REGEX: str = r"^\d{5}$"

# Emerging issue detection thresholds (tunable without touching logic code)
EMERGING_ISSUE_MIN_COMPLAINTS: int = 5
EMERGING_ISSUE_GROWTH_RATE_THRESHOLD: float = 0.30  # 30% month-over-month
EMERGING_ISSUE_LOOKBACK_MONTHS: int = 3

# LLM request behavior
LLM_REQUEST_TIMEOUT_SECONDS: int = 60
LLM_MAX_RETRIES: int = 2
LLM_TEMPERATURE: float = 0.2

# ---------------------------------------------------------------------------
# 4. LOGGING CONFIGURATION
# ---------------------------------------------------------------------------
LOG_FILE: Path = LOGS_DIR / "app.log"
LOG_LEVEL: str = "INFO"
LOG_FORMAT: str = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"


def validate_config() -> list[str]:
    """
    Run a lightweight sanity check on configuration values.

    Returns
    -------
    list[str]
        A list of human-readable warning messages. Empty list means
        everything required is present. This is called at app startup
        (in app.py) so missing credentials/files surface immediately in
        the UI instead of failing deep inside some other module.
    """
    warnings: list[str] = []

    if not BASE_URL:
        warnings.append("BASE_URL is empty. Set it in config.py or the "
                         "NEWSLETTER_LLM_BASE_URL environment variable.")
    if not API_KEY:
        warnings.append("API_KEY is empty. Set it in config.py or the "
                         "NEWSLETTER_LLM_API_KEY environment variable.")
    if DEPLOYMENT_NAME is None:
        warnings.append("DEPLOYMENT_NAME not set yet (expected for now — "
                         "AI Risk Prediction page will be disabled until "
                         "this OR a non-deployment endpoint is confirmed "
                         "working).")

    for path, label in (
        (FDA_MAPPING_FILE, "FDA mapping file"),
        (FIRM_MAPPING_FILE, "Firm mapping file"),
        (PCODE_OU_MAPPING_FILE, "Product Code -> OU mapping file"),
    ):
        if not path.exists():
            warnings.append(f"{label} not found at: {path}")

    return warnings


if __name__ == "__main__":
    # Quick manual check: run `python config.py` to see resolved paths
    # and any warnings, without needing Streamlit at all.
    print(f"BASE_DIR        = {BASE_DIR}")
    print(f"AE_DIR          = {AE_DIR}")
    print(f"RECALL_DIR      = {RECALL_DIR}")
    print(f"MAPPING_DIR     = {MAPPING_DIR}")
    print(f"BASE_URL set?   = {bool(BASE_URL)}")
    print(f"API_KEY set?    = {bool(API_KEY)}")
    print(f"DEPLOYMENT_NAME = {DEPLOYMENT_NAME}")
    print(f"API_VERSION     = {API_VERSION}")
    issues = validate_config()
    if issues:
        print("\nConfig warnings:")
        for w in issues:
            print(f"  - {w}")
    else:
        print("\nConfig looks good.")
