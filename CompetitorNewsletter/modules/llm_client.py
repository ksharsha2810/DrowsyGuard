"""
modules/llm_client.py
=======================
Thin wrapper around the internal company GPT gateway.

Works TODAY with just BASE_URL + API_KEY (config.py), using a standard
OpenAI-compatible "/chat/completions" call. If/when your team gives you
DEPLOYMENT_NAME and API_VERSION (Azure-OpenAI style gateway), this module
automatically switches request shape - NOTHING else in the codebase
(pages/AI.py, modules/prompt.py) needs to change.

Design goals
------------
- Never crash the Streamlit app if the API is unreachable or misconfigured;
  always return a structured error result the UI can display gracefully.
- Retry transient failures a small, bounded number of times.
- Centralize JSON-response parsing/validation in one place.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field

import requests

import config

logger = logging.getLogger(__name__)


@dataclass
class LLMResult:
    """Structured result of one LLM call, success or failure."""
    success: bool
    risk_level: str = "Unknown"
    likelihood_of_recall: int | None = None
    reasoning: str = ""
    potential_root_cause: str = ""
    confidence_score: int | None = None
    recommended_actions: list[str] = field(default_factory=list)
    raw_response: str = ""
    error_message: str = ""


class LLMConfigurationError(RuntimeError):
    """Raised when required credentials are missing before even attempting a call."""


def _endpoint_and_headers() -> tuple[str, dict[str, str]]:
    """
    Decide the request URL/headers based on which config fields are
    currently populated. This is the ONLY place that needs to change if
    your gateway's exact contract differs slightly - everything else
    calls generate_risk_assessment() and never touches URLs directly.
    """
    if not config.BASE_URL or not config.API_KEY:
        raise LLMConfigurationError(
            "BASE_URL and/or API_KEY are not set in config.py. "
            "Paste your credentials into config.py before using AI Risk Prediction."
        )

    base = config.BASE_URL.rstrip("/")

    if config.DEPLOYMENT_NAME and config.API_VERSION:
        # Azure-OpenAI-style endpoint (available once your team provides
        # DEPLOYMENT_NAME + API_VERSION - not required today).
        url = f"{base}/openai/deployments/{config.DEPLOYMENT_NAME}/chat/completions?api-version={config.API_VERSION}"
        headers = {"Content-Type": "application/json", "api-key": config.API_KEY}
    else:
        # Standard OpenAI-compatible endpoint - this is the path used today
        # with just BASE_URL + API_KEY.
        url = f"{base}/chat/completions"
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {config.API_KEY}"}

    return url, headers


def _parse_model_json(raw_text: str) -> dict:
    """
    Parse the model's response text into a dict, tolerating common LLM
    quirks like wrapping JSON in markdown code fences.
    """
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    cleaned = cleaned.strip()
    return json.loads(cleaned)


def generate_risk_assessment(system_prompt: str, user_prompt: str) -> LLMResult:
    """
    Send a (system_prompt, user_prompt) pair to the GPT gateway and parse
    the structured risk-assessment JSON it returns.

    Retries up to config.LLM_MAX_RETRIES times on network/timeout errors.
    Never raises - always returns an LLMResult, with success=False and an
    error_message populated on failure, so pages/AI.py can render a clean
    error state in the UI instead of crashing.
    """
    try:
        url, headers = _endpoint_and_headers()
    except LLMConfigurationError as exc:
        logger.error("LLM configuration error: %s", exc)
        return LLMResult(success=False, error_message=str(exc))

    payload = {
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": config.LLM_TEMPERATURE,
    }
    # Azure deployments infer the model from the URL path; standard
    # OpenAI-compatible gateways typically require a "model" field. Only
    # add it when we're NOT using the Azure-style deployment path.
    if not (config.DEPLOYMENT_NAME and config.API_VERSION):
        payload["model"] = "gpt-4o"  # adjust to match your gateway's model name if needed

    last_error = ""
    for attempt in range(1, config.LLM_MAX_RETRIES + 2):  # +1 initial try
        try:
            response = requests.post(
                url, headers=headers, json=payload, timeout=config.LLM_REQUEST_TIMEOUT_SECONDS
            )
            response.raise_for_status()
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            parsed = _parse_model_json(content)

            return LLMResult(
                success=True,
                risk_level=str(parsed.get("risk_level", "Unknown")),
                likelihood_of_recall=_safe_int(parsed.get("likelihood_of_recall")),
                reasoning=str(parsed.get("reasoning", "")),
                potential_root_cause=str(parsed.get("potential_root_cause", "")),
                confidence_score=_safe_int(parsed.get("confidence_score")),
                recommended_actions=list(parsed.get("recommended_actions", []) or []),
                raw_response=content,
            )

        except requests.exceptions.RequestException as exc:
            last_error = f"Network/HTTP error calling GPT gateway: {exc}"
            logger.warning("LLM call attempt %s failed: %s", attempt, last_error)
        except (KeyError, IndexError) as exc:
            last_error = f"Unexpected response shape from GPT gateway: {exc}"
            logger.error(last_error)
            break  # response shape errors won't fix themselves on retry
        except json.JSONDecodeError as exc:
            last_error = f"Model did not return valid JSON: {exc}"
            logger.error(last_error)
            break

        if attempt <= config.LLM_MAX_RETRIES:
            time.sleep(min(2 ** attempt, 8))  # simple exponential backoff

    return LLMResult(success=False, error_message=last_error or "Unknown LLM error.")


def _safe_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def test_connection() -> tuple[bool, str]:
    """
    Lightweight connectivity check used by the Home page to show a
    green/red LLM status indicator without running a full prediction.
    """
    try:
        url, headers = _endpoint_and_headers()
    except LLMConfigurationError as exc:
        return False, str(exc)

    try:
        resp = requests.post(
            url, headers=headers,
            json={
                "model": "gpt-4o",
                "messages": [{"role": "user", "content": "Reply with the single word: OK"}],
                "max_tokens": 5,
            },
            timeout=config.LLM_REQUEST_TIMEOUT_SECONDS,
        )
        if resp.status_code == 200:
            return True, "Connected successfully."
        return False, f"Gateway responded with HTTP {resp.status_code}: {resp.text[:200]}"
    except requests.exceptions.RequestException as exc:
        return False, f"Connection failed: {exc}"
