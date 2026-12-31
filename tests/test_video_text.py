import os
import shutil
import subprocess

import pytest

import captions as cap
import video_text as vt


def test_position_avoids_existing_text():
    assert vt.choose_position(set()) == "bawah"
    assert vt.choose_position({"bawah"}) == "atas"
    assert vt.choose_position({"tengah"}) == "bawah"
    assert vt.choose_position({"atas", "bawah"}) is None
    assert vt.plan({"teks_video": "Gila Seram", "teks_sedia_ada": ["atas", "bawah"]}, ["x"])["skip"]


def test_emoji_rules():
    assert vt.clean_emoji("😱😱😱😱 abc") == "😱😱😱"
    assert vt.clean_emoji("😂😢", "sedih") == "😢"          # tiada emoji ketawa untuk video sedih
    assert vt.clean_emoji("") == ""


def test_text_must_differ_from_caption():
    caps = ["Katanya driver tu hilang sbb...see-moo.re"]
    assert vt.plan({"teks_video": "Katanya driver tu hilang"}, caps).get("skip")
    p = vt.plan({"teks_video": "Mana Driver Dia? Gila Seram 😱", "emoji": "😱", "mood": "seram"}, caps)
    assert p["text"] == "Mana Driver Dia? Gila Seram" and p["emoji"] == "😱" and p["position"] == "bawah"


def test_manual_text_keeps_emoji():
    p = vt.plan({"teks_sedia_ada": ["bawah"]}, ["sama"], manual="Siapa Salah?  😡")
    assert p == {"text": "Siapa Salah?", "emoji": "😡", "position": "atas", "mood": "", "existing": ["bawah"]}


def test_overlay_requested_in_same_ai_call():
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        return {"captions": ["Kejadian berpunca sbb", "Dpt info dorg ni rupanya", "Katanya staff ni mrh sbb"],
                "teks_video": "Tak Sangka Jadi Macam Ni", "emoji": "😳", "mood": "terkejut", "teks_sedia_ada": []}
    ov = {}
    caps, _ = cap.generate("v.mp4", 1, "", [], ask, overlay=ov)
    assert caps and len(prompts) == 1 and "teks_video" in prompts[0]
    assert ov["data"]["teks_video"] == "Tak Sangka Jadi Macam Ni"


@pytest.mark.skipif(not shutil.which("ffmpeg") or not __import__("importlib").util.find_spec("PIL"), reason="tiada ffmpeg/Pillow")
def test_burn_real_video(tmp_path):
    src = str(tmp_path / "in.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=360x640:d=1",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", src], check=True)
    out, info = vt.apply(src, {"teks_video": "Mana Driver Dia? Gila Seram", "emoji": "😱"}, ["x"], log=lambda *_: None)
    assert out != src and os.path.getsize(out) > 1000 and info["position"] == "bawah"
    assert vt.video_size(out) == (360, 640)


def test_landscape_text_half_size(tmp_path):
    pytest.importorskip("PIL")
    assert vt.text_scale(1280, 720) == 0.5 and vt.text_scale(720, 1280) == 1.0
    _, h_full = vt.render_png("Gila Seram", "", 1280, str(tmp_path / "a.png"))
    _, h_half = vt.render_png("Gila Seram", "", 1280, str(tmp_path / "b.png"), scale=0.5)
    assert abs(h_half / h_full - 0.5) < 0.08


def test_subtext_only_with_comment(tmp_path):
    pytest.importorskip("PIL")
    assert vt.subtext_for(None, True) == "Part 2 di komen"
    assert vt.subtext_for(None, False) == ""
    assert vt.subtext_for("", True) == ""
    assert vt.subtext_for("  Baca  di komen ", True) == "Baca di komen"
    _, h1 = vt.render_png("Gila Seram", "", 720, str(tmp_path / "a.png"))
    _, h2 = vt.render_png("Gila Seram", "", 720, str(tmp_path / "b.png"), subtext="Part 2 di komen")
    assert h2 > h1


def test_child_voice_allowed():
    import postolab_relay as pr
    from video_checker.gemini import CHILD_DEF

    class L:
        layer, data = 3, {"custom_hits": [{"term": "kanak-kanak", "source": "speech", "evidence": "suara budak"}]}

    class R:
        layers = [L()]
    assert pr.child_findings(R(), {"caption": ""}) == []
    assert "HEARD" in CHILD_DEF and "ALLOWED" in CHILD_DEF
