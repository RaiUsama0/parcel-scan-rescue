"""Second-pass scanner for one Code 128 parcel label per image."""
from dataclasses import dataclass
from io import BytesIO

import cv2
import numpy as np
from PIL import Image, ImageOps
import zxingcpp

MAX_PIXELS = 16_000_000


@dataclass
class Scan:
    status: str
    value: str | None = None
    crop: np.ndarray | None = None


def load_photo(data: bytes) -> np.ndarray:
    with Image.open(BytesIO(data), formats=["JPEG", "PNG"]) as photo:
        if photo.width * photo.height > MAX_PIXELS:
            raise ValueError("Image is too large (limit: 16 megapixels).")
        return np.array(ImageOps.exif_transpose(photo).convert("L"))


def decode(image: np.ndarray) -> set[str]:
    results = zxingcpp.read_barcodes(
        np.ascontiguousarray(image), formats=zxingcpp.BarcodeFormat.Code128
    )
    return {code.text for code in results if code.valid and code.text}


def barcode_crops(gray: np.ndarray):
    """Propose regions with many nearby vertical edges; keep a generous margin."""
    h, w = gray.shape
    ratio = min(1.0, 1100 / max(h, w))
    small = cv2.resize(gray, None, fx=ratio, fy=ratio, interpolation=cv2.INTER_AREA)
    rows, cols = small.shape
    for angle in (0, -25, 25):
        matrix = cv2.getRotationMatrix2D((cols / 2, rows / 2), angle, 1.0)
        view = cv2.warpAffine(small, matrix, (cols, rows), borderValue=245) if angle else small
        gx = cv2.Scharr(view, cv2.CV_32F, 1, 0)
        gy = cv2.Scharr(view, cv2.CV_32F, 0, 1)
        edges = cv2.convertScaleAbs(np.maximum(np.abs(gx) - 0.65 * np.abs(gy), 0))
        edges = cv2.blur(edges, (7, 5))
        _, mask = cv2.threshold(edges, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 29), np.uint8))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:4]:
            (cx, cy), (rw, rh), tilt = cv2.minAreaRect(contour)
            if rw < rh:
                rw, rh = rh, rw
                tilt += 90
            tilt = (tilt + 90) % 180 - 90
            if rw < 48 or rh < 10 or not 1.25 <= rw / rh <= 12 or abs(tilt) > 35:
                continue
            # Resample from the original image to preserve fine bars.
            centre = cv2.transform(
                np.array([[[cx, cy]]], np.float32), cv2.invertAffineTransform(matrix)
            )[0, 0] / ratio
            out_w, out_h = int(rw / ratio * 1.36), int(rh / ratio * 1.32)
            rect = cv2.getRotationMatrix2D(tuple(map(float, centre)), angle + tilt, 1)
            rect[:, 2] += np.array([out_w / 2, out_h / 2]) - centre
            yield cv2.warpAffine(gray, rect, (out_w, out_h), borderValue=245)


def scan(gray: np.ndarray) -> Scan:
    direct = decode(gray)
    if len(direct) > 1:
        return Scan("multiple")
    if direct:
        return Scan("direct", next(iter(direct)))

    hits: dict[str, np.ndarray] = {}
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
    candidates = [*barcode_crops(gray), gray]
    for candidate in candidates:
        if min(candidate.shape) < 3:
            continue
        variants = [candidate, clahe.apply(candidate)]
        low, high = np.percentile(candidate, (5, 95))
        if high > low + 2:
            variants.append(np.clip((candidate.astype(np.float32) - low) * 255 /
                                    (high - low), 0, 255).astype(np.uint8))
        for variant in variants:
            for value in decode(variant):
                hits.setdefault(value, variant)
            if len(hits) > 1:
                return Scan("multiple")
    if hits:
        value, crop = next(iter(hits.items()))
        return Scan("rescued", value, crop)
    return Scan("no_read")
