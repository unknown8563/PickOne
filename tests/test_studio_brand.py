# -*- coding: utf-8 -*-
"""보내는 회사 브랜드: 로고 정리·기억, 고객 갤러리 화이트라벨(Unknown·PickOne 표기 없음)."""
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from PIL import Image

from pickone.builder import build_gallery
from pickone.preview import PreviewResult
from pickone.scanner import Item
from pickone.studio import LogoError, StudioStore, gallery_studio, make_logo_png


def test_logo_is_resized_and_keeps_alpha(tmp_path):
    src = tmp_path / "logo.png"
    Image.new("RGBA", (1200, 600), (255, 0, 0, 0)).save(src)
    png = make_logo_png(str(src))
    with Image.open(__import__("io").BytesIO(png)) as im:
        assert im.size == (320, 160) and im.mode == "RGBA" and im.getpixel((0, 0))[3] == 0


def test_logo_rejects_svg_and_broken(tmp_path):
    svg = tmp_path / "a.svg"; svg.write_text("<svg/>")
    bad = tmp_path / "b.png"; bad.write_bytes(b"not an image")
    for p in (svg, bad):
        with pytest.raises(LogoError):
            make_logo_png(str(p))


def test_store_remembers_and_clears(tmp_path):
    store = StudioStore(str(tmp_path / "cfg"))
    assert store.load() == ("", None)
    store.save_name("  예시   스튜디오 ")
    store.save_logo(b"PNGDATA")
    assert store.load() == ("예시 스튜디오", b"PNGDATA")
    store.save_logo(None)
    assert store.load() == ("예시 스튜디오", None)


def _build(tmp_path, studio):
    item = Item(uid=1, display="A.jpg", path=str(tmp_path / "A.jpg"), fingerprint="f" * 64)
    pv = PreviewResult(thumbs={1: "data:image/webp;base64,AA"}, larges={1: ""}, exif_dts={})
    out = build_gallery([item], pv, "본식", 0, "", str(tmp_path / "out"), studio=studio)
    return open(out[0]["html"], encoding="utf-8").read()


def test_gallery_shows_only_sender_brand(tmp_path):
    html = _build(tmp_path, gallery_studio("예시 스튜디오", b"\x89PNG"))
    assert "<title>본식 — 예시 스튜디오</title>" in html
    visible = re.sub(r'id="pickone-(data|large)"|pickone:v2:', "", html)
    assert "Unknown" not in visible and "PickOne" not in visible and "PICKONE" not in visible
    data = json.loads(re.search(r'id="pickone-data" type="application/json">(.*?)</script>', html, re.S).group(1))
    assert data["studio"] == {"name": "예시 스튜디오", "logo": "data:image/png;base64,iVBORw=="}


def test_gallery_without_studio(tmp_path):
    html = _build(tmp_path, gallery_studio("", None))
    assert "<title>본식</title>" in html
    data = json.loads(re.search(r'id="pickone-data" type="application/json">(.*?)</script>', html, re.S).group(1))
    assert data["studio"] == {}
