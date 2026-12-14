# -*- coding: utf-8 -*-
"""회수 모드 — 결과 .json/텍스트 파싱, uid 우선 매칭(파일명 폴백), 평탄화 복사."""
import json
import os
import re
import shutil
import unicodedata
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .scanner import Item, PHOTO_EXTS, file_digest


@dataclass
class Entry:
    display: str
    uid: Optional[int] = None
    star: int = 0
    memo: str = ""
    fingerprint: Optional[str] = None


@dataclass
class ParseResult:
    part: Tuple[int, int] = (1, 1)
    entries: List[Entry] = field(default_factory=list)
    gallery_id: Optional[str] = None


@dataclass
class Match:
    item: Item
    entry: Entry


_PART_RE = re.compile(r"\[\s*(\d+)\s*/\s*(\d+)\s*\]")
_STAR_RE = re.compile(r"(?:★\s*(\d)|(★+))")
_FILE_RE = re.compile(
    r"[^\s,，、]*?[^\s,，、/\\:*?\"<>|]+\.(?:%s)" % "|".join(
        e.lstrip(".") for e in sorted(PHOTO_EXTS)),
    re.IGNORECASE)


def parse_json_result(text: str) -> ParseResult:
    o = json.loads(text)
    if not isinstance(o, dict) or not isinstance(o.get('selected'), list):
        raise ValueError('올바른 PickOne 결과 파일이 아닙니다.')
    if o.get('app', 'pickone') != 'pickone':
        raise ValueError('다른 프로그램의 결과 파일입니다.')
    part = o.get('part', [1, 1])
    if not isinstance(part, (list, tuple)) or len(part) != 2 or any(type(n) is not int for n in part) or not 1 <= part[0] <= part[1] <= 10000:
        raise ValueError('결과 파일의 묶음 정보가 올바르지 않습니다.')
    if o.get('v', 1) not in (1, 2):
        raise ValueError('지원하지 않는 결과 파일 버전입니다.')
    gallery_id = o.get('gallery_id')
    if o.get('v', 1) == 2 and (not isinstance(gallery_id, str) or not re.fullmatch(r'[0-9a-f]{32}', gallery_id)):
        raise ValueError('갤러리 식별 정보가 올바르지 않습니다.')
    entries = []
    for e in o['selected']:
        if not isinstance(e, dict) or not isinstance(e.get('d'), str) or not e['d']:
            raise ValueError('결과 파일의 사진 이름이 올바르지 않습니다.')
        if e.get('u') is not None and type(e['u']) is not int:
            raise ValueError('사진 번호가 올바르지 않습니다.')
        fingerprint = e.get('h')
        if (o.get('v', 1) == 2 and not fingerprint) or (fingerprint is not None and (not isinstance(fingerprint, str) or not re.fullmatch(r'[0-9a-f]{64}', fingerprint))):
            raise ValueError('결과 파일의 원본 식별 정보가 올바르지 않습니다.')
        star = e.get('star', 0) or 0
        if type(star) is not int or not 0 <= star <= 5 or not isinstance(e.get('memo', ''), str):
            raise ValueError('별점 또는 메모 형식이 올바르지 않습니다.')
        entries.append(Entry(e['d'], e.get('u'), star, e.get('memo', ''), fingerprint))
    return ParseResult(part=tuple(part), entries=entries, gallery_id=gallery_id)


def parse_text_result(text: str) -> ParseResult:
    """관대 파서: 별점·이모지·구분자 변형 무시, [x/n] 추적, 줄/쉼표 혼용."""
    part = (1, 1)
    m = _PART_RE.search(text)
    if m:
        part = (int(m.group(1)), int(m.group(2)))
    entries = []
    seen = set()
    for line in text.splitlines():
        files = list(_FILE_RE.finditer(line))
        for i, fm in enumerate(files):
            name = unicodedata.normalize("NFC", fm.group(0).strip())
            if name.lower() in seen:
                continue
            seen.add(name.lower())
            star, memo = 0, ""
            # 별점·메모는 한 줄에 파일이 하나일 때만 신뢰 (쉼표 나열 형식엔 없음)
            if len(files) == 1:
                rest = line[fm.end():]
                sm = _STAR_RE.search(rest)
                if sm:
                    star = int(sm.group(1)) if sm.group(1) else len(sm.group(2))
                    rest = rest[sm.end():]
                memo = rest.strip().lstrip("-—:·").strip()
            entries.append(Entry(display=name, star=star, memo=memo))
    return ParseResult(part=part, entries=entries)


def parse_any(text: str) -> ParseResult:
    t = text.strip()
    if t.startswith('{') or t.startswith('[') and not _PART_RE.match(t):
        return parse_json_result(t)
    return parse_text_result(t)


_ILLEGAL_FOLDER = re.compile(r'[\\/:*?"<>|]')


def safe_folder_name(name: str, default: str = "셀렉본") -> str:
    """폴더명에서 Windows 금지문자 제거, 양끝 공백·점 정리. 비면 default."""
    cleaned = _ILLEGAL_FOLDER.sub("", re.sub(r"[\x00-\x1f]", "", name or "")).strip().strip(".").strip()
    cleaned = cleaned[:120].rstrip(" .")
    if re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", cleaned):
        cleaned = "_" + cleaned
    return cleaned or default


def _norm(name: str) -> str:
    return unicodedata.normalize("NFC", name).lower()


def _stem(name: str) -> str:
    return os.path.splitext(_norm(name))[0]


class RecoverySession:
    """누적 입력(여러 파트) 병합 + 누락 감지 + 매칭."""

    def __init__(self):
        self.results: List[ParseResult] = []

    def add(self, r: ParseResult):
        if self.results and bool(r.gallery_id) != bool(self.results[0].gallery_id):
            raise ValueError("새 결과와 이전 형식/텍스트는 함께 넣을 수 없습니다. 입력을 초기화하세요.")
        ids = {item.gallery_id for item in self.results if item.gallery_id}
        if r.gallery_id and ids and r.gallery_id not in ids:
            raise ValueError('다른 갤러리의 결과입니다. 입력을 초기화한 뒤 불러오세요.')
        self.results.append(r)

    def total_parts(self) -> int:
        return max([r.part[1] for r in self.results] + [1])

    def missing_parts(self) -> List[int]:
        n = self.total_parts()
        have = {r.part[0] for r in self.results}
        return [i for i in range(1, n + 1) if i not in have]

    def all_entries(self) -> List[Entry]:
        out, seen = [], set()
        for r in self.results:
            for e in r.entries:
                key = (e.uid, _norm(e.display))
                if key in seen:
                    continue
                seen.add(key)
                out.append(e)
        return out

    def match(self, mapping: Dict[int, Item]) -> Tuple[List[Match], List[str]]:
        """uid 우선, 없으면 파일명(NFC·대소문자·확장자 유연) 폴백."""
        by_name, by_stem = {}, {}
        for it in mapping.values():
            by_name.setdefault(_norm(it.display), []).append(it)
            by_stem.setdefault(_stem(it.display), []).append(it)
        matched, unmatched, used = [], [], set()
        for e in self.all_entries():
            candidates = by_name.get(_norm(e.display), [])
            if not candidates and not e.fingerprint:
                candidates = by_stem.get(_stem(e.display), [])
            # Never trust a scan-order uid. Ambiguous names require manual resolution.
            it = candidates[0] if len(candidates) == 1 else None
            if it and e.fingerprint:
                try:
                    if file_digest(it.path) != e.fingerprint:
                        it = None
                except OSError:
                    it = None
            if it is None:
                unmatched.append(e.display)
            elif it.uid not in used:
                used.add(it.uid)
                matched.append(Match(item=it, entry=e))
        return matched, unmatched


def copy_selected(matched: List[Match], dest_dir: str,
                  save_notes: bool = False) -> Dict:
    """선택분을 단일 폴더로 평탄화 복사(이동 아님). 충돌 시 _2 접미."""
    os.makedirs(dest_dir, exist_ok=True)
    success, failed, dupes = 0, [], 0
    notes = []
    for m in matched:
        src = m.item.path
        base = os.path.basename(src)
        target = os.path.join(dest_dir, base)
        if os.path.exists(target):
            stem, ext = os.path.splitext(base)
            n = 2
            while os.path.exists(os.path.join(dest_dir, "{}_{}{}".format(stem, n, ext))):
                n += 1
            target = os.path.join(dest_dir, "{}_{}{}".format(stem, n, ext))
            dupes += 1
        created = False
        try:
            if m.entry.fingerprint and file_digest(src) != m.entry.fingerprint:
                raise OSError('원본이 갤러리 생성 당시와 달라졌습니다')
            # Exclusive creation prevents accidental overwrite, including symlink targets.
            with open(src, 'rb') as source, open(target, 'xb') as output:
                created = True
                shutil.copyfileobj(source, output)
            if m.entry.fingerprint and file_digest(target) != m.entry.fingerprint:
                raise OSError('복사 중 원본이 변경되었거나 검증에 실패했습니다')
            shutil.copystat(src, target)
            success += 1
            if m.entry.star or m.entry.memo:
                notes.append("{}\t★{}\t{}".format(m.entry.display, m.entry.star, m.entry.memo))
        except OSError as e:
            if created:
                try: os.unlink(target)
                except OSError: pass
            failed.append("{} ({})".format(m.item.display, e))
    if save_notes and notes:
        n = 1
        try:
            while True:
                name = '_셀렉결과' + ('' if n == 1 else '_' + str(n)) + '.txt'
                try:
                    with open(os.path.join(dest_dir, name), 'x', encoding='utf-8') as output:
                        output.write('\n'.join(notes) + '\n')
                    break
                except FileExistsError:
                    n += 1
        except OSError:
            failed.append('사진 복사는 완료했지만 별점·메모 파일 저장에 실패했습니다.')
    return {'success': success, 'failed': failed, 'renamed_dupes': dupes}
