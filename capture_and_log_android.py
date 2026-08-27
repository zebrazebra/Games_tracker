# -*- coding: utf-8 -*-
"""
نسخة أندرويد (Termux) من أداة تتبع نتائج اللعبة.
بدلاً من تصوير الشاشة تلقائيًا (غير مسموح بدون روت في أندرويد)،
هذا السكريبت "يراقب" مجلد لقطات الشاشة، وكل ما تلتقط لقطة يدويًا
(بزر الصوت+الطاقة كالمعتاد)، يقرأها تلقائيًا ويسجّل النتيجة.

طريقة الاستخدام:
    1. داخل Termux:
       pkg install tesseract-ocr python
       pip install pillow pytesseract pandas scipy matplotlib
       termux-setup-storage

    2. عدّل SCREENSHOT_DIR أدناه لمسار مجلد لقطات الشاشة الفعلي عندك
       (عادة: /sdcard/Pictures/Screenshots أو /sdcard/DCIM/Screenshots
       حسب نوع الهاتف - تحقق منه يدويًا أول مرة)

    3. شغّل: python capture_and_log_android.py

    4. العب بشكل طبيعي، وكل ما تظهر نتيجة خذ لقطة شاشة عادية،
       والسكريبت سيقرأها تلقائيًا خلال ثوانٍ ويسجلها.

    5. أوقف بـ Ctrl+C
"""

import csv
import os
import time
from datetime import datetime

import pytesseract
from PIL import Image

import config

# عدّل هذا المسار حسب مجلد لقطات الشاشة في هاتفك
SCREENSHOT_DIR = "/sdcard/Pictures/Screenshots"

# (اختياري) منطقة القص داخل لقطة الشاشة الكاملة - نفس فكرة REGION في config.py
# اتركها None لو تريد قراءة الصورة كاملة بدون قص
CROP_BOX = None  # مثال: (left, top, right, bottom) = (100, 300, 500, 450)


def ensure_csv_header(path: str):
    if not os.path.exists(path):
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "filename", "raw_text", "outcome_class"])


def append_row(path: str, timestamp: str, filename: str, raw_text: str, outcome_class):
    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow([timestamp, filename, raw_text,
                          outcome_class if outcome_class is not None else ""])


def process_image(filepath: str):
    img = Image.open(filepath).convert("RGB")
    if CROP_BOX is not None:
        img = img.crop(CROP_BOX)
    raw_text = pytesseract.image_to_string(img, lang=config.OCR_LANG).strip()
    return raw_text


def main():
    ensure_csv_header(config.OUTPUT_CSV)

    if not os.path.isdir(SCREENSHOT_DIR):
        print(f"مجلد لقطات الشاشة غير موجود: {SCREENSHOT_DIR}")
        print("تحقق من المسار الصحيح في هاتفك وعدّله في السكريبت (SCREENSHOT_DIR)")
        return

    print(f"مراقبة المجلد: {SCREENSHOT_DIR}")
    print("خذ لقطة شاشة عادية كل ما تظهر نتيجة جديدة في اللعبة...")
    print("اضغط Ctrl+C للإيقاف.\n")

    seen_files = set(os.listdir(SCREENSHOT_DIR))
    count = 0

    try:
        while True:
            time.sleep(1.5)
            current_files = set(os.listdir(SCREENSHOT_DIR))
            new_files = current_files - seen_files

            for fname in sorted(new_files):
                if not fname.lower().endswith((".png", ".jpg", ".jpeg")):
                    continue

                filepath = os.path.join(SCREENSHOT_DIR, fname)

                # تأخير بسيط لضمان اكتمال كتابة الملف على القرص قبل قراءته
                time.sleep(0.5)

                try:
                    raw_text = process_image(filepath)
                except Exception as e:
                    print(f"تعذّرت قراءة {fname}: {e}")
                    continue

                if raw_text:
                    outcome_class = config.classify_outcome(raw_text)
                    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    append_row(config.OUTPUT_CSV, ts, fname, raw_text, outcome_class)
                    count += 1
                    print(f"[{ts}] نتيجة #{count} من {fname}: {raw_text!r} (تصنيف: {outcome_class})")

            seen_files = current_files

    except KeyboardInterrupt:
        print(f"\nتم الإيقاف. إجمالي النتائج المسجلة: {count}")


if __name__ == "__main__":
    main()
