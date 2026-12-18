# GoldMaster Computer Vision — Build 1.1

A beginner-friendly screenshot-analysis prototype for MetaTrader 5 and TradingView chart images.

## What Build 1.0 does

- Accepts PNG/JPG chart screenshots.
- Validates image files and dimensions.
- Uses OpenCV for preliminary color and connected-component diagnostics.
- Optionally sends the screenshot to Gemini Vision for qualitative chart interpretation.
- Produces a JSON report with directional bias, evidence and uncertainties.
- Build 1.1: applies the Trend-to-Trend Institutional Master Engine V6.1 rules (`backend/rules/t2t_master_engine_v61.md`) as the Gemini system prompt.
- Enforces the 7 mandatory entry gates and the fixed 100-point evidence score in code (`backend/signal_engine.py`). Missing evidence is never treated as confirmation; any failed gate gives WAIT — NO TRADE.
- Shows BUY and SELL scenarios as POTENTIAL zones only; an entry is shown only when every gate is CONFIRMED and the price is VERIFIED. The app never places orders.

To edit the rules, change the markdown file; no code change needed.

## What it does NOT do

- It does not connect to MT5 or TradingView accounts.
- It does not receive live market data.
- It does not reconstruct reliable OHLC data from pixels.
- It does not calculate verified entry, stop-loss or take-profit levels.
- It does not place, modify or close orders.
- The preliminary OpenCV regions are not a validated candlestick detector.

## 1. Install Python

Install Python 3.11 or 3.12 from https://www.python.org/downloads/.
On Windows, enable **Add Python to PATH** during installation.

## 2. Extract the ZIP

Extract `GoldMaster_CV_Build1.zip`, then open the `GoldMaster_CV` folder in VS Code.

## 3. Create a virtual environment

Open the VS Code terminal in the project folder:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If `py -3.11` is unavailable, use `python -m venv .venv`.

## 4. Configure Gemini (optional)

Copy `.env.example` to a new file named `.env`.
Add your Gemini API key:

```env
GEMINI_API_KEY=your_actual_key_here
GEMINI_MODEL=gemini-2.5-flash
MAX_UPLOAD_MB=10
```

Keep `.env` private. Never share it, upload it to GitHub, or put the API key in frontend code.
You can run the application without a key by unchecking Gemini Vision in the sidebar.

## 5. Start GoldMaster

```powershell
streamlit run app.py
```

Streamlit will print a local address, usually `http://localhost:8501`.
Open it in your browser, upload an MT5 or TradingView screenshot, select the chart labels, and click **Analyze chart**.

## 6. Run tests

```powershell
pytest -q
```

## Troubleshooting

- `streamlit is not recognized`: activate `.venv`, then run `python -m streamlit run app.py`.
- Gemini API error: check the API key, model availability, internet connection and API quota.
- No Gemini key: disable Gemini Vision; OpenCV diagnostics still run.
- Image rejected: use a clear PNG/JPG screenshot at least 300 × 200 pixels.
- Upload is blurry: capture the chart at a higher resolution with visible candles and price scale.

## Development roadmap

1. Build 1.0: screenshot upload, OpenCV diagnostics, optional Gemini interpretation.
2. Build 1.1: OCR for visible symbol, timeframe and price-axis labels; manual calibration checks.
3. Build 1.2: trained candle/object detector with labelled chart datasets.
4. Build 2.0: MT5 OHLC data bridge for verification and multi-timeframe analysis.
5. Build 3.0: backtesting, signal scoring and a validated trade-plan module.

Do not use generated visual interpretations as a substitute for verified market data or risk controls.
