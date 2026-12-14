# -*- coding: utf-8 -*-
"""셀렉 결과 회수 탭 — 왼쪽 고객 결과·매칭 표 / 오른쪽 원본·복사할 곳 / 하단 실행 바."""
import os

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QCheckBox, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLineEdit, QMessageBox,
    QPlainTextEdit, QPushButton, QStackedWidget, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from ..scanner import scan
from ..recovery import RecoverySession, parse_any, copy_selected, safe_folder_name
from .theme import ACCENT, DANGER, GOOD, card, chip, field, label, set_tone


class RecoverTab(QWidget):
    def __init__(self):
        super().__init__()
        self.session = RecoverySession()
        self.mapping = {}
        self.matched = []
        self.result_name = ""  # 돌려받은 결과 파일 이름(확장자 제외) — 폴더명 기본값
        self.result_files = []
        self._build_ui()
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
        row.addWidget(label("고객 결과", "panelTitle"))
        self.chip_file = chip("")
        self.chip_match = chip("", "good")
        self.chip_file.hide(); self.chip_match.hide()
        row.addWidget(self.chip_file); row.addWidget(self.chip_match)
        row.addStretch()
        self.btn_paste = QPushButton("텍스트 붙여넣기")
        self.btn_paste.setCheckable(True)
        self.btn_paste.toggled.connect(lambda on: self.paste_box.setVisible(on))
        btn_file = QPushButton("결과 파일 열기…")
        btn_file.clicked.connect(self.pick_result)
        btn_reset = QPushButton("처음부터")
        btn_reset.clicked.connect(self.reset_session)
        row.addWidget(self.btn_paste); row.addWidget(btn_file); row.addWidget(btn_reset)
        lay.addWidget(bar)

        self.notice = label("", "status")
        self.notice.setWordWrap(True)
        self.notice.setContentsMargins(14, 8, 14, 0)
        self.notice.hide()
        lay.addWidget(self.notice)

        self.left_stack = QStackedWidget()
        self.drop = label("고객이 보낸 결과 파일(.json)을 여기로 끌어다 놓으세요\n여러 개를 넣으면 합쳐집니다\n\n파일이 없으면 [텍스트 붙여넣기]로 고객이 복사해 준 글을 넣을 수 있습니다", "dropzone")
        self.drop.setAlignment(Qt.AlignCenter)
        self.drop.setCursor(Qt.PointingHandCursor)
        self.drop.mousePressEvent = lambda e: self.pick_result()
        empty = QWidget()
        el = QVBoxLayout(empty); el.setContentsMargins(14, 14, 14, 14); el.addWidget(self.drop)
        self.left_stack.addWidget(empty)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["파일", "별점", "메모", "상태"])
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.NoSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        head = self.table.horizontalHeader()
        head.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        head.setSectionResizeMode(0, QHeaderView.Stretch)
        head.setSectionResizeMode(2, QHeaderView.Stretch)
        head.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        head.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.left_stack.addWidget(self.table)
        lay.addWidget(self.left_stack, 1)

        self.paste_box = QWidget()
        pb = QVBoxLayout(self.paste_box); pb.setContentsMargins(14, 8, 14, 12); pb.setSpacing(6)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("고객이 보낸 텍스트(파일 이름 목록)를 붙여넣은 뒤 [추가]")
        self.text.setMaximumHeight(90)
        pb.addWidget(self.text)
        add_row = QHBoxLayout(); add_row.addStretch()
        btn_add = QPushButton("추가"); btn_add.clicked.connect(self.add_text)
        add_row.addWidget(btn_add); pb.addLayout(add_row)
        self.paste_box.hide()
        lay.addWidget(self.paste_box)
        return panel

    def _right_column(self):
        col = QWidget()
        col.setFixedWidth(350)
        lay = QVBoxLayout(col)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        frame, c = card("원본 위치", "갤러리를 만들 때 쓴 폴더")
        self.src_edit = QLineEdit()
        self.src_edit.setPlaceholderText("원본 사진 폴더")
        self.src_edit.editingFinished.connect(self.refresh)
        src_btn = QPushButton("…"); src_btn.setFixedWidth(36); src_btn.clicked.connect(self.pick_src)
        r = QHBoxLayout(); r.addWidget(self.src_edit, 1); r.addWidget(src_btn)
        c.addLayout(r)
        lay.addWidget(frame)

        frame, c = card("복사할 곳")
        self.loc_edit = QLineEdit()
        self.loc_edit.setPlaceholderText("셀렉본을 담을 상위 폴더")
        self.loc_edit.textChanged.connect(lambda _: self.refresh_destination())
        loc_btn = QPushButton("…"); loc_btn.setFixedWidth(36); loc_btn.clicked.connect(self.pick_loc)
        c.addLayout(field("대상 위치", self.loc_edit, loc_btn))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("비우면 결과 파일 이름")
        self.name_edit.textChanged.connect(lambda _: self.refresh_destination())
        c.addLayout(field("폴더 이름", self.name_edit))
        self.save_notes = QCheckBox("별점·메모를 _셀렉결과.txt 로 함께 저장")
        self.save_notes.setChecked(True)
        c.addWidget(self.save_notes)
        c.addWidget(label("원본은 옮기지 않고 복사만 합니다", "cardHint"))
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
        self.status = label("결과 파일과 원본 위치를 지정하세요", "status")
        row.addWidget(self.status, 1)
        self.btn_copy = QPushButton("원본 복사")
        self.btn_copy.setObjectName("primary")
        self.btn_copy.setEnabled(False)
        self.btn_copy.clicked.connect(self.do_copy)
        row.addWidget(self.btn_copy)
        return foot

    # ── 입력 ──
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.add_files([u.toLocalFile() for u in e.mimeData().urls()])

    def pick_result(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "결과 파일 선택", "", "셀렉 결과 (*.json *.txt)")
        if paths:
            self.add_files(paths)

    def add_files(self, paths):
        for p in paths:
            if not p.lower().endswith((".json", ".txt")):
                continue
            try:
                with open(p, encoding="utf-8") as f:
                    self.session.add(parse_any(f.read()))
                self.result_files.append(os.path.basename(p))
                if not self.result_name:
                    self.result_name = os.path.splitext(os.path.basename(p))[0]
            except Exception as ex:
                QMessageBox.warning(self, "파일 오류", "{}: {}".format(os.path.basename(p), ex))
        if self.result_name and not self.name_edit.text().strip():
            self.name_edit.setText(self.result_name)
        self.refresh()

    def add_text(self):
        t = self.text.toPlainText().strip()
        if not t:
            return
        try:
            r = parse_any(t)
        except (ValueError, TypeError) as error:
            QMessageBox.warning(self, "결과 형식 오류", str(error))
            return
        if not r.entries:
            QMessageBox.warning(self, "읽지 못함", "파일 이름을 찾지 못했습니다. 고객이 보낸 내용을 확인하세요.")
            return
        try:
            self.session.add(r)
        except ValueError as error:
            QMessageBox.warning(self, "갤러리 불일치", str(error))
            return
        self.result_files.append("붙여넣은 텍스트")
        self.text.clear()
        self.btn_paste.setChecked(False)
        self.refresh()

    def reset_session(self):
        self.session = RecoverySession()
        self.result_name = ""
        self.result_files = []
        self.refresh()

    def pick_src(self):
        d = QFileDialog.getExistingDirectory(self, "원본 폴더 선택")
        if d:
            self.src_edit.setText(d)
            self.refresh()

    def pick_loc(self):
        d = QFileDialog.getExistingDirectory(self, "대상 위치 선택")
        if d:
            self.loc_edit.setText(d)
            self.refresh()

    # ── 표·매칭 ──
    def _row(self, name, star, memo, state, color):
        r = self.table.rowCount()
        self.table.insertRow(r)
        cells = [QTableWidgetItem(name), QTableWidgetItem("★" * star if star else ""),
                 QTableWidgetItem(memo or ""), QTableWidgetItem(state)]
        cells[1].setForeground(QColor(ACCENT))
        cells[3].setForeground(QColor(color))
        for i, cell in enumerate(cells):
            self.table.setItem(r, i, cell)

    def refresh(self):
        self.table.setRowCount(0)
        self.matched = []
        self.mapping = {}
        src = self.src_edit.text().strip()
        if src and os.path.isdir(src):
            self.mapping = {i.uid: i for i in scan([src])}
        entries = self.session.all_entries()
        notes = []
        if not entries:
            self.left_stack.setCurrentIndex(0)
            self.chip_file.hide(); self.chip_match.hide(); self.notice.hide()
            self.status.setText("결과 파일과 원본 위치를 지정하세요")
            self.btn_copy.setEnabled(False)
            return
        self.left_stack.setCurrentIndex(1)
        files = self.result_files
        self.chip_file.setText(files[0] + (" 외 {}개".format(len(files) - 1) if len(files) > 1 else ""))
        self.chip_file.setVisible(bool(files))
        if any(not entry.fingerprint for entry in entries):
            notes.append("이전 형식·텍스트 결과라 파일 이름으로 찾았습니다. 복사 전에 목록을 확인하세요.")
        missing = self.session.missing_parts()
        if missing:
            notes.append("⚠ 빠진 묶음: {} — 그 결과도 받아서 넣으세요".format(", ".join(str(m) for m in missing)))
        if not self.mapping:
            for e in entries:
                self._row(e.display, e.star, e.memo, "원본 위치 필요", "#777")
            self.chip_match.hide()
            self.status.setText("결과 {}건 · 오른쪽에서 원본 위치를 지정하면 찾습니다".format(len(entries)))
            self.btn_copy.setEnabled(False)
        else:
            matched, unmatched = self.session.match(self.mapping)
            self.matched = matched
            for m in matched:
                self._row(m.item.display, m.entry.star, m.entry.memo, "찾음", GOOD)
            for u in unmatched:
                self._row(u, 0, "", "원본 없음", DANGER)
            total = len(matched) + len(unmatched)
            self.chip_match.setText("찾음 {} / {}".format(len(matched), total))
            set_tone(self.chip_match, "good" if not unmatched else "bad")
            self.chip_match.show()
            self.status.setText("{}장 복사 준비됨{}".format(
                len(matched), " · {}장 원본 없음".format(len(unmatched)) if unmatched else ""))
            self.refresh_destination()
        self.notice.setText("\n".join(notes))
        self.notice.setVisible(bool(notes))

    def refresh_destination(self):
        self.btn_copy.setEnabled(bool(self.matched) and bool(self.loc_edit.text().strip()))

    def do_copy(self):
        self.refresh()
        if not self.matched:
            QMessageBox.warning(self, "확인 필요", "복사할 원본이 없습니다. 원본 위치와 결과를 확인하세요.")
            return
        loc = self.loc_edit.text().strip()
        if not loc:
            QMessageBox.warning(self, "위치 없음", "대상 위치를 지정하세요.")
            return
        folder = safe_folder_name(self.name_edit.text().strip() or self.result_name)
        dest = os.path.join(loc, folder)
        if os.path.isdir(dest):
            ans = QMessageBox.question(
                self, "폴더 있음",
                "이미 있는 폴더 '{}'에 더합니다. 계속할까요?".format(folder))
            if ans != QMessageBox.Yes:
                return
        try:
            report = copy_selected(self.matched, dest, save_notes=self.save_notes.isChecked())
        except OSError:
            QMessageBox.warning(self, "복사 오류", "대상 폴더에 쓰지 못했습니다. 권한과 남은 공간을 확인하세요.")
            return
        msg = "복사 {}장\n위치: {}".format(report["success"], dest)
        if report["renamed_dupes"]:
            msg += "\n이름이 겹친 {}건은 _2 형식으로 바꿨습니다".format(report["renamed_dupes"])
        if report["failed"]:
            msg += "\n실패:\n" + "\n".join(report["failed"])
        self.status.setText("복사 완료 · {}장 → {}".format(report["success"], dest))
        QMessageBox.information(self, "회수 완료", msg)
