import json
from datetime import datetime
from pathlib import Path

import streamlit as st

from backend.config import APP_TITLE, MAX_UPLOAD_MB
from backend.image_processor import validate_and_prepare
from backend.cv_detector import analyze_chart_image
from backend.gemini_analyzer import analyze_with_gemini
from backend.signal_engine import build_final_report

st.set_page_config(page_title=APP_TITLE, page_icon="📈", layout="wide")

st.title("📈 GOLDMASTER COMPUTER VISION")
st.caption("Build 1.1 — Trend-to-Trend Master Engine V6.1 | MT5 + TradingView")

with st.sidebar:
    st.header("Analysis settings")
    symbol = st.selectbox("Trading symbol", ["XAUUSD", "BTCUSD", "EURUSD", "GBPUSD", "OTHER"])
    timeframe = st.selectbox("Chart timeframe", ["M1", "M5", "M15", "M30", "H1", "H4", "D1", "UNKNOWN"], index=2)
    platform = st.selectbox("Chart platform", ["MetaTrader 5", "TradingView", "Other"])
    use_gemini = st.checkbox("Use Gemini Vision (requires API key)", value=True)
    st.divider()
    st.warning("Analysis only. This application does not connect to a broker or place trades.")
    st.caption(f"Maximum upload size: {MAX_UPLOAD_MB} MB")

uploaded = st.file_uploader(
    "Upload an MT5 or TradingView chart screenshot",
    type=["png", "jpg", "jpeg"],
    help="Use a clear screenshot showing the candlesticks, price scale, symbol and timeframe where possible."
)

if uploaded:
    raw = uploaded.getvalue()
    if len(raw) > MAX_UPLOAD_MB * 1024 * 1024:
        st.error(f"File is too large. Maximum size is {MAX_UPLOAD_MB} MB.")
        st.stop()

    try:
        image, image_info = validate_and_prepare(raw)
    except ValueError as exc:
        st.error(str(exc))
        st.stop()

    left, right = st.columns([1.15, 1])
    with left:
        st.subheader("Uploaded chart")
        st.image(image, use_container_width=True)
        st.caption(f"{uploaded.name} · {image_info['width']} × {image_info['height']} pixels")
    with right:
        st.subheader("Chart details")
        st.write(f"**Platform:** {platform}")
        st.write(f"**Selected symbol:** {symbol}")
        st.write(f"**Selected timeframe:** {timeframe}")
        st.info("The selected symbol and timeframe are user-provided labels. The system does not assume that the screenshot itself verifies them.")

    if st.button("🔍 Analyze chart", type="primary", use_container_width=True):
        with st.spinner("Processing screenshot with OpenCV..."):
            cv_result = analyze_chart_image(image)

        gemini_result = None
        gemini_error = None
        if use_gemini:
            with st.spinner("Requesting visual interpretation from Gemini..."):
                try:
                    gemini_result = analyze_with_gemini(raw, symbol, timeframe, platform)
                except Exception as exc:
                    gemini_error = str(exc)

        report = build_final_report(
            symbol=symbol,
            timeframe=timeframe,
            platform=platform,
            image_info=image_info,
            cv_result=cv_result,
            gemini_result=gemini_result,
            gemini_error=gemini_error,
        )

        st.session_state["last_report"] = report
        st.session_state["last_cv"] = cv_result

if "last_report" in st.session_state:
    report = st.session_state["last_report"]
    st.divider()
    st.header("GoldMaster analysis report")

    a, b, c = st.columns(3)
    a.metric("Decision", report["decision"])
    b.metric("Directional bias", report["directional_bias"])
    c.metric("Analysis status", report["status"])

    st.warning(report["execution_message"])
    st.subheader("1. Computer Vision findings")
    cv = report["computer_vision"]
    x, y, z = st.columns(3)
    x.metric("Image width", cv["image_width"])
    y.metric("Image height", cv["image_height"])
    z.metric("Candlestick-like regions", cv["candlestick_like_regions"])
    st.write(f"**Green-dominant pixels:** {cv['green_pixel_ratio']}%")
    st.write(f"**Red-dominant pixels:** {cv['red_pixel_ratio']}%")
    st.caption(cv["limitations"])

    st.subheader("2. Visual market interpretation")
    ai = report["visual_interpretation"]
    if ai:
        st.write(f"**Observed trend:** {ai.get('observed_trend', 'Unavailable')}")
        st.write(f"**Market structure:** {ai.get('market_structure', 'Unavailable')}")
        st.write(f"**Potential liquidity observations:** {ai.get('liquidity_observations', 'Unavailable')}")
        st.write(f"**Potential FVG / order block observations:** {ai.get('pd_array_observations', 'Unavailable')}")
        st.write(f"**Directional bias:** {ai.get('directional_bias', 'UNAVAILABLE')}")
        st.write(f"**Confidence:** {ai.get('confidence', 'Unavailable')}")
        st.write("**Evidence notes:**")
        for item in ai.get("evidence", []):
            st.write(f"- {item}")
        st.write("**Uncertainties:**")
        for item in ai.get("uncertainties", []):
            st.write(f"- {item}")
    else:
        st.info("Gemini interpretation was not available. OpenCV image diagnostics are still shown.")
        if report.get("gemini_error"):
            st.error(report["gemini_error"])

    st.subheader("3. Mandatory entry gates (V6.1)")
    st.write(f"**Classification:** {report['classification']}")
    icon = {"CONFIRMED": "✅", "NOT CONFIRMED": "❌", "UNAVAILABLE": "⚪"}
    for g in report["gates"].values():
        st.write(f"{icon.get(g['status'], '⚪')} **{g['label']}:** {g['status']}" + (f" — {g['note']}" if g["note"] else ""))
    if report["missing_confirmation"]:
        st.write("**Still required before any entry:**")
        for item in report["missing_confirmation"]:
            st.write(f"- {item}")

    st.subheader("4. Evidence score")
    sc = report["evidence_score"]
    st.metric("Technical evidence score", f"{sc['total']} / 100", sc["band"])
    st.caption(sc["note"])
    st.json(sc["breakdown"], expanded=False)

    st.subheader("5. BUY and SELL scenarios")
    st.caption("POTENTIAL — NOT AN EXECUTABLE ENTRY unless the classification above is CONFIRMED SETUP.")
    bcol, scol = st.columns(2)
    for col, title, key in ((bcol, "BUY scenario", "buy_scenario"), (scol, "SELL scenario", "sell_scenario")):
        with col:
            st.markdown(f"**{title}**")
            for k, v in report[key].items():
                st.write(f"- {k.replace('_', ' ').title()}: {v}")

    st.subheader("6. Trade plan")
    plan = report["trade_plan"]
    if plan["entry"]:
        st.success("All gates confirmed. Manual execution only; verify levels on your live chart.")
        st.write(f"**Entry:** {plan['entry']}")
        st.write(f"**Stop loss:** {plan['stop_loss']}")
        st.write(f"**TP1 / TP2 / TP3:** {plan['take_profit_1']} / {plan['take_profit_2']} / {plan['take_profit_3']}")
        st.write(f"**Lot size:** {plan['lot_size']}")
    else:
        st.write("**Entry / Stop loss / Take profits:** Not issued — WAIT — NO TRADE")

    st.subheader("7. Full report")
    st.json(report)
    download = json.dumps(report, indent=2).encode("utf-8")
    st.download_button(
        "Download analysis report (JSON)",
        data=download,
        file_name=f"goldmaster_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
        mime="application/json",
    )

st.divider()
st.caption("GoldMaster CV Build 1.1 · Research and decision support only · No automated execution")
