# -*- coding: utf-8 -*-
"""
خادم لوحة المراقبة (Dashboard) لعجلة الحظ.
شغّله بـ: python app.py
ثم افتح المتصفح على: http://127.0.0.1:5050
"""

import io
from flask import Flask, jsonify, request, send_file, render_template, Response

from tracker_engine import engine

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/status")
def api_status():
    return jsonify(engine.get_status())


@app.route("/api/results")
def api_results():
    limit = int(request.args.get("limit", 50))
    return jsonify(engine.get_recent_results(limit=limit))


@app.route("/api/cell_image")
def api_cell_image():
    png = engine.get_last_cell_png()
    if png is None:
        return Response(status=204)
    return send_file(io.BytesIO(png), mimetype="image/png")


@app.route("/api/full_screenshot")
def api_full_screenshot():
    try:
        png, size = engine.capture_full_screenshot_png()
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    resp = send_file(io.BytesIO(png), mimetype="image/png")
    resp.headers["X-Image-Width"] = str(size[0])
    resp.headers["X-Image-Height"] = str(size[1])
    return resp


@app.route("/api/start", methods=["POST"])
def api_start():
    connected, info = engine.check_adb()
    if not connected:
        return jsonify({"ok": False, "error": "لا يوجد جهاز متصل عبر ADB", "details": info}), 400
    engine.start()
    return jsonify({"ok": True})


@app.route("/api/stop", methods=["POST"])
def api_stop():
    engine.stop()
    return jsonify({"ok": True})


@app.route("/api/reset", methods=["POST"])
def api_reset():
    engine.reset_data()
    return jsonify({"ok": True})


@app.route("/api/config/region", methods=["POST"])
def api_update_region():
    data = request.get_json()
    engine.update_region(data["top"], data["left"], data["width"], data["height"])
    return jsonify({"ok": True})


@app.route("/api/config/threshold", methods=["POST"])
def api_update_threshold():
    data = request.get_json()
    engine.update_threshold(data["threshold"])
    return jsonify({"ok": True})


@app.route("/api/config/poll_interval", methods=["POST"])
def api_update_poll_interval():
    data = request.get_json()
    engine.update_poll_interval(data["seconds"])
    return jsonify({"ok": True})


@app.route("/api/check_adb")
def api_check_adb():
    connected, info = engine.check_adb()
    return jsonify({"connected": connected, "details": info})


@app.route("/api/export")
def api_export():
    path = engine._csv_path()
    return send_file(path, mimetype="text/csv", as_attachment=True, download_name="game_results.csv")


if __name__ == "__main__":
    print("لوحة المراقبة تعمل على: http://127.0.0.1:5050")
    app.run(host="127.0.0.1", port=5050, debug=False, threaded=True)
