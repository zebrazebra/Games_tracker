# -*- coding: utf-8 -*-
"""
أداة معايرة: تلتقط لقطة كاملة للشاشة وتحفظها كصورة،
لتتمكن من قياس إحداثيات المنطقة التي تظهر فيها نتيجة اللعبة
(افتح الصورة في أي برنامج تحرير صور وحدد المستطيل حول النتيجة،
ثم انقل القيم إلى config.py -> REGION)
"""

import mss
from datetime import datetime


def main():
    with mss.mss() as sct:
        monitor = sct.monitors[1]  # الشاشة الرئيسية
        img = sct.grab(monitor)
        filename = f"full_screen_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        mss.tools.to_png(img.rgb, img.size, output=filename)
        print(f"تم حفظ لقطة الشاشة الكاملة في: {filename}")
        print(f"أبعاد الشاشة الكاملة: العرض={monitor['width']}, الارتفاع={monitor['height']}")
        print("افتح الصورة، وحدد بالبكسل إحداثيات مستطيل صغير حول رقم/نتيجة اللعبة،")
        print("ثم عدّل القيم التالية في config.py:")
        print("  REGION = {'top': ..., 'left': ..., 'width': ..., 'height': ...}")


if __name__ == "__main__":
    main()
