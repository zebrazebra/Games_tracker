# -*- coding: utf-8 -*-
"""
التقاط تلقائي بالكامل لنتائج اللعبة باستخدام ADB (Android Debug Bridge).
لا يحتاج منك أخذ أي لقطة شاشة يدويًا - كل شيء آلي.

المتطلبات:
    - على الكمبيوتر: أداة adb مثبتة (تأتي مع Android Platform Tools)
    - أو على الهاتف نفسه داخل Termux: pkg install android-tools
    - الهاتف موصول عبر USB (تصحيح USB مفعّل) أو Wireless Debugging مُقترن

طريقة التحقق أن كل شيء جاهز:
    adb devices
    (يجب أن يظهر جهازك في القائمة بحالة "device" وليس "unauthorized")

قبل التشغيل، اعرف أبعاد شاشة هاتفك:
    adb shell wm size
    (مثال ناتج: Physical size: 1080x2340)
    استخدم هذه القيم لتحديد REGION الصحيحة في config.py

الاستخدام:
    python auto_capture_and_log.py
"""

import csv
import io
import os
import subprocess
import time
import hashlib
from datetime import datetime

import pytesseract
from PIL import Image

import config


def grab_screenshot() -> Image.Image:
    """
    يلتقط لقطة شاشة كاملة من الهاتف عبر ADB مباشرة إلى الذاكرة
    (exec-out يتجنب مشاكل تحويل نهايات الأسطر التي تحدث مع 'adb shell').
    """
    result = subprocess.run(
        ["adb", "exec-out", "screencap", "-p"],
        capture_output=True,
        check=True,
    )
    return Image.open(io.BytesIO(result.stdout)).convert("RGB")


def crop_region(img: Image.Image) -> Image.Image:
    """يقص المنطقة المحددة في config.py (REGION) من الصورة الكاملة."""
    r = config.REGION
    box = (r["left"], r["top"], r["left"] + r["width"], r["top"] + r["height"])
    return img.crop(box)


def image_hash(img: Image.Image) -> str:
    small = img.convert("L").resize((32, 32))
    return hashlib.md5(small.tobytes()).hexdigest()


def ensure_csv_header(path: str):
    if not os.path.exists(path):
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "raw_text", "outcome_class"])


def append_row(path: str, timestamp: str, raw_text: str, outcome_class):
    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow([timestamp, raw_text, outcome_class if outcome_class is not None else ""])


def check_adb_connected():
    result = subprocess.run(["adb", "devices"], capture_output=True, text=True)
    lines = [l for l in result.stdout.strip().splitlines()[1:] if l.strip()]
    if not lines:
        raise RuntimeError(
            "لا يوجد جهاز متصل عبر ADB. شغّل 'adb devices' وتأكد أن الهاتف ظاهر وحالته 'device'."
        )
    for line in lines:
        if "unauthorized" in line:
            raise RuntimeError(
                "الجهاز متصل لكن غير مصرّح. افتح الهاتف واقبل نافذة 'السماح بتصحيح USB' التي تظهر عليه."
            )
    print(f"جهاز متصل: {lines[0]}")


def main():
    check_adb_connected()
    ensure_csv_header(config.OUTPUT_CSV)
    print("بدأ الالتقاط التلقائي الكامل... اضغط Ctrl+C للإيقاف.")
    print(f"النتائج تُحفظ في: {config.OUTPUT_CSV}\n")

    last_hash = None
    count = 0

    try:
        while True:
            try:
                full_img = grab_screenshot()
            except subprocess.CalledProcessError as e:
                print(f"فشل التقاط الشاشة (سيُعاد المحاولة): {e}")
                time.sleep(config.POLL_INTERVAL_SECONDS)
                continue

            region_img = crop_region(full_img)
            current_hash = image_hash(region_img)

            if current_hash != last_hash:
                raw_text = pytesseract.image_to_string(
                    region_img, lang=config.OCR_LANG
                ).strip()

                if raw_text:
                    outcome_class = config.classify_outcome(raw_text)
                    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    append_row(config.OUTPUT_CSV, ts, raw_text, outcome_class)
                    count += 1
                    print(f"[{ts}] نتيجة #{count}: {raw_text!r} (تصنيف: {outcome_class})")

                last_hash = current_hash

            time.sleep(config.POLL_INTERVAL_SECONDS)

    except KeyboardInterrupt:
        print(f"\nتم الإيقاف. إجمالي النتائج المسجلة: {count}")


if __name__ == "__main__":
    main()
