"""Giao diện web cục bộ — chọn template, chỉnh câu hỏi, xem trước, render video.

Chạy:   python app.py
Mở:     http://127.0.0.1:5050
"""
from __future__ import annotations

import io
import json
import re
import threading
import uuid
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, send_file, url_for

from demo2kid import assets as assetlib
from demo2kid import templates as templates_pkg
from demo2kid import video as videolib
from demo2kid import widgets as w
from demo2kid.timeline import QUESTION_DURATION

ROOT = Path(__file__).resolve().parent
DECKS_DIR = ROOT / "decks"
OUT_DIR = ROOT / "out"
PREVIEW_DIR = OUT_DIR / "webui_preview"
VIDEO_DIR = OUT_DIR / "video"
for d in (DECKS_DIR, PREVIEW_DIR, VIDEO_DIR):
    d.mkdir(parents=True, exist_ok=True)

app = Flask(__name__, template_folder="webui/templates", static_folder="webui/static")

TEMPLATE_META = {
    "fill_blank": {
        "label": "Điền chỗ trống",
        "desc": "Câu có một chỗ trống, chọn 1 trong 2 đáp án. Ví dụ: Can / Can't.",
        "emoji": "✏️",
    },
    "image_prompt": {
        "label": "Đây là con gì?",
        "desc": "Hình to làm đề bài, chọn 1 trong 4 đáp án chữ xếp lưới 2×2.",
        "emoji": "🖼️",
    },
}

QUESTION_SCHEMA = {
    "fill_blank": {
        "text_field": "text", "text_label": "Câu hỏi (dùng ___ làm chỗ trống)",
        "text_placeholder": "A cat ___ jump.",
        "n_options": 2,
        "default": {
            "text": "A cat ___ jump.", "options": ["can", "can't"], "answer": "can",
            "emoji": "🐱", "scene": "grass", "props": ["⭐", "🌸", "☁️", "💚"],
        },
    },
    "image_prompt": {
        "text_field": "prompt", "text_label": "Dòng dẫn (để trống dùng mặc định \"What is this?\")",
        "text_placeholder": "What is this?",
        "n_options": 4,
        "default": {
            "prompt": "What is this?", "options": ["cat", "dog", "bird", "fish"], "answer": "cat",
            "emoji": "🐱", "scene": "grass", "props": ["⭐", "🌸", "☁️", "💚"],
        },
    },
}

SCENES = ["sky", "water", "grass", "sand"]
SCENE_LABELS = {"sky": "Trời", "water": "Nước", "grass": "Cỏ", "sand": "Cát"}


# ---------------------------------------------------------------- tiện ích
def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
    return s or "bo-de"


def deck_path_for(slug: str) -> Path:
    return DECKS_DIR / f"{slug}.json"


def load_deck(slug: str) -> dict:
    return json.loads(deck_path_for(slug).read_text(encoding="utf-8"))


def save_deck(slug: str, deck: dict) -> None:
    deck_path_for(slug).write_text(json.dumps(deck, ensure_ascii=False, indent=2), encoding="utf-8")


def list_decks() -> list[dict]:
    out = []
    for p in sorted(DECKS_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        n = len(d.get("questions", []))
        out.append({
            "slug": p.stem,
            "title": d.get("title", p.stem),
            "template": d.get("template", "fill_blank"),
            "n": n,
            "duration": f"{n * QUESTION_DURATION / 60:.1f} phút" if n else "chưa có câu",
        })
    return out


# ---------------------------------------------------------------- trang chính
@app.route("/")
def picker():
    return render_template(
        "picker.html", templates=TEMPLATE_META, decks=list_decks(),
    )


@app.route("/thumb/<name>")
def template_thumb(name):
    tpl = templates_pkg.get(name)
    cache = PREVIEW_DIR / f"_thumb_{name}.png"
    if not cache.exists():
        img = tpl.render_blank(total=6, annotate=False, size="9:16")
        img.thumbnail((360, 640))
        img.save(cache)
    return send_file(cache, mimetype="image/png")


@app.route("/new", methods=["POST"])
def new_deck():
    template = request.form["template"]
    title = request.form.get("title", "").strip() or "Bộ đề mới"
    slug = slugify(request.form.get("slug") or title)
    base_slug, n = slug, 2
    while deck_path_for(slug).exists():
        slug = f"{base_slug}-{n}"
        n += 1
    save_deck(slug, {"title": title, "template": template, "questions": []})
    return redirect(url_for("editor", deck=slug))


@app.route("/editor")
def editor():
    slug = request.args["deck"]
    deck = load_deck(slug)
    template = deck.get("template", "fill_blank")
    schema = QUESTION_SCHEMA[template]
    return render_template(
        "editor.html", slug=slug, deck=deck, template=template,
        template_meta=TEMPLATE_META[template], schema=schema,
        scenes=SCENES, scene_labels=SCENE_LABELS,
        question_duration=QUESTION_DURATION,
    )


@app.route("/api/delete_deck", methods=["POST"])
def api_delete_deck():
    slug = request.get_json(force=True)["slug"]
    p = deck_path_for(slug)
    if p.exists():
        p.unlink()
    return jsonify({"ok": True})


@app.route("/api/save", methods=["POST"])
def api_save():
    body = request.get_json(force=True)
    slug = body["slug"]
    save_deck(slug, {"title": body["title"], "template": body["template"], "questions": body["questions"]})
    return jsonify({"ok": True, "n": len(body["questions"])})


# ---------------------------------------------------------------- xem trước
PHASES = {
    "hien-cau-hoi": lambda: w.State(show_art=1.0, show_options=0.0, t=0.2),
    "hien-lua-chon": lambda: w.State(show_art=1.0, show_options=1.0, t=1.7),
    "dem-nguoc": lambda: w.State(show_art=1.0, show_options=1.0, countdown=2.4, countdown_total=3.0, t=3.6),
    "lo-dap-an": lambda: w.State(show_art=1.0, show_options=1.0, reveal=0.85, t=5.6),
}


@app.route("/api/preview", methods=["POST"])
def api_preview():
    body = request.get_json(force=True)
    slug, template = body["slug"], body["template"]
    size = body.get("size", "9:16")
    phase = body.get("phase", "lo-dap-an")

    tpl = templates_pkg.get(template)
    deck = {"title": body.get("title", ""), "template": template, "questions": [body["question"]]}
    st = PHASES.get(phase, PHASES["lo-dap-an"])()
    img = tpl.render(deck, 0, st, deck_path=str(deck_path_for(slug)), size=size)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")


# ---------------------------------------------------------------- ảnh/nhạc do người dùng thêm
@app.route("/api/upload_asset", methods=["POST"])
def api_upload_asset():
    slug = request.form["slug"]
    slot = request.form["slot"]
    index = request.form.get("index")
    file = request.files["file"]
    ext = Path(file.filename).suffix.lower() or ".png"

    deck_p = str(deck_path_for(slug))
    if slot == "nhac_nen":
        folder = assetlib.deck_dir(deck_p)
        valid_exts = assetlib.MUSIC_EXTS
    else:
        folder = assetlib.deck_dir(deck_p) / f"cau-{int(index) + 1}"
        valid_exts = assetlib.EXTS
    folder.mkdir(parents=True, exist_ok=True)

    for e in valid_exts:  # xoá file cùng khe khác đuôi trước, tránh trùng
        old = folder / f"{slot}{e}"
        if old.exists():
            old.unlink()
    file.save(folder / f"{slot}{ext}")
    return jsonify({"ok": True})


@app.route("/api/remove_asset", methods=["POST"])
def api_remove_asset():
    body = request.get_json(force=True)
    slug, slot, index = body["slug"], body["slot"], body.get("index")
    deck_p = str(deck_path_for(slug))
    folder = assetlib.deck_dir(deck_p) if slot == "nhac_nen" else assetlib.deck_dir(deck_p) / f"cau-{int(index) + 1}"
    exts = assetlib.MUSIC_EXTS if slot == "nhac_nen" else assetlib.EXTS
    for e in exts:
        p = folder / f"{slot}{e}"
        if p.exists():
            p.unlink()
    return jsonify({"ok": True})


@app.route("/api/asset_status", methods=["POST"])
def api_asset_status():
    body = request.get_json(force=True)
    slug, index, question = body["slug"], int(body["index"]), body["question"]
    deck_p = str(deck_path_for(slug))
    status = {}
    for slot in assetlib.SLOT_FILES:
        p = assetlib.slot_file(deck_p, index, question, slot)
        status[slot] = url_for("asset_file", path=p.relative_to(ROOT).as_posix()) if p else None
    music = assetlib.deck_music(deck_p)
    status["nhac_nen"] = url_for("asset_file", path=music.relative_to(ROOT).as_posix()) if music else None
    return jsonify(status)


@app.route("/assets_file/<path:path>")
def asset_file(path):
    return send_file(ROOT / path)


# ---------------------------------------------------------------- render video
_JOBS: dict[str, dict] = {}


def _run_render(job_id: str, slug: str, size: str) -> None:
    job = _JOBS[job_id]
    try:
        deck = load_deck(slug)
        n = len(deck["questions"])
        job["total"] = max(1, int(round(n * QUESTION_DURATION * videolib.FPS)))

        def progress(i, total):
            job["done"], job["total"] = i, total

        out_name = f"{slug}-{size.replace(':', 'x')}.mp4"
        out_path = VIDEO_DIR / out_name
        videolib.render_deck(str(deck_path_for(slug)), deck, str(out_path), size=size, progress=progress)
        job["status"] = "done"
        # url_for() can khong dung trong thread nen (khong co request context)
        # -> tu ghep chuoi, khop dung route "/video/<name>" ben duoi
        job["video_url"] = f"/video/{out_name}"
    except Exception as e:
        job["status"] = "error"
        job["error"] = str(e)


@app.route("/api/render", methods=["POST"])
def api_render():
    body = request.get_json(force=True)
    slug, size = body["slug"], body.get("size", "9:16")
    deck = load_deck(slug)
    if not deck.get("questions"):
        return jsonify({"error": "Bộ đề chưa có câu hỏi nào."}), 400
    job_id = uuid.uuid4().hex[:12]
    _JOBS[job_id] = {"status": "running", "done": 0, "total": 1, "video_url": None, "error": None}
    threading.Thread(target=_run_render, args=(job_id, slug, size), daemon=True).start()
    return jsonify({"job": job_id})


@app.route("/api/render/status")
def api_render_status():
    return jsonify(_JOBS.get(request.args["job"], {"status": "unknown"}))


@app.route("/video/<name>")
def video_file(name):
    return send_file(VIDEO_DIR / name)


if __name__ == "__main__":
    app.run(debug=True, port=5050)
