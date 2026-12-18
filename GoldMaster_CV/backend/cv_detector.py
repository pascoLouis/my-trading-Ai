import cv2
import numpy as np

def analyze_chart_image(rgb_image):
    """
    Basic screenshot diagnostics.
    This does NOT yet identify true OHLC candles or infer price levels.
    """
    if rgb_image is None or rgb_image.size == 0:
        raise ValueError("No valid image was supplied.")

    height, width = rgb_image.shape[:2]
    hsv = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2HSV)

    # Broad color masks; chart themes differ, so treat these as visual diagnostics only.
    green_mask = cv2.inRange(hsv, np.array([35, 35, 35]), np.array([95, 255, 255]))
    red_low = cv2.inRange(hsv, np.array([0, 45, 45]), np.array([12, 255, 255]))
    red_high = cv2.inRange(hsv, np.array([168, 45, 45]), np.array([180, 255, 255]))
    red_mask = cv2.bitwise_or(red_low, red_high)

    green_ratio = round(float(np.count_nonzero(green_mask)) / (height * width) * 100, 3)
    red_ratio = round(float(np.count_nonzero(red_mask)) / (height * width) * 100, 3)

    # Find elongated, colored connected components as candle-like candidates.
    # This is deliberately a rough detector, not a trained candlestick model.
    color_mask = cv2.bitwise_or(green_mask, red_mask)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    cleaned = cv2.morphologyEx(color_mask, cv2.MORPH_OPEN, kernel)
    contours, _ = cv2.findContours(cleaned, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    candidates = 0
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        area = cv2.contourArea(contour)
        if area >= 5 and h >= 5 and w <= max(30, int(width * 0.04)):
            candidates += 1

    return {
        "image_width": int(width),
        "image_height": int(height),
        "green_pixel_ratio": green_ratio,
        "red_pixel_ratio": red_ratio,
        "candlestick_like_regions": int(candidates),
        "limitations": (
            "Color-pixel ratios and connected components are preliminary image diagnostics. "
            "They are not verified candle counts, bullish/bearish pressure, market structure, "
            "or a trading signal. Chart themes, indicators and overlays can affect them."
        ),
    }
