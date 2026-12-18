from io import BytesIO
from PIL import Image
import pytest

from backend.image_processor import validate_and_prepare

def test_valid_png():
    image = Image.new("RGB", (640, 480), "white")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    arr, info = validate_and_prepare(buffer.getvalue())
    assert arr.shape == (480, 640, 3)
    assert info["width"] == 640

def test_invalid_image():
    with pytest.raises(ValueError):
        validate_and_prepare(b"not an image")
