import io

import numpy as np
from PIL import Image, ImageOps

MIN_SIDE_PX = 120
MIN_STD = 8.0             # below this the picture is basically one flat colour
MIN_MEAN = 25.0           # almost black
MAX_MEAN = 245.0          # almost white
FACE_MIN_FRACTION = 0.12  # face must be at least 12% of the shorter side
FACE_NEIGHBORS = 6        # higher = fewer false positives

_face_cascade = None
_face_checked = False


def _load_face_cascade():
    # OpenCV is optional; without it the face check is skipped
    global _face_cascade, _face_checked
    if _face_checked:
        return _face_cascade
    _face_checked = True
    try:
        import cv2
        path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        cascade = cv2.CascadeClassifier(path)
        _face_cascade = None if cascade.empty() else cascade
    except Exception:
        _face_cascade = None
    return _face_cascade


def _has_face(gray):
    cascade = _load_face_cascade()
    if cascade is None:
        return False
    h, w = gray.shape
    min_side = int(min(h, w) * FACE_MIN_FRACTION)
    faces = cascade.detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=FACE_NEIGHBORS, minSize=(min_side, min_side)
    )
    return len(faces) > 0


def validate_photo(source):
    """Returns (True, None) if the photo looks usable, else (False, message)."""
    try:
        if isinstance(source, (bytes, bytearray)):
            source = io.BytesIO(source)
        img = Image.open(source)
        img.load()
        img = ImageOps.exif_transpose(img).convert("RGB")
    except Exception:
        return False, "This file could not be read as an image. Please upload a valid JPG or PNG photo."

    w, h = img.size
    if min(w, h) < MIN_SIDE_PX:
        return False, f"The photo is too small ({w}x{h}px). Please upload a larger photo (at least {MIN_SIDE_PX}px on each side)."

    # smaller copy keeps big photos fast
    img.thumbnail((512, 512))
    arr = np.asarray(img, dtype=np.float32)
    gray = arr.mean(axis=2)

    if float(gray.std()) < MIN_STD:
        return False, "The photo looks blank. Please upload a clear photo of your roof."
    mean = float(gray.mean())
    if mean < MIN_MEAN:
        return False, "The photo is too dark. Please take it in daylight."
    if mean > MAX_MEAN:
        return False, "The photo is overexposed (almost white). Please take it again."

    if _has_face(gray.astype(np.uint8)):
        return False, "This looks like a photo of a person, not a roof. Please upload a photo of your rooftop."

    return True, None
