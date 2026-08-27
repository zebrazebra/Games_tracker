# -*- coding: utf-8 -*-
"""
محرك تتبع عجلة الحظ - يعمل في خيط خلفي (background thread)،
يوفر حالة حية (آخر خلية ملتقطة، النتائج، الإحصاء) لواجهة الـ Dashboard.
"""

import csv
import io
import os
import sys
import re
import subprocess
import threading
import time
import hashlib
from datetime import datetime

# مجلد game_tracker (الأب لمجلد dashboard) يحتوي config_wheel.py و symbol_matcher.py
PARENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

from PIL import Image
from scipy import stats as scipy_stats

import config_wheel as cfg
from symbol_matcher import classify_cell

CONFIG_PATH = os.path.join(PARENT_DIR, "config_wheel.py")

# النسب المعلنة من اللعبة نفسها (من نافذة "سجل اليانصيب")
DECLARED_PERCENTAGES = {"watermelon": 0.40, "seven": 0.16, "lemon": 0.44}

SYMBOL_LABELS_AR = {"lemon": "ليمون", "watermelon": "بطيخ", "seven": "77"}


def grab_screenshot() -> Image.Image:
    result = subprocess.run(
        ["adb", "exec-out", "screencap", "-p"],
        capture_output=True,
        check=True,
        timeout=10,
    )
    return Image.open(io.BytesIO(result.stdout)).convert("RGB")


def image_hash(img: Image.Image) -> str:
    small = img.convert("L").resize((16, 16))
    return hashlib.md5(small.tobytes()).hexdigest()


class WheelTrackerEngine:
    def __init__(self):
        self.lock = threading.Lock()
        self.running = False
        self.thread = None
        self.results = []  # [{ "timestamp": ..., "symbol": ..., "confidence": ... }, ...]
        self.symbol_counts = {"lemon": 0, "watermelon": 0, "seven": 0}
        self.last_cell_png = None
        self.last_hash = None
        self.last_error = None
        self.adb_connected = False

        self._ensure_csv_header()
        self._load_existing_csv()

    # ---------- إدارة CSV ----------
    def _csv_path(self):
        path = cfg.OUTPUT_CSV
        if not os.path.isabs(path):
            path = os.path.join(PARENT_DIR, path)
        return path

    def _ensure_csv_header(self):
        path = self._csv_path()
        if not os.path.exists(path):
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(["timestamp", "symbol", "confidence"])

    def _load_existing_csv(self):
        path = self._csv_path()
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                sym = row.get("symbol")
                if sym in self.symbol_counts:
                    self.symbol_counts[sym] += 1
                    self.results.append(row)

    def _append_csv(self, timestamp, symbol, confidence):
        with open(self._csv_path(), "a", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow([timestamp, symbol, f"{confidence:.3f}"])

    # ---------- التحكم ----------
    def check_adb(self):
        try:
            result = subprocess.run(
                ["adb", "devices"], capture_output=True, text=True, timeout=5
            )
            lines = [l for l in result.stdout.strip().splitlines()[1:] if l.strip()]
            connected = any("unauthorized" not in l for l in lines) and len(lines) > 0
            self.adb_connected = connected
            return connected, result.stdout
        except Exception as e:
            self.adb_connected = False
            return False, str(e)

    def start(self):
        with self.lock:
            if self.running:
                return
            self.running = True
            self.last_error = None
            self.thread = threading.Thread(target=self._loop, daemon=True)
            self.thread.start()

    def stop(self):
        with self.lock:
            self.running = False

    def _loop(self):
        while True:
            with self.lock:
                if not self.running:
                    break
                region = dict(cfg.CELL_REGION)
                threshold = cfg.DOMINANT_THRESHOLD
                poll_interval = cfg.POLL_INTERVAL_SECONDS
                min_pixels = cfg.MIN_VALID_PIXELS

            try:
                full_img = grab_screenshot()
            except Exception as e:
                with self.lock:
                    self.last_error = f"فشل التقاط الشاشة: {e}"
                time.sleep(poll_interval)
                continue

            cell_img = full_img.crop((
                region["left"], region["top"],
                region["left"] + region["width"], region["top"] + region["height"],
            ))

            buf = io.BytesIO()
            cell_img.save(buf, format="PNG")
            cell_png = buf.getvalue()
            current_hash = image_hash(cell_img)

            with self.lock:
                self.last_cell_png = cell_png

            if current_hash != self.last_hash:
                label, confidence = classify_cell(cell_img, min_pixels=min_pixels, threshold=threshold)
                if label is not None:
                    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    self._append_csv(ts, label, confidence)
                    with self.lock:
                        self.results.append({"timestamp": ts, "symbol": label, "confidence": f"{confidence:.3f}"})
                        self.symbol_counts[label] += 1
                        self.last_hash = current_hash
                else:
                    with self.lock:
                        self.last_hash = current_hash

            time.sleep(poll_interval)

    # ---------- لقطة كاملة للمعايرة ----------
    def capture_full_screenshot_png(self):
        img = grab_screenshot()
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue(), img.size

    # ---------- الحالة للواجهة ----------
    def get_status(self):
        with self.lock:
            total = sum(self.symbol_counts.values())
            counts = dict(self.symbol_counts)
            last_result = self.results[-1] if self.results else None
            region = dict(cfg.CELL_REGION)
            threshold = cfg.DOMINANT_THRESHOLD
            poll_interval = cfg.POLL_INTERVAL_SECONDS
            running = self.running
            error = self.last_error

        chi_square = None
        p_value = None
        if total >= 10:
            observed = [counts["watermelon"], counts["seven"], counts["lemon"]]
            expected = [
                total * DECLARED_PERCENTAGES["watermelon"],
                total * DECLARED_PERCENTAGES["seven"],
                total * DECLARED_PERCENTAGES["lemon"],
            ]
            chi2, p = scipy_stats.chisquare(f_obs=observed, f_exp=expected)
            chi_square = round(float(chi2), 3)
            p_value = round(float(p), 4)

        percentages = {}
        for sym, count in counts.items():
            percentages[sym] = round((count / total) * 100, 1) if total > 0 else 0.0

        return {
            "running": running,
            "adb_connected": self.adb_connected,
            "error": error,
            "total": total,
            "counts": counts,
            "percentages": percentages,
            "declared_percentages": {k: v * 100 for k, v in DECLARED_PERCENTAGES.items()},
            "last_result": last_result,
            "chi_square": chi_square,
            "p_value": p_value,
            "region": region,
            "threshold": threshold,
            "poll_interval": poll_interval,
            "labels_ar": SYMBOL_LABELS_AR,
        }

    def get_recent_results(self, limit=50):
        with self.lock:
            return list(self.results[-limit:])[::-1]

    def get_last_cell_png(self):
        with self.lock:
            return self.last_cell_png

    # ---------- تحديث الإعدادات (يُكتب في config_wheel.py مباشرة) ----------
    def update_region(self, top, left, width, height):
        self._patch_config_dict("CELL_REGION", {
            "top": int(top), "left": int(left), "width": int(width), "height": int(height)
        })
        cfg.CELL_REGION = {"top": int(top), "left": int(left), "width": int(width), "height": int(height)}
        with self.lock:
            self.last_hash = None  # فرض إعادة تصنيف عند أول التقاطة بعد التغيير

    def update_threshold(self, threshold: float):
        self._patch_config_scalar("DOMINANT_THRESHOLD", float(threshold))
        cfg.DOMINANT_THRESHOLD = float(threshold)

    def update_poll_interval(self, seconds: float):
        self._patch_config_scalar("POLL_INTERVAL_SECONDS", float(seconds))
        cfg.POLL_INTERVAL_SECONDS = float(seconds)

    def _patch_config_dict(self, var_name, new_dict):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            content = f.read()
        pattern = re.compile(rf"{var_name}\s*=\s*\{{[^}}]*\}}", re.MULTILINE)
        replacement = (
            f"{var_name} = {{\n"
            f'    "top": {new_dict["top"]},\n'
            f'    "left": {new_dict["left"]},\n'
            f'    "width": {new_dict["width"]},\n'
            f'    "height": {new_dict["height"]},\n'
            f"}}"
        )
        new_content = pattern.sub(replacement, content, count=1)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            f.write(new_content)

    def _patch_config_scalar(self, var_name, value):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            content = f.read()
        pattern = re.compile(rf"^{var_name}\s*=\s*.+$", re.MULTILINE)
        new_content = pattern.sub(f"{var_name} = {value}", content, count=1)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            f.write(new_content)

    def reset_data(self):
        with self.lock:
            self.results = []
            self.symbol_counts = {"lemon": 0, "watermelon": 0, "seven": 0}
            self.last_hash = None
        with open(self._csv_path(), "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "symbol", "confidence"])


engine = WheelTrackerEngine()
