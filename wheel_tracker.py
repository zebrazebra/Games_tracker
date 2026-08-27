# -*- coding: utf-8 -*-
"""
تتبع تلقائي كامل لعجلة الحظ (ليمون/بطيخ/77):
    - يلتقط الشاشة تلقائيًا عبر ADB (بدون أي تدخل يدوي)
    - يقص خلية "أحدث نتيجة" في شريط النتائج
    - يصنّفها عبر تحليل اللون (symbol_matcher.py)
    - يسجّل كل نتيجة جديدة في CSV بمجرد ظهورها

المتطلبات:
    - adb مثبت ومتصل بجهازك (راجع auto_capture_and_log.py لتفاصيل الإعداد)
    - قوالب الرموز موجودة في templates/ (lemon_clean.png, watermelon_clean.png, seven_clean.png)

قبل التشغيل، عدّل config_wheel.py:
    - STRIP_REGION: إحداثيات شريط النتائج في شاشتك (استخدم find_region.py)
    - RIGHTMOST_CELL_WIDTH_RATIO: نسبة عرض الخلية الأخيرة (أحدث نتيجة) من عرض الشريط كامل

الاستخدام:
    python wheel_tracker.py
"""

import csv
import io
import os
import subprocess
import time
import hashlib
from datetime import datetime

from PIL import Image

import config_wheel as cfg
from symbol_matcher import classify_cell


def grab_screenshot() -> Image.Image:
    result = subprocess.run(
        ["adb", "exec-out", "screencap", "-p"],
        capture_output=True,
        check=True,
    )
    return Image.open(io.BytesIO(result.stdout)).convert("RGB")


def crop_rightmost_cell(full_img: Image.Image) -> Image.Image:
    r = cfg.STRIP_REGION
    strip = full_img.crop((r["left"], r["top"], r["left"] + r["width"], r["top"] + r["height"]))
    cell_w = int(r["width"] * cfg.RIGHTMOST_CELL_WIDTH_RATIO)
    cell = strip.crop((strip.width - cell_w, 0, strip.width, strip.height))
    return cell


def image_hash(img: Image.Image) -> str:
    small = img.convert("L").resize((16, 16))
    return hashlib.md5(small.tobytes()).hexdigest()


def ensure_csv_header(path: str):
    if not os.path.exists(path):
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "symbol", "confidence"])


def append_row(path: str, timestamp: str, symbol: str, confidence: float):
    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow([timestamp, symbol, f"{confidence:.3f}"])


def check_adb_connected():
    result = subprocess.run(["adb", "devices"], capture_output=True, text=True)
    lines = [l for l in result.stdout.strip().splitlines()[1:] if l.strip()]
    if not lines:
        raise RuntimeError("لا يوجد جهاز متصل عبر ADB. شغّل 'adb devices' وتأكد من الاتصال.")
    for line in lines:
        if "unauthorized" in line:
            raise RuntimeError("الجهاز متصل لكن غير مصرّح. اقبل نافذة تصحيح USB على الهاتف.")
    print(f"جهاز متصل: {lines[0]}")


def main():
    check_adb_connected()
    ensure_csv_header(cfg.OUTPUT_CSV)
    print("بدأ تتبع عجلة الحظ تلقائيًا... اضغط Ctrl+C للإيقاف.")
    print(f"النتائج تُحفظ في: {cfg.OUTPUT_CSV}\n")

    last_hash = None
    count = 0
    symbol_counts = {"lemon": 0, "watermelon": 0, "seven": 0}

    try:
        while True:
            try:
                full_img = grab_screenshot()
            except subprocess.CalledProcessError as e:
                print(f"فشل التقاط الشاشة (سيُعاد المحاولة): {e}")
                time.sleep(cfg.POLL_INTERVAL_SECONDS)
                continue

            cell_img = crop_rightmost_cell(full_img)
            current_hash = image_hash(cell_img)

            if current_hash != last_hash:
                label, confidence = classify_cell(cell_img, min_pixels=cfg.MIN_VALID_PIXELS)

                if label is not None:
                    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    append_row(cfg.OUTPUT_CSV, ts, label, confidence)
                    count += 1
                    symbol_counts[label] += 1
                    print(f"[{ts}] نتيجة #{count}: {label} (ثقة {confidence:.2f}) "
                          f"| الإجمالي حتى الآن: {symbol_counts}")

                last_hash = current_hash

            time.sleep(cfg.POLL_INTERVAL_SECONDS)

    except KeyboardInterrupt:
        print(f"\nتم الإيقاف. إجمالي النتائج المسجلة: {count}")
        print(f"التوزيع: {symbol_counts}")


if __name__ == "__main__":
    main()
