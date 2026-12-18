from backend.signal_engine import build_final_report, GATE_KEYS

CV = {"image_width": 640, "image_height": 480, "green_pixel_ratio": 1,
      "red_pixel_ratio": 1, "candlestick_like_regions": 10, "limitations": "test"}


def _ai(statuses=None, **extra):
    statuses = statuses or {}
    ai = {
        "directional_bias": "BUY", "primary_direction": "BUY",
        "suggested_classification": "CONFIRMED SETUP",
        "data_quality": {"chart_readable": True, "price_status": "VERIFIED"},
        "gates": {k: {"status": statuses.get(k, "CONFIRMED"), "note": ""} for k in GATE_KEYS},
        "evidence_scores": {"htf_alignment": 15, "market_structure": 18, "liquidity": 14,
                            "entry_zone": 13, "candle_close": 14, "retest": 9, "rr_and_sl": 9},
        "buy_scenario": {"potential_entry_zone": "2000", "sl": "1995", "tp1": "2010"},
    }
    ai.update(extra)
    return ai


def _report(ai):
    return build_final_report("XAUUSD", "M5", "MetaTrader 5", {}, CV, ai)


def test_app_never_executes_even_when_confirmed():
    r = _report(_ai())
    assert r["decision"] == "CONFIRMED BUY"
    assert r["trade_plan"]["execution_allowed"] is False


def test_one_failed_gate_blocks_entry():
    r = _report(_ai({"retest": "NOT CONFIRMED"}))
    assert r["classification"] == "POTENTIAL SETUP"
    assert r["trade_plan"]["entry"] is None and r["trade_plan"]["stop_loss"] is None


def test_missing_gates_are_unavailable_not_confirmed():
    r = _report({"directional_bias": "BUY", "suggested_classification": "CONFIRMED SETUP",
                 "data_quality": {"chart_readable": True, "price_status": "VERIFIED"}})
    assert all(g["status"] == "UNAVAILABLE" for g in r["gates"].values())
    assert r["trade_plan"]["entry"] is None


def test_estimated_price_cannot_confirm():
    ai = _ai(); ai["data_quality"]["price_status"] = "ESTIMATED"
    assert _report(ai)["classification"] != "CONFIRMED SETUP"


def test_unreadable_chart_is_insufficient_data():
    ai = _ai(); ai["data_quality"]["chart_readable"] = False
    assert _report(ai)["decision"] == "INSUFFICIENT DATA"


def test_score_is_clamped_to_weights():
    ai = _ai(evidence_scores={"htf_alignment": 99, "market_structure": 99, "liquidity": 99,
                              "entry_zone": 99, "candle_close": 99, "retest": 99, "rr_and_sl": 99})
    assert _report(ai)["evidence_score"]["total"] == 100


def test_no_gemini_means_wait():
    r = build_final_report("XAUUSD", "M15", "MetaTrader 5", {}, CV)
    assert r["classification"] == "INSUFFICIENT DATA"
    assert r["trade_plan"]["entry"] is None
