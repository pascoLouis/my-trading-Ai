import base64
import json
from pathlib import Path

import requests

from backend.config import GEMINI_API_KEY, GEMINI_MODEL

RULES_PATH = Path(__file__).parent / "rules" / "t2t_master_engine_v61.md"

OUTPUT_SPEC = """
You are the chart-reading engine inside GoldMaster. Apply the rule set above to the
supplied screenshot. The selected symbol/timeframe are user-provided labels, not proof
that the screenshot displays them. A single screenshot cannot prove a candle has closed
or that a retest has completed unless that is clearly visible.

Return ONLY valid JSON with exactly this structure (no markdown):
{
  "observed_trend": "UPTREND | DOWNTREND | RANGE | UNCLEAR",
  "market_structure": "brief observation or UNCLEAR",
  "liquidity_observations": "brief observation or UNAVAILABLE",
  "pd_array_observations": "brief observation (OB/FVG/supply/demand) or UNAVAILABLE",
  "directional_bias": "BUY | SELL | NEUTRAL | UNAVAILABLE",
  "confidence": "LOW | MEDIUM | HIGH",
  "evidence": ["concise visible evidence"],
  "uncertainties": ["what cannot be verified from this image"],

  "data_quality": {
    "chart_readable": true,
    "visible_symbol": "text or UNAVAILABLE",
    "visible_timeframe": "text or UNAVAILABLE",
    "current_price": "number as text or UNAVAILABLE",
    "price_status": "VERIFIED | ESTIMATED | UNAVAILABLE",
    "timestamp": "text or UNAVAILABLE"
  },
  "gates": {
    "htf_alignment":          {"status": "CONFIRMED | NOT CONFIRMED | UNAVAILABLE", "note": "..."},
    "liquidity_event":        {"status": "...", "note": "..."},
    "structure_confirmation": {"status": "...", "note": "..."},
    "retest":                 {"status": "...", "note": "..."},
    "m5_candle_close":        {"status": "...", "note": "..."},
    "structural_sl":          {"status": "...", "note": "..."},
    "risk_reward":            {"status": "...", "note": "..."}
  },
  "evidence_scores": {
    "htf_alignment": 0, "market_structure": 0, "liquidity": 0, "entry_zone": 0,
    "candle_close": 0, "retest": 0, "rr_and_sl": 0
  },
  "buy_scenario":  {"setup_type": "", "potential_entry_zone": "", "required_confirmation": "",
                    "structural_invalidation": "", "sl": "", "tp1": "", "tp2": "", "tp3": "",
                    "status": "POTENTIAL | INVALID | WAIT | MISSED | UNAVAILABLE"},
  "sell_scenario": {"setup_type": "", "potential_entry_zone": "", "required_confirmation": "",
                    "structural_invalidation": "", "sl": "", "tp1": "", "tp2": "", "tp3": "",
                    "status": "POTENTIAL | INVALID | WAIT | MISSED | UNAVAILABLE"},
  "primary_direction": "BUY | SELL | NONE",
  "suggested_classification": "CONFIRMED SETUP | POTENTIAL SETUP | INVALID SETUP | WAIT — NO TRADE | MISSED OPPORTUNITY | INSUFFICIENT DATA",
  "missing_confirmation": ["exactly what price action / candle close is still required"]
}

Rules for this JSON:
- Score each evidence_scores field as an integer from 0 up to its weight:
  htf_alignment<=15, market_structure<=20, liquidity<=15, entry_zone<=15,
  candle_close<=15, retest<=10, rr_and_sl<=10. Score only what is visible.
- Gate status is CONFIRMED only when the screenshot clearly shows it. Missing = UNAVAILABLE.
- Any price in a scenario that you read from the chart axis must be prefixed "ESTIMATED " unless
  it is printed as a number on the chart. Never invent prices. Use "UNAVAILABLE" if not supported.
- Scenario levels are planning zones only and are NOT executable entries.
- Never give win probabilities.
"""


def build_system_prompt():
    rules = RULES_PATH.read_text(encoding="utf-8")
    return f"{rules}\n\n=====\n{OUTPUT_SPEC}"


REQUIRED = [
    "observed_trend", "market_structure", "liquidity_observations",
    "pd_array_observations", "directional_bias", "confidence",
    "evidence", "uncertainties",
]


def analyze_with_gemini(image_bytes, symbol, timeframe, platform):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not configured. Add it to your .env file or disable Gemini Vision.")

    encoded = base64.b64encode(image_bytes).decode("ascii")
    mime_type = "image/png" if image_bytes.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
    )
    payload = {
        "system_instruction": {"parts": [{"text": build_system_prompt()}]},
        "contents": [{
            "parts": [
                {"text": f"User labels: symbol={symbol}; timeframe={timeframe}; platform={platform}. "
                         "Analyze the attached chart using the Trend-to-Trend Master Engine V6.1."},
                {"inline_data": {"mime_type": mime_type, "data": encoded}},
            ]
        }],
        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
    }

    response = requests.post(url, json=payload, timeout=120)
    if response.status_code >= 400:
        raise RuntimeError(f"Gemini API error ({response.status_code}): {response.text[:500]}")
    data = response.json()

    try:
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        result = json.loads(text)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Gemini returned an unexpected response. Try again or inspect the API response.") from exc

    for key in REQUIRED:
        if key not in result:
            raise RuntimeError(f"Gemini response is missing required field: {key}")
    return result
