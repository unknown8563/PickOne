# -*- coding: utf-8 -*-
"""갤러리 만들기 탭 — 왼쪽 사진 미리보기 / 오른쪽 설정 카드 / 하단 실행 바."""
import io
import os
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

from PyQt5.QtCore import QSize, QStandardPaths, Qt, QThread, pyqtSignal
from PyQt5.QtGui import QIcon, QImage, QPixmap
from PyQt5.QtWidgets import (
    QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListView, QListWidget,
    QListWidgetItem, QMessageBox, QProgressBar, QPushButton, QSpinBox, QStackedWidget,
    QVBoxLayout, QWidget, QButtonGroup,
)

from ..scanner import RAW_EXTS, scan
from ..studio import LogoError, StudioStore, clean_name, gallery_studio, make_logo_png
from .theme import card, chip, field, label

THUMB_MAX = 400          # 미리보기는 앞 400장까지만 (그 이상은 장수 칩으로 안내)
THUMB_W, THUMB_H = 150, 100
DEFAULT_TITLE = "셀렉 갤러리"
DEFAULT_NOTICE = "원하시는 사진을 골라 '결과 파일 저장'을 눌러 보내주세요."


def settings_dir():
    override = os.environ.get("PICKONE_SETTINGS_DIR")
    if override:
        return override
    base = QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)
    return os.path.join(base, "Unknown", "PickOne")


def human_bytes(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return ("{:.0f}{}" if unit in ("B", "KB") else "{:.1f}{}").format(n, unit)
        n /= 1024.0


class BuildWorker(QThread):
    progress = pyqtSignal(int, int)
    done = pyqtSignal(list, list)   # files, errors
    failed = pyqtSignal(str)

    def __init__(self, items, cfg):
        super().__init__()
        self.items = items
        self.cfg = cfg

    def run(self):
        try:
            from ..packaging import package_gallery
            files = package_gallery(self.items, self.cfg,
                                    lambda d, t: self.progress.emit(d, t))
            errors = ["{} — {}".format(i.display, i.error) for i in self.items if i.error]
            self.done.emit(files, errors)
        except Exception as e:
            self.failed.emit(str(e))


class ThumbWorker(QThread):
    """사진 미리보기 썸네일 (RAW 는 내장 JPEG). 화면 확인용이라 실패는 회색 칸으로 둔다."""
    thumb = pyqtSignal(int, QImage)

    def __init__(self, paths):
        super().__init__()
        self.paths = paths
        self.stop = threading.Event()

    def run(self):
        from PIL import Image, ImageOps
        from ..preview import _load_image
        for i, path in enumerate(self.paths):
            if self.stop.is_set():
                return
            try:
                if os.path.splitext(path)[1].lower() in RAW_EXTS:
                    img = _load_image(path)
                else:
                    img = Image.open(path)
                    img.draft("RGB", (THUMB_W * 2, THUMB_H * 2))   # JPEG 은 축소 디코드로 빠르게
                    img = ImageOps.exif_transpose(img)
                img.thumbnail((THUMB_W * 2, THUMB_H * 2))
                buf = io.BytesIO()
                img.convert("RGB").save(buf, format="JPEG", quality=80)
                q = QImage.fromData(buf.getvalue(), "JPEG")
                if not q.isNull():
                    self.thumb.emit(i, q)
            except Exception:
                continue


class PackTab(QWidget):
    def __init__(self):
        super().__init__()
        self.items = []
        self.worker = None
        self.thumbs = None
        self.last_files = []
        self.store = StudioStore(settings_dir())
        self.studio_name, self.logo_png = self.store.load()
        self._build_ui()
        self._show_logo()
        self.setAcceptDrops(True)

    # ── 화면 구성 ──
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        body = QWidget()
        body.setObjectName("body")
        body.setAttribute(Qt.WA_StyledBackground, True)
        cols = QHBoxLayout(body)
        cols.setContentsMargins(14, 14, 14, 14)
        cols.setSpacing(14)
        cols.addWidget(self._left_panel(), 1)
        cols.addWidget(self._right_column())
        root.addWidget(body, 1)
        root.addWidget(self._foot_bar())

    def _left_panel(self):
        panel = QFrame()
        panel.setObjectName("panel")
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        bar = QFrame()
        bar.setObjectName("panelBar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(8)
        row.addWidget(label("사진", "panelTitle"))
        self.chip_count = chip("0장")
        self.chip_size = chip("")
        self.chip_kind = chip("", "acc")
        for c in (self.chip_count, self.chip_size, self.chip_kind):
            row.addWidget(c)
        self.chip_size.hide(); self.chip_kind.hide()
        row.addStretch()
        add = QPushButton("+ 사진 추가")
        add.clicked.connect(self.pick_folder)
        self.btn_clear = QPushButton("비우기")
        self.btn_clear.clicked.connect(self.clear_items)
        row.addWidget(add); row.addWidget(self.btn_clear)
        lay.addWidget(bar)

        self.left_stack = QStackedWidget()
        self.drop = label("사진 폴더나 파일을 여기로 끌어다 놓으세요\n하위 폴더까지 모두 모읍니다 · 사진만, 영상 제외\n\n(클릭해서 폴더 선택)", "dropzone")
        self.drop.setAlignment(Qt.AlignCenter)
        self.drop.setCursor(Qt.PointingHandCursor)
        self.drop.mousePressEvent = lambda e: self.pick_folder()
        empty = QWidget()
        el = QVBoxLayout(empty); el.setContentsMargins(14, 14, 14, 14); el.addWidget(self.drop)
        self.left_stack.addWidget(empty)

        grid_page = QWidget()
        gl = QVBoxLayout(grid_page); gl.setContentsMargins(12, 12, 12, 12); gl.setSpacing(10)
        self.grid = QListWidget()
        self.grid.setViewMode(QListView.IconMode)
        self.grid.setIconSize(QSize(THUMB_W, THUMB_H))
        self.grid.setGridSize(QSize(THUMB_W + 10, THUMB_H + 26))
        self.grid.setResizeMode(QListView.Adjust)
        self.grid.setMovement(QListView.Static)
        self.grid.setUniformItemSizes(True)
        self.grid.setSelectionMode(QListWidget.NoSelection)
        self.grid.setStyleSheet("QListWidget::item { color:#aaa29e; font-size:10px; }")
        gl.addWidget(self.grid, 1)
        self.dropmini = label("폴더나 사진을 여기로 끌어다 놓으면 추가됩니다 (하위 폴더 포함 · 영상 제외)", "dropmini")
        self.dropmini.setAlignment(Qt.AlignCenter)
        gl.addWidget(self.dropmini)
        self.left_stack.addWidget(grid_page)
        lay.addWidget(self.left_stack, 1)
        return panel

    def _right_column(self):
        col = QWidget()
        col.setFixedWidth(350)
        lay = QVBoxLayout(col)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        frame, c = card("보내는 회사", "고객 화면 왼쪽 위에 표시")
        logo_row = QHBoxLayout(); logo_row.setSpacing(10)
        self.logo_slot = label("로고 없음", "logoSlot")
        self.logo_slot.setFixedSize(130, 58)
        self.logo_slot.setAlignment(Qt.AlignCenter)
        logo_row.addWidget(self.logo_slot)
        btns = QVBoxLayout(); btns.setSpacing(6)
        pick = QPushButton("로고 선택…"); pick.clicked.connect(self.pick_logo)
        self.btn_logo_clear = QPushButton("지우기"); self.btn_logo_clear.clicked.connect(self.clear_logo)
        btns.addWidget(pick); btns.addWidget(self.btn_logo_clear)
        logo_row.addLayout(btns); logo_row.addStretch()
        c.addLayout(logo_row)
        self.name_edit = QLineEdit(self.studio_name)
        self.name_edit.setPlaceholderText("예: 예시 스튜디오 (비워도 됨)")
        self.name_edit.setMaxLength(40)
        self.name_edit.editingFinished.connect(self.save_name)
        c.addLayout(field("회사 이름", self.name_edit))
        c.addWidget(label("PNG·JPG·WebP · 다음 실행 때도 기억합니다", "cardHint"))
        lay.addWidget(frame)

        frame, c = card("갤러리")
        self.title_edit = QLineEdit(DEFAULT_TITLE)
        self.notice_edit = QLineEdit(DEFAULT_NOTICE)
        self.notice_edit.setCursorPosition(0)
        self.goal_spin = QSpinBox(); self.goal_spin.setRange(0, 9999); self.goal_spin.setValue(0)
        self.goal_spin.setSpecialValueText("제한 없음")
        self.goal_spin.setFixedWidth(110)
        c.addLayout(field("제목", self.title_edit))
        c.addLayout(field("안내문", self.notice_edit))
        goal_row = field("목표 장수", self.goal_spin)
        goal_row.addWidget(label("0 = 제한 없음", "cardHint")); goal_row.addStretch()
        c.addLayout(goal_row)
        lay.addWidget(frame)

        frame, c = card("출력")
        seg_box = QWidget(); seg = QHBoxLayout(seg_box); seg.setContentsMargins(0, 0, 0, 0); seg.setSpacing(0)
        self.seg_group = QButtonGroup(self)
        self.btn_auto = QPushButton("자동"); self.btn_manual = QPushButton("직접 지정")
        for i, b in enumerate((self.btn_auto, self.btn_manual)):
            b.setObjectName("seg"); b.setCheckable(True)
            self.seg_group.addButton(b, i); seg.addWidget(b, 1)
        self.btn_auto.setChecked(True)
        self.seg_group.buttonClicked.connect(self._size_mode)
        c.addLayout(field("파일 용량", seg_box))
        self.target_mb = QSpinBox(); self.target_mb.setRange(0, 20000); self.target_mb.setValue(0)
        self.target_mb.setSpecialValueText("자동 (화질 우선)")
        self.target_mb.setSuffix(" MB")
        self.target_row_w = QWidget(); tr = field("상한", self.target_mb); tr.setContentsMargins(0, 0, 0, 0)
        self.target_row_w.setLayout(tr); self.target_row_w.hide()
        c.addWidget(self.target_row_w)
        self.size_hint = label("화질 우선 · 용량 제한 없음", "cardHint")
        c.addWidget(self.size_hint)
        self.out_edit = QLineEdit(os.path.join(os.path.expanduser("~"), "Desktop"))
        out_btn = QPushButton("…"); out_btn.setFixedWidth(36); out_btn.clicked.connect(self.pick_out)
        c.addLayout(field("저장 위치", self.out_edit, out_btn))
        lay.addWidget(frame)
        lay.addStretch()
        return col

    def _foot_bar(self):
        foot = QWidget()
        foot.setObjectName("footBar")
        foot.setAttribute(Qt.WA_StyledBackground, True)
        foot.setFixedHeight(60)
        row = QHBoxLayout(foot)
        row.setContentsMargins(14, 0, 14, 0)
        row.setSpacing(12)
        self.status = label("사진을 넣으면 갤러리를 만들 수 있습니다", "status")
        self.status.setMinimumWidth(300)
        row.addWidget(self.status)
        self.bar = QProgressBar(); self.bar.setTextVisible(False); self.bar.setValue(0)
        row.addWidget(self.bar, 1)
        self.btn_open = QPushButton("브라우저로 보기"); self.btn_open.clicked.connect(self.open_result)
        self.btn_folder = QPushButton("폴더 열기"); self.btn_folder.clicked.connect(self.open_folder)
        self.btn_open.hide(); self.btn_folder.hide()
        row.addWidget(self.btn_open); row.addWidget(self.btn_folder)
        self.btn_build = QPushButton("갤러리 만들기")
        self.btn_build.setObjectName("primary")
        self.btn_build.setEnabled(False)
        self.btn_build.clicked.connect(self.start_build)
        row.addWidget(self.btn_build)
        return foot

    # ── 보내는 회사 ──
    def _show_logo(self):
        if self.logo_png:
            pm = QPixmap(); pm.loadFromData(self.logo_png)
            self.logo_slot.setPixmap(pm.scaled(120, 48, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.logo_slot.setPixmap(QPixmap()); self.logo_slot.setText("로고 없음")
        self.btn_logo_clear.setEnabled(bool(self.logo_png))

    def pick_logo(self):
        path, _ = QFileDialog.getOpenFileName(self, "회사 로고 선택", "", "이미지 (*.png *.jpg *.jpeg *.webp)")
        if not path:
            return
        try:
            png = make_logo_png(path)
            self.store.save_logo(png)
        except LogoError as e:
            QMessageBox.warning(self, "로고", str(e)); return
        except OSError:
            QMessageBox.warning(self, "로고", "로고를 설정 폴더에 저장하지 못했습니다."); return
        self.logo_png = png
        self._show_logo()

    def clear_logo(self):
        try:
            self.store.save_logo(None)
        except OSError:
            pass
        self.logo_png = None
        self._show_logo()

    def save_name(self):
        name = clean_name(self.name_edit.text())
        if name != self.studio_name:
            self.studio_name = name
            try:
                self.store.save_name(name)
            except OSError:
                pass

    # ── 출력 설정 ──
    def _size_mode(self, _button=None):
        manual = self.btn_manual.isChecked()
        self.target_row_w.setVisible(manual)
        if manual and self.target_mb.value() == 0:
            self.target_mb.setValue(50)
        if not manual:
            self.target_mb.setValue(0)
        self.size_hint.setText("이 용량을 절대 넘지 않게 화질·해상도를 맞춥니다" if manual
                               else "화질 우선 · 용량 제한 없음")

    def pick_out(self):
        d = QFileDialog.getExistingDirectory(self, "저장 위치 선택", self.out_edit.text())
        if d:
            self.out_edit.setText(d)

    # ── 입력 ──
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self._drag(True)

    def dragLeaveEvent(self, e):
        self._drag(False)

    def dropEvent(self, e):
        self._drag(False)
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.load_paths(paths)

    def _drag(self, on):
        for w in (self.drop, self.dropmini):
            w.setProperty("drag", on)
            w.style().unpolish(w); w.style().polish(w)

    def pick_folder(self):
        d = QFileDialog.getExistingDirectory(self, "사진 폴더 선택")
        if d:
            self.load_paths([d])

    def load_paths(self, paths):
        """끌어다 놓은 사진을 지금 목록에 더한다 (같은 파일은 한 번만)."""
        if self.worker and self.worker.isRunning():
            return
        known = [i.path for i in self.items]
        seen = {os.path.normcase(os.path.abspath(p)) for p in known}
        new = scan(paths)
        merged = known + [i.path for i in new if os.path.normcase(os.path.abspath(i.path)) not in seen]
        if len(merged) == len(known):
            if not self.items:
                self.status.setText("사진을 찾지 못했습니다. 다른 폴더를 넣어 보세요")
            return
        self.items = scan(merged)   # uid·표시 이름을 전체 기준으로 다시 매긴다
        if paths and self.title_edit.text() == DEFAULT_TITLE:
            self.title_edit.setText(os.path.basename(os.path.normpath(paths[0])))
        self._refresh_items()

    def clear_items(self):
        if self.worker and self.worker.isRunning():
            return
        self.items = []
        self._refresh_items()

    def _refresh_items(self):
        self.stop_thumbs()
        self.grid.clear()
        n = len(self.items)
        self.left_stack.setCurrentIndex(1 if n else 0)
        self.btn_build.setEnabled(n > 0)
        self.btn_clear.setEnabled(n > 0)
        self.btn_open.hide(); self.btn_folder.hide(); self.bar.setValue(0)
        self.chip_count.setText("{}장".format(n))
        if not n:
            self.chip_size.hide(); self.chip_kind.hide()
            self.status.setText("사진을 넣으면 갤러리를 만들 수 있습니다")
            return
        total = 0
        for it in self.items:
            try:
                total += os.path.getsize(it.path)
            except OSError:
                pass
        raw = sum(1 for it in self.items if os.path.splitext(it.path)[1].lower() in RAW_EXTS)
        self.chip_size.setText("원본 " + human_bytes(total)); self.chip_size.show()
        self.chip_kind.setText("RAW {} · 일반 {}".format(raw, n - raw) if raw else "일반 {}".format(n))
        self.chip_kind.show()
        placeholder = QPixmap(THUMB_W, THUMB_H); placeholder.fill(Qt.darkGray)
        blank = QIcon(placeholder)
        shown = self.items[:THUMB_MAX]
        for it in shown:
            item = QListWidgetItem(blank, it.display)
            item.setToolTip(it.path)
            self.grid.addItem(item)
        self.status.setText("{}장 준비됨{}".format(n, " · 미리보기는 앞 {}장".format(THUMB_MAX) if n > THUMB_MAX else ""))
        self.thumbs = ThumbWorker([it.path for it in shown])
        self.thumbs.thumb.connect(self._set_thumb)
        self.thumbs.start()

    def _set_thumb(self, index, image):
        item = self.grid.item(index)
        if item is None:
            return
        pm = QPixmap.fromImage(image).scaled(THUMB_W, THUMB_H, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        x, y = (pm.width() - THUMB_W) // 2, (pm.height() - THUMB_H) // 2
        item.setIcon(QIcon(pm.copy(x, y, THUMB_W, THUMB_H)))

    def stop_thumbs(self):
        if self.thumbs is not None:
            self.thumbs.stop.set()
            self.thumbs.wait(3000)
            self.thumbs = None

    # ── 빌드 ──
    def start_build(self):
        if self.worker and self.worker.isRunning():
            return
        self.save_name()
        title = self.title_edit.text().strip() or DEFAULT_TITLE
        self.last_target = self.target_mb.value() * 1024 * 1024
        cfg = dict(title=title, goal=self.goal_spin.value(),
                   notice=self.notice_edit.text().strip(),
                   out_dir=self.out_edit.text().strip(),
                   target_bytes=self.last_target,
                   studio=gallery_studio(self.studio_name, self.logo_png))
        self.btn_build.setEnabled(False)
        self.btn_open.hide(); self.btn_folder.hide()
        self.bar.setRange(0, 0)
        self.status.setText("미리보기 만드는 중…")
        self.worker = BuildWorker(self.items, cfg)
        self.worker.progress.connect(self._progress)
        self.worker.done.connect(self.on_done)
        self.worker.failed.connect(self.on_failed)
        self.worker.start()

    def _progress(self, done, total):
        self.bar.setRange(0, max(total, 1)); self.bar.setValue(done)
        self.status.setText("미리보기 만드는 중 · {} / {}".format(done, total))

    def on_done(self, files, errors):
        self.bar.setRange(0, 1); self.bar.setValue(1)
        self.btn_build.setEnabled(True)
        self.last_files = files
        f = files[0]
        self.status.setText("완료 · {} ({}장, {})".format(os.path.basename(f["html"]), f["count"], human_bytes(f["bytes"])))
        self.status.setToolTip(f["html"])
        self.btn_open.show(); self.btn_folder.show()
        if errors:
            QMessageBox.warning(self, "일부 제외", "읽지 못해 빠진 사진 {}장:\n\n{}".format(len(errors), "\n".join(errors[:30])))

    def on_failed(self, msg):
        self.bar.setRange(0, 1); self.bar.setValue(0)
        self.btn_build.setEnabled(True)
        self.status.setText("만들지 못했습니다")
        QMessageBox.critical(self, "오류", msg)

    def open_result(self):
        if self.last_files:
            webbrowser.open(Path(self.last_files[0]["html"]).as_uri())

    def open_folder(self):
        if not self.last_files:
            return
        path = self.last_files[0]["html"]
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])
