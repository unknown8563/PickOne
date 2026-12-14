# -*- coding: utf-8 -*-
"""보내는 회사(작가 스튜디오) 브랜드 — 로고 정리·기억, 고객 갤러리에 넣을 값.

고객 갤러리에는 이 회사 브랜드만 나간다 (Unknown·PickOne 표기 없음).
"""
import base64
import io
import json
import os

from PIL import Image

LOGO_EXTS = (".png", ".jpg", ".jpeg", ".webp")   # SVG 는 스크립트 위험 때문에 받지 않음
LOGO_MAX_SOURCE = 20 * 1024 * 1024
LOGO_HEIGHT = 160                                # 화면 표시 36~44px 의 고해상도 대응
LOGO_MAX_WIDTH = 640
NAME_MAX = 40


class LogoError(ValueError):
    pass


def make_logo_png(src_path):
    """로고 이미지를 높이 160px PNG(투명 유지)로 정리해 bytes 로 돌려준다."""
    if os.path.splitext(src_path)[1].lower() not in LOGO_EXTS:
        raise LogoError("PNG·JPG·WebP 이미지만 로고로 쓸 수 있습니다.")
    if os.path.getsize(src_path) > LOGO_MAX_SOURCE:
        raise LogoError("로고 파일이 너무 큽니다 (20MB 이하).")
    try:
        with Image.open(src_path) as im:
            im.load()
            im = im.convert("RGBA")
    except Exception:
        raise LogoError("로고 이미지를 읽을 수 없습니다.")
    scale = min(LOGO_HEIGHT / im.height, LOGO_MAX_WIDTH / im.width, 1.0)
    if scale < 1.0:
        im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def data_uri(png_bytes):
    return "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")


def clean_name(name):
    return " ".join((name or "").split())[:NAME_MAX]


class StudioStore:
    """설정 폴더에 회사 이름(studio.json)과 로고 사본(studio_logo.png)을 기억한다."""

    def __init__(self, folder):
        self.folder = folder
        self.json_path = os.path.join(folder, "studio.json")
        self.logo_path = os.path.join(folder, "studio_logo.png")

    def load(self):
        name = ""
        try:
            with open(self.json_path, encoding="utf-8") as f:
                name = clean_name(json.load(f).get("name", ""))
        except (OSError, ValueError, AttributeError):
            pass
        logo = None
        try:
            with open(self.logo_path, "rb") as f:
                logo = f.read()
        except OSError:
            pass
        return name, logo

    def save_name(self, name):
        os.makedirs(self.folder, exist_ok=True)
        with open(self.json_path, "w", encoding="utf-8") as f:
            json.dump({"name": clean_name(name)}, f, ensure_ascii=False)

    def save_logo(self, png_bytes):
        os.makedirs(self.folder, exist_ok=True)
        if png_bytes is None:
            try:
                os.remove(self.logo_path)
            except FileNotFoundError:
                pass
            return
        tmp = self.logo_path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(png_bytes)
        os.replace(tmp, self.logo_path)


def gallery_studio(name, logo_png):
    """갤러리 DATA 에 들어갈 값. 둘 다 없으면 빈 dict."""
    out = {}
    if clean_name(name):
        out["name"] = clean_name(name)
    if logo_png:
        out["logo"] = data_uri(logo_png)
    return out
