#!/usr/bin/env python3
"""ZelCTF Translator GUI — Clickteam Fusion → GameMaker Studio 2."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import traceback
import uuid
import zipfile
from pathlib import Path

from flask import Flask, jsonify, request, send_file, send_from_directory

from converter.ccn_assets import extract_assets
from converter.gms2_writer import write_gms2_project

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
WORK = ROOT / "work"
WORK.mkdir(exist_ok=True)

app = Flask(__name__, static_folder=str(STATIC), static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 512 * 1024 * 1024

JOBS: dict[str, dict] = {}


@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.post("/api/convert")
def convert():
    if "file" not in request.files:
        return jsonify({"ok": False, "error": "Файл не выбран"}), 400
    f = request.files["file"]
    if not f.filename:
        return jsonify({"ok": False, "error": "Пустое имя файла"}), 400

    game_name = (request.form.get("name") or Path(f.filename).stem).strip() or "ConvertedGame"
    target = request.form.get("target") or "gms2"
    job_id = uuid.uuid4().hex[:12]
    job_dir = WORK / job_id
    job_dir.mkdir(parents=True)
    src_path = job_dir / Path(f.filename).name
    f.save(src_path)

    try:
        assets = extract_assets(src_path, job_dir / "extracted")
        out_dir = job_dir / "output"
        project_name = write_gms2_project(
            out_dir=out_dir,
            game_name=game_name,
            assets=assets,
            source_name=f.filename,
        )
        zip_path = job_dir / f"{project_name}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in out_dir.rglob("*"):
                if p.is_file():
                    zf.write(p, p.relative_to(out_dir))
        JOBS[job_id] = {
            "ok": True,
            "name": project_name,
            "zip": str(zip_path),
            "stats": assets.get("stats", {}),
            "warnings": assets.get("warnings", []),
        }
        return jsonify(
            {
                "ok": True,
                "job": job_id,
                "name": project_name,
                "stats": assets.get("stats", {}),
                "warnings": assets.get("warnings", []),
                "download": f"/api/download/{job_id}",
            }
        )
    except Exception as e:
        traceback.print_exc()
        return jsonify({"ok": False, "error": str(e)}), 500


@app.get("/api/download/<job_id>")
def download(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        return jsonify({"ok": False, "error": "Задача не найдена"}), 404
    return send_file(job["zip"], as_attachment=True, download_name=f"{job['name']}.zip")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    app.run(host="0.0.0.0", port=port, debug=False)
