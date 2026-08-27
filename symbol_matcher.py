# -*- coding: utf-8 -*-
"""
تصنيف رموز اللعبة (ليمون / بطيخ / 77) بالاعتماد على تحليل اللون السائد،
بعد استبعاد ألوان الخلفية (الأزرق الدائري أو الرمادي المعدني).
أكثر متانة من مطابقة الصورة الخام لأنه لا يتأثر بتصميم إطار الخلية.
"""

import cv2
import numpy as np
from PIL import Image

# نطاقات اللون المميزة لكل رمز في مقياس OpenCV HSV (H: 0-179)
YELLOW_RANGE = (15, 35)      # الليمون
RED_RANGES = [(0, 10), (170, 180)]  # البطيخ (الأحمر يلف حول 0/180)
BACKGROUND_HUE_RANGE = (95, 130)    # الخلفية الزرقاء - تُستبعد دائمًا

MIN_SATURATION = 80
MIN_VALUE = 60


def _pil_to_hsv(img: Image.Image) -> np.ndarray:
    arr = np.array(img.convert("RGB"))
    return cv2.cvtColor(arr, cv2.COLOR_RGB2HSV)


def _ratio_in_range(hue: np.ndarray, mask: np.ndarray, lo: int, hi: int) -> float:
    total = mask.sum()
    if total == 0:
        return 0.0
    in_range = mask & (hue >= lo) & (hue < hi)
    return float(in_range.sum()) / float(total)


def classify_cell(cell_img: Image.Image, min_pixels: int = 200, threshold: float = 0.30):
    """
    يصنّف صورة خلية واحدة إلى 'lemon' أو 'watermelon' أو 'seven'.
    يرجع (label, confidence) أو (None, 0.0) لو البيانات غير كافية.
    threshold: أدنى نسبة لون مسيطر لاعتبار التصنيف ليمون/بطيخ (قابل للتعديل من الـ dashboard).
    """
    hsv = _pil_to_hsv(cell_img)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]

    valid_mask = (
        (s > MIN_SATURATION)
        & (v > MIN_VALUE)
        & ~((h >= BACKGROUND_HUE_RANGE[0]) & (h < BACKGROUND_HUE_RANGE[1]))
    )

    if valid_mask.sum() < min_pixels:
        return None, 0.0

    yellow_ratio = _ratio_in_range(h, valid_mask, *YELLOW_RANGE)
    red_ratio = sum(_ratio_in_range(h, valid_mask, lo, hi) for lo, hi in RED_RANGES)

    if yellow_ratio >= threshold and yellow_ratio > red_ratio:
        return "lemon", yellow_ratio
    if red_ratio >= threshold and red_ratio > yellow_ratio:
        return "watermelon", red_ratio

    seven_confidence = 1.0 - max(yellow_ratio, red_ratio)
    return "seven", seven_confidence


if __name__ == "__main__":
    import os
    TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "templates")
    for name, filename in [
        ("lemon", "lemon_clean.png"),
        ("watermelon", "watermelon_clean.png"),
        ("seven", "seven_clean.png"),
    ]:
        img = Image.open(os.path.join(TEMPLATES_DIR, filename))
        label, conf = classify_cell(img)
        print(f"اختبار {name}: تم التعرف عليه كـ '{label}' بثقة {conf:.3f}")
