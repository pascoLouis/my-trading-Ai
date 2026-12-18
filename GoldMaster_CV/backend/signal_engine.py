from datetime import datetime, timezone

ALLOWED_BIASES = {"BUY", "SELL", "NEUTRAL", "UNAVAILABLE"}

GATE_KEYS = [
    "htf_alignment", "liquidity_event", "structure_confirmation",
    "retest", "m5_candle_close", "structural_sl", "risk_reward",
]
GATE_LABELS = {
    "htf_alignment": "Higher-timeframe alignment",
    "liquidity_event": "Liquidity event",
    "structure_confirmation": "Structure confirmation",
    "retest": "Entry-zone retest",
    "m5_candle_close": "M5 candle-close confirmation",
    "structural_sl": "Structural stop loss",
    "risk_reward": "Acceptable risk-to-reward",
}
# Fixed weights from V6.1 Section 15 (total 100)
SCORE_WEIGHTS = {
    "htf_alignment": 15, "market_structure": 20, "liquidity": 15, "entry_zone": 15,
    "candle_close": 15, "retest": 10, "rr_and_sl": 10,
}
CLASSIFICATIONS = {
    "CONFIRMED SETUP", "POTENTIAL SETUP", "INVALID SETUP",
    "WAIT — NO TRADE", "MISSED OPPORTUNITY", "INSUFFICIENT DATA",
}
VALID_GATE = {"CONFIRMED", "NOT CONFIRMED", "UNAVAILABLE"}


def normalize_gates(raw):
    """Missing or malformed gate evidence is UNAVAILABLE, never CONFIRMED."""
    raw = raw if isinstance(raw, dict) else {}
    gates = {}
    for key in GATE_KEYS:
        item = raw.get(key) if isinstance(raw.get(key), dict) else {}
        status = str(item.get("status", "UNAVAILABLE")).strip().upper()
        if status not in VALID_GATE:
            status = "UNAVAILABLE"
        gates[key] = {"label": GATE_LABELS[key], "status": status, "note": str(item.get("note", ""))}
    return gates


def compute_evidence_score(raw):
    """Clamp each category to its fixed weight and sum. Technical evidence only, not a win probability."""
    raw = raw if isinstance(raw, dict) else {}
    breakdown = {}
    for key, weight in SCORE_WEIGHTS.items():
        try:
            value = int(round(float(raw.get(key, 0))))
        except (TypeError, ValueError):
            value = 0
        breakdown[key] = max(0, min(weight, value))
    total = sum(breakdown.values())
    if total >= 90: band = "Exceptional technical evidence"
    elif total >= 80: band = "Strong technical evidence"
    elif total >= 70: band = "Moderate technical evidence"
    elif total >= 60: band = "Weak technical evidence"
    else: band = "Poor technical evidence"
    return {
        "total": total, "band": band, "breakdown": breakdown, "weights": SCORE_WEIGHTS,
        "note": "Technical evidence quality only. NOT a probability of winning.",
    }


def classify(gates, data_quality, suggested, evidence_total):
    """Only CONFIRMED SETUP can authorise an entry, and only if every gate passed."""
    all_confirmed = all(g["status"] == "CONFIRMED" for g in gates.values())
    readable = bool(data_quality.get("chart_readable"))
    price_verified = str(data_quality.get("price_status", "")).upper() == "VERIFIED"
    suggested = str(suggested or "").strip().upper().replace("-", "—")
    suggested = next((c for c in CLASSIFICATIONS if c.upper() == suggested), "WAIT — NO TRADE")

    if not readable:
        return "INSUFFICIENT DATA"
    if all_confirmed and price_verified and evidence_total >= 70 and suggested == "CONFIRMED SETUP":
        return "CONFIRMED SETUP"
    if suggested == "CONFIRMED SETUP":      # AI claimed confirmation but a gate failed -> downgrade
        return "POTENTIAL SETUP"
    return suggested


def _clean_scenario(s):
    s = s if isinstance(s, dict) else {}
    keys = ["setup_type", "potential_entry_zone", "required_confirmation",
            "structural_invalidation", "sl", "tp1", "tp2", "tp3", "status"]
    return {k: str(s.get(k, "UNAVAILABLE") or "UNAVAILABLE") for k in keys}


def build_final_report(symbol, timeframe, platform, image_info, cv_result,
                       gemini_result=None, gemini_error=None):
    ai = gemini_result or {}
    bias = str(ai.get("directional_bias", "UNAVAILABLE")).upper()
    if bias not in ALLOWED_BIASES:
        bias = "UNAVAILABLE"

    data_quality = ai.get("data_quality") if isinstance(ai.get("data_quality"), dict) else {}
    gates = normalize_gates(ai.get("gates"))
    score = compute_evidence_score(ai.get("evidence_scores"))
    classification = classify(gates, data_quality, ai.get("suggested_classification"), score["total"])

    confirmed = classification == "CONFIRMED SETUP"
    direction = str(ai.get("primary_direction", "NONE")).upper()
    if direction not in {"BUY", "SELL"}:
        confirmed = False

    failed = [g["label"] for g in gates.values() if g["status"] != "CONFIRMED"]
    missing = [str(m) for m in (ai.get("missing_confirmation") or [])]
    missing += [f"{name}: not confirmed" for name in failed if f"{name}: not confirmed" not in missing]

    if confirmed:
        decision = f"CONFIRMED {direction}"
        message = (f"{decision} — all 7 mandatory gates are CONFIRMED. Plan levels below come from the "
                   "screenshot; verify them against your live chart, spread and risk limit before placing a "
                   "manual order. This app never places trades.")
    elif classification == "INSUFFICIENT DATA":
        decision = "INSUFFICIENT DATA"
        message = "INSUFFICIENT DATA — the chart is unreadable or too unclear. Upload a clearer screenshot."
    else:
        decision = classification if classification != "POTENTIAL SETUP" else f"POTENTIAL {direction} — WAIT" if direction in {"BUY", "SELL"} else "WAIT — NO TRADE"
        message = ("WAIT — NO TRADE. Any zone shown is POTENTIAL — NOT AN EXECUTABLE ENTRY. "
                   "A missed trade is better than an unconfirmed trade.")

    buy, sell = _clean_scenario(ai.get("buy_scenario")), _clean_scenario(ai.get("sell_scenario"))
    chosen = buy if direction == "BUY" else sell if direction == "SELL" else None

    trade_plan = {
        "entry": chosen["potential_entry_zone"] if confirmed and chosen else None,
        "stop_loss": chosen["sl"] if confirmed and chosen else None,
        "take_profit_1": chosen["tp1"] if confirmed and chosen else None,
        "take_profit_2": chosen["tp2"] if confirmed and chosen else None,
        "take_profit_3": chosen["tp3"] if confirmed and chosen else None,
        "risk_percent": None,   # needs equity + contract specs; never assumed
        "lot_size": "Cannot be verified without equity, tick value, min lot and spread",
        "execution_allowed": False,  # the app never executes; manual only
        "manual_execution_only": confirmed,
    }

    return {
        "application": "GoldMaster Computer Vision",
        "version": "1.1 (Trend-to-Trend Master Engine V6.1)",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "symbol_label": symbol, "timeframe_label": timeframe, "platform_label": platform,
        "status": "SCREENSHOT_ANALYSIS_ONLY",
        "decision": decision,
        "classification": classification,
        "directional_bias": bias,
        "execution_message": message,
        "data_quality": data_quality,
        "gates": gates,
        "evidence_score": score,
        "buy_scenario": buy,
        "sell_scenario": sell,
        "missing_confirmation": missing,
        "computer_vision": cv_result,
        "visual_interpretation": ai,
        "gemini_error": gemini_error,
        "trade_plan": trade_plan,
    }
