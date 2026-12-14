# -*- coding: utf-8 -*-
"""HTML 빌드 — 템플릿 치환. 항상 단일 .html (분할·zip 없음)."""
import json
import html as html_module
import re
import uuid
import os
from typing import Dict, List

from .scanner import Item, file_digest
from .recovery import safe_folder_name
from .preview import PreviewResult

TEMPLATE_PATH = os.path.join(os.path.dirname(__file__), "template", "selector.html")


def item_size(pv: PreviewResult, uid: int) -> int:
    return len(pv.thumbs.get(uid, "")) + len(pv.larges.get(uid, ""))


def estimate_bytes(items: List[Item], pv: PreviewResult) -> int:
    return sum(item_size(pv, i.uid) for i in items) + 30_000  # 템플릿 고정분 (로고는 fit 단계에서 따로 뺌)


def _render(template: str, title: str, goal: int, notice: str,
            items: List[Item], pv: PreviewResult, studio=None) -> str:
    studio = studio or {}
    data = {
        "studio": studio,
        "gallery_id": uuid.uuid4().hex,
        "title": title,
        "goal": goal,
        "notice": notice,
        "items": [
            {"u": it.uid, "d": it.display, "t": pv.thumbs.get(it.uid, ""),
             "dt": pv.exif_dts.get(it.uid, ""), "h": it.fingerprint}
            for it in items
        ],
    }
    large = {str(it.uid): pv.larges.get(it.uid, "") for it in items}
    # </script> 가 data 안에 등장하지 않도록 이스케이프 (base64라 실제론 없음, 방어용)
    dj = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    lj = json.dumps(large, ensure_ascii=False).replace("</", "<\\/")
    # 고객 화면 브랜드는 보낸 회사만: 탭 제목 = "갤러리 제목 — 회사 이름"
    page_title = title + (" — " + studio["name"] if studio.get("name") else "")
    values = {'DATA_JSON': dj, 'LARGE_JSON': lj, 'TITLE': html_module.escape(page_title)}
    return re.sub(r'\{\{(DATA_JSON|LARGE_JSON|TITLE)\}\}', lambda m: values[m.group(1)], template)


class TargetSizeError(ValueError):
    pass


def build_gallery(items: List[Item], pv: PreviewResult, title: str, goal: int,
                  notice: str, out_dir: str, target_bytes: int = 0,
                  studio=None) -> List[Dict[str, object]]:
    """선택분을 단일 HTML로 빌드. 반환: [{html, count, bytes}] (항상 길이 1)."""
    with open(TEMPLATE_PATH, encoding="utf-8") as f:
        template = f.read()
    ok_items = [i for i in items if i.uid in pv.thumbs]
    if not ok_items:
        raise ValueError('생성할 수 있는 사진이 없습니다. 입력 파일과 지원 형식을 확인하세요.')
    for item in ok_items:
        if item.fingerprint is None and os.path.isfile(item.path):
            item.fingerprint = file_digest(item.path)
    html = _render(template, title, goal, notice, ok_items, pv, studio)
    payload = html.encode('utf-8')
    if target_bytes and len(payload) > target_bytes:
        raise TargetSizeError('최소 화질·해상도에서도 목표 용량을 충족하지 못했습니다. 목표 용량을 늘리거나 사진 수를 줄이세요.')
    os.makedirs(out_dir, exist_ok=True)
    basename = safe_folder_name(title, '셀렉 갤러리')
    n = 1
    while True:
        filename = basename + ('' if n == 1 else '_' + str(n)) + '.html'
        html_path = os.path.join(os.path.abspath(out_dir), filename)
        try:
            with open(html_path, 'xb') as output:
                try:
                    output.write(payload)
                except BaseException:
                    output.close()
                    os.unlink(html_path)
                    raise
            break
        except FileExistsError:
            n += 1
    return [{'html': html_path, 'count': len(ok_items), 'bytes': len(payload)}]
