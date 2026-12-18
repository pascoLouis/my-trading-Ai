from io import BytesIO
import numpy as np
from PIL import Image, ImageFile

ImageFile.LOAD_TRUNCATED_IMAGES = False

ALLOWED_FORMATS = {"PNG", "JPEG"}

def validate_and_prepare(raw_bytes: bytes):
    if not raw_bytes:
        raise ValueError("The uploaded file is empty.")

    try:
        image = Image.open(BytesIO(raw_bytes))
        image.verify()
        image = Image.open(BytesIO(raw_bytes)).convert("RGB")
    except Exception as exc:
        raise ValueError("This file is not a valid PNG or JPEG image.") from exc

    if image.format not in ALLOWED_FORMATS and image.format is not None:
        raise ValueError("Only PNG and JPEG images are supported.")

    width, height = image.size
    if width < 300 or height < 200:
        raise ValueError("Image is too small. Upload a chart screenshot at least 300 × 200 pixels.")
    if width > 8000 or height > 8000:
        raise ValueError("Image dimensions are too large.")

    arr = np.array(image)
    info = {"width": width, "height": height, "format": "RGB"}
    return arr, info
