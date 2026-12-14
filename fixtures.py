"""Deterministic mock labels. No carrier branding, names, addresses or real IDs."""
import random

import barcode
from barcode.writer import ImageWriter
import cv2
import numpy as np

CONDITIONS = ("clean", "perspective", "low_contrast", "glare", "blur", "occluded")


def make_case(condition: str, seed: int) -> tuple[np.ndarray, str]:
    rng = random.Random(seed)
    value = f"DEMO-{seed:06d}"
    art = barcode.get("code128", value, writer=ImageWriter()).render({
        "module_width": 0.24, "module_height": 11, "quiet_zone": 3.0,
        "write_text": False, "dpi": 300,
    }).convert("L")
    art = np.array(art)
    base = np.full((300, 570), 222, np.uint8)
    cv2.rectangle(base, (30, 21), (540, 276), 249, -1)
    cv2.putText(base, "DEMO / NOT FOR SHIPPING", (53, 60),
                cv2.FONT_HERSHEY_SIMPLEX, 0.63, 55, 1, cv2.LINE_AA)
    cv2.line(base, (53, 76), (496, 76), 138, 1)
    y, x = 93, (base.shape[1] - art.shape[1]) // 2
    bh, bw = art.shape
    base[y:y + bh, x:x + bw] = art
    cv2.putText(base, value, (210, 252), cv2.FONT_HERSHEY_SIMPLEX,
                0.68, 55, 1, cv2.LINE_AA)
    if condition == "perspective":
        src = np.float32([[0, 0], [569, 0], [569, 299], [0, 299]])
        dst = np.float32([[rng.randrange(0, 130), 12], [555, rng.randrange(60, 190)],
                          [rng.randrange(400, 530), 285], [rng.randrange(15, 160), rng.randrange(100, 250)]])
        base = cv2.warpPerspective(base, cv2.getPerspectiveTransform(src, dst), (570, 300), borderValue=225)
    elif condition == "low_contrast":
        gain = rng.uniform(0.035, 0.16)
        light = np.linspace(105, 184, 570, dtype=np.float32)[None, :]
        noise = np.random.default_rng(seed).normal(0, 1.6, base.shape)
        base = np.clip(light + base.astype(np.float32) * gain + noise, 0, 255).astype(np.uint8)
    elif condition == "glare":
        origin = rng.randrange(x + 35, x + bw - 35)
        halo = np.exp(-0.5 * ((np.arange(570) - origin) / rng.uniform(7, 30)) ** 2)
        strength = rng.uniform(0.45, 1.0) * halo[None, :]
        base = (base * (1 - strength) + 255 * strength).astype(np.uint8)
    elif condition == "blur":
        n = rng.choice([3, 5, 7, 9, 11])
        kernel = np.ones((1, n), dtype=np.float32) / n
        base = cv2.filter2D(base, -1, kernel)
    elif condition == "occluded":
        start = x + rng.randrange(bw // 4, bw // 2)
        base[y:y + bh, start:start + bw // 3] = 248
    elif condition != "clean":
        raise ValueError(f"Unknown condition: {condition}")
    return base, value
