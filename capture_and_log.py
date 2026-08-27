# -*- coding: utf-8 -*-
"""
أداة تتبع نتائج اللعبة عبر لقطات شاشة دورية + OCR.
تعمل محليًا على جهازك فقط أثناء لعبك اليدوي للعبة.

طريقة الاستخدام:
    1. عدّل config.py (خصوصًا REGION بعد استخدام find_region.py)
    2. تأكد من تثبيت Tesseract OCR على النظام (وليس فقط مكتبة بايثون):
       - Windows: نزّل من https://github.com/UB-Mannheim/tesseract/wiki
       - macOS:   brew install tesseract
       - Linux:   sudo apt install tesseract-ocr
    3. شغّل: python capture_and_log.py
    4. العب بشكل طبيعي، والأداة ستسجل كل نتيجة جديدة تلقائيًا
    5. أوقف بـ Ctrl+C عند الانتهاء
"""

import csv
import os
import time
import hashlib
from datetime import datetime

import mss
import pytesseract
from PIL import Image

import config


def image_hash(img: Image.Image) -> str:
    """حساب بصمة مبسطة للصورة لاكتشاف التغيّر بسرعة قبل تشغيل OCR (أخف على المعالج)."""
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


def main():
    ensure_csv_header(config.OUTPUT_CSV)
    print("بدأ التتبع... اضغط Ctrl+C للإيقاف.")
    print(f"النتائج تُحفظ في: {config.OUTPUT_CSV}")

    last_hash = None
    count = 0

    with mss.mss() as sct:
        try:
            while True:
                shot = sct.grab(config.REGION)
                img = Image.frombytes("RGB", shot.size, shot.rgb)
                current_hash = image_hash(img)

                if current_hash != last_hash:
                    # تغيّر شيء في المنطقة -> نشغّل OCR للتحقق من وجود نتيجة جديدة فعلية
                    raw_text = pytesseract.image_to_string(
                        img, lang=config.OCR_LANG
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
