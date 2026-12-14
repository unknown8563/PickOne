# -*- coding: utf-8 -*-
"""Unknown 공통 다크 테마(LogMapping·RawBaker 색 체계) + 헤더 + About (ONE LINK 기준)."""
import os
import sys

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

# LogMapping resources/index.html 과 같은 값 (브랜드 통일)
BG0, BG1, BG2, BG3 = "#0a0a0a", "#111111", "#181818", "#1f1f1f"
BD, BD2 = "#252525", "#2e2e2e"
T0, T1, T2 = "#f0ece8", "#bcb6b1", "#aaa29e"
ACCENT, ACCENT2 = "#D35400", "#B34700"
GOOD, WARN, DANGER = "#1D9E75", "#E86A00", "#ff5555"
SUBTITLE = "Photo selection & delivery"

QSS = """
* {{ font-family: 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif; font-size: 13px; }}
QMainWindow, QDialog {{ background: {bg1}; }}
QWidget {{ background: transparent; color: {t0}; }}
QWidget#body {{ background: {bg0}; }}
QWidget#brandHeader, QWidget#tabBar, QWidget#footBar {{ background: {bg1}; }}
QWidget#brandHeader {{ border-bottom: 1px solid {bd}; }}
QWidget#tabBar {{ border-bottom: 1px solid {bd}; }}
QWidget#footBar {{ border-top: 1px solid {bd}; }}
QFrame#card, QFrame#panel {{ background: {bg1}; border: 1px solid {bd}; border-radius: 10px; }}
QFrame#panelBar {{ border: none; border-bottom: 1px solid {bd}; border-radius: 0; }}
QLabel#cardTitle {{ color: {acc}; font-size: 12px; font-weight: bold; }}
QLabel#cardHint, QLabel#muted {{ color: #777; font-size: 11px; }}
QLabel#fieldLabel {{ color: {t2}; font-size: 12px; }}
QLabel#panelTitle {{ font-weight: bold; }}
QLabel#chip {{ background: {bg3}; border: 1px solid {bd2}; border-radius: 10px; padding: 2px 9px; color: {t1}; font-size: 12px; }}
QLabel#chip[tone="acc"] {{ color: {acc}; border-color: #5a2a0a; background: #2a1608; }}
QLabel#chip[tone="good"] {{ color: {good}; border-color: #0f4a38; background: #0b241c; }}
QLabel#chip[tone="bad"] {{ color: {danger}; border-color: #5a1a1a; background: #2a0c0c; }}
QLabel#status {{ color: {t1}; font-size: 12px; }}
QLabel#logoSlot {{ border: 1px solid {bd2}; border-radius: 8px; background: {bg2}; color: #666; font-size: 11px; }}
QLabel#dropzone {{ border: 2px dashed #3a3a3a; border-radius: 10px; color: {t2}; padding: 26px; font-size: 14px; }}
QLabel#dropzone[drag="true"], QLabel#dropmini[drag="true"] {{ border-color: {acc}; color: {acc}; }}
QLabel#dropmini {{ border: 1px dashed #3a3a3a; border-radius: 8px; color: #777; font-size: 12px; padding: 9px; }}
QPushButton#tab {{ background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0;
  color: {t2}; font-weight: bold; padding: 11px 22px 9px; }}
QPushButton#tab:checked {{ color: {t0}; border-bottom-color: {acc}; }}
QPushButton#tab:hover {{ color: {t0}; }}
QPushButton {{ background: transparent; border: 1px solid {bd2}; border-radius: 6px; padding: 6px 12px; color: {t1}; }}
QPushButton:hover {{ border-color: {acc}; color: {t0}; }}
QPushButton:disabled {{ color: #555; border-color: {bd}; }}
QPushButton#primary {{ background: {acc}; color: white; font-weight: bold; font-size: 14px; border: none; border-radius: 7px; padding: 10px 26px; }}
QPushButton#primary:hover {{ background: #e05e08; }}
QPushButton#primary:pressed {{ background: {acc2}; }}
QPushButton#primary:disabled {{ background: #4a2610; color: #a08070; }}
QPushButton#seg {{ border-radius: 0; padding: 6px 0; color: {t2}; }}
QPushButton#seg:checked {{ background: #2a1608; color: {acc}; border-color: #5a2a0a; }}
QLineEdit, QSpinBox, QComboBox, QTextEdit, QPlainTextEdit {{
  background: {bg2}; border: 1px solid {bd2}; border-radius: 6px; padding: 6px 8px; color: {t0}; }}
QLineEdit:focus, QSpinBox:focus, QTextEdit:focus, QPlainTextEdit:focus {{ border-color: {acc}; }}
QProgressBar {{ background: {bg3}; border: none; border-radius: 3px; max-height: 6px; }}
QProgressBar::chunk {{ background: {acc}; border-radius: 3px; }}
QListWidget, QTableWidget {{ background: transparent; border: none; }}
QListWidget::item:selected {{ background: #2a1608; }}
QTableWidget {{ gridline-color: transparent; }}
QTableWidget {{ color: {t1}; }}
QTableWidget::item {{ border-bottom: 1px solid #1a1a1a; padding: 4px 8px; }}
QHeaderView::section {{ background: {bg1}; color: #777; border: none; border-bottom: 1px solid {bd}; padding: 6px 8px; }}
QCheckBox {{ color: {t1}; }}
QGroupBox {{ border: 1px solid {bd}; border-radius: 8px; margin-top: 10px; padding-top: 14px; }}
QGroupBox::title {{ color: {acc}; subcontrol-origin: margin; left: 10px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {bd2}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QToolTip {{ background: {bg3}; color: {t0}; border: 1px solid {bd2}; }}
""".format(bg0=BG0, bg1=BG1, bg2=BG2, bg3=BG3, bd=BD, bd2=BD2, t0=T0, t1=T1, t2=T2,
           acc=ACCENT, acc2=ACCENT2, good=GOOD, danger=DANGER)


def asset_path(name):
    base = getattr(sys, "_MEIPASS",
                   os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    return os.path.join(base, "assets", name)


def load_fonts():
    from PyQt5.QtGui import QFontDatabase
    for name in ('Pretendard-Regular.ttf', 'Pretendard-Bold.ttf', 'Rajdhani-Bold.ttf'):
        if QFontDatabase.addApplicationFont(asset_path('fonts/' + name)) < 0:
            raise RuntimeError('브랜드 글꼴을 읽을 수 없습니다: ' + name)


# ── 작은 공통 위젯 ──
def label(text, name=None):
    w = QLabel(text)
    if name:
        w.setObjectName(name)
    return w


def chip(text, tone=None):
    w = label(text, "chip")
    if tone:
        w.setProperty("tone", tone)
    return w


def set_tone(widget, tone):
    widget.setProperty("tone", tone or "")
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def card(title, hint=None):
    """오른쪽 설정 카드: (프레임, 내용 레이아웃)."""
    frame = QFrame()
    frame.setObjectName("card")
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(14, 12, 14, 12)
    lay.setSpacing(8)
    head = QHBoxLayout()
    head.addWidget(label(title, "cardTitle"))
    head.addStretch()
    if hint:
        head.addWidget(label(hint, "cardHint"))
    lay.addLayout(head)
    return frame, lay


def field(text, widget, *extra):
    row = QHBoxLayout()
    row.setSpacing(8)
    key = label(text, "fieldLabel")
    key.setFixedWidth(64)
    row.addWidget(key)
    row.addWidget(widget, 1)
    for w in extra:
        row.addWidget(w)
    return row


def icon_pixmap(size):
    return QPixmap(asset_path('pickone_icon.png')).scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)


def brand_header(parent, on_about):
    """ONE LINK 기준 44px 헤더 (RawBaker ui/brand.py 와 같은 구성)."""
    bar = QWidget(parent)
    bar.setObjectName('brandHeader')
    bar.setAttribute(Qt.WA_StyledBackground, True)
    bar.setFixedHeight(44)
    row = QHBoxLayout(bar)
    row.setContentsMargins(14, 0, 14, 0)
    row.setSpacing(9)
    icon = QLabel()
    icon.setPixmap(icon_pixmap(36))
    icon.setFixedSize(36, 36)
    row.addWidget(icon)
    word = QLabel('Pick<span style="color:{}">One</span>'.format(ACCENT))
    word.setStyleSheet('font-family:Rajdhani;font-size:29px;font-weight:700;')
    row.addWidget(word)
    sub = QLabel(SUBTITLE)
    sub.setStyleSheet('font-size:11px;color:#666;')
    row.addWidget(sub)
    row.addStretch()
    credit = QLabel('PickOne · Unknown')
    credit.setStyleSheet('font-size:11px;color:#666;')
    row.addWidget(credit)
    button = QPushButton('?')
    button.setFixedSize(24, 24)
    button.setAccessibleName('PickOne 정보')
    button.setToolTip('PickOne 정보')
    button.setStyleSheet('QPushButton {border:1px solid #777;border-radius:12px;padding:0;color:#bbb;font-size:12px;}'
                         'QPushButton:hover {border-color:#D35400;color:#D35400;}')
    button.clicked.connect(on_about)
    row.addWidget(button)
    return bar


def create_about(parent):
    import platform
    from pathlib import Path
    from PyQt5.QtCore import QUrl
    from PyQt5.QtGui import QDesktopServices
    from PyQt5.QtWidgets import QScrollArea, QPlainTextEdit, QApplication
    from .. import RELEASE_LABEL
    from .update_panel import UpdatePanel
    dlg = QDialog(parent)
    dlg.setWindowTitle('PickOne 정보')
    dlg.setStyleSheet(QSS)
    screen = QApplication.primaryScreen().availableGeometry()
    dlg.resize(min(420, screen.width()), min(640, screen.height() - 40))
    layout = QVBoxLayout(dlg)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)
    banner = QWidget()
    banner.setAttribute(Qt.WA_StyledBackground, True)
    banner.setFixedHeight(90)
    banner.setStyleSheet('background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #C0390B,stop:1 #D35400);')
    row = QHBoxLayout(banner)
    row.setContentsMargins(20, 0, 20, 0)
    row.setSpacing(14)
    icon = QLabel()
    icon.setPixmap(icon_pixmap(60))
    row.addWidget(icon)
    titles = QVBoxLayout()
    titles.setSpacing(0)
    titles.addStretch()
    title = QLabel('PickOne')
    title.setStyleSheet("font-family:Rajdhani;font-size:29px;font-weight:bold;color:white;")
    subtitle = QLabel(SUBTITLE)
    subtitle.setStyleSheet('font-size:11px;color:rgba(255,255,255,0.75);')
    titles.addWidget(title)
    titles.addWidget(subtitle)
    titles.addStretch()
    row.addLayout(titles, 1)
    layout.addWidget(banner)

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    content = QWidget()
    body = QVBoxLayout(content)
    body.setContentsMargins(20, 16, 20, 16)
    body.setSpacing(7)

    def info(key_text, value, accent=False):
        line = QHBoxLayout()
        key = QLabel(key_text)
        key.setFixedWidth(70)
        key.setStyleSheet('font-size:11px;color:#777;')
        line.addWidget(key)
        if isinstance(value, str):
            value = QLabel(value)
            value.setWordWrap(True)
            value.setStyleSheet('font-size:12px;font-weight:bold;color:' + (ACCENT if accent else T0) + ';')
        line.addWidget(value, 1)
        body.addLayout(line)

    channel = QPushButton('▶ @unknown8563')
    channel.setStyleSheet('QPushButton{color:#ff4444;text-align:left;border:none;padding:0;font-size:12px;font-weight:bold;} QPushButton:hover{color:#ff7777;}')
    channel.setCursor(Qt.PointingHandCursor)
    channel.clicked.connect(lambda: QDesktopServices.openUrl(QUrl('https://www.youtube.com/@unknown8563')))
    info('프로젝트', 'PickOne', True)
    info('제작', 'Unknown', True)
    info('연도', '2026')
    info('버전', RELEASE_LABEL)
    info('유튜브', channel)
    info('엔진', 'PyQt5 · Pillow · pillow-heif')
    info('플랫폼', platform.system() + ' · ' + platform.machine())
    desc = QLabel('사진 갤러리를 보내고, 고객이 고른 결과로 원본을 찾아 복사합니다.')
    desc.setWordWrap(True)
    desc.setStyleSheet('color:#777;font-size:11px;padding-top:6px;')
    body.addWidget(desc)
    body.addWidget(UpdatePanel(parent.updates))
    body.addStretch()
    scroll.setWidget(content)
    layout.addWidget(scroll, 1)

    foot = QWidget()
    foot.setObjectName('footBar')
    foot.setAttribute(Qt.WA_StyledBackground, True)
    footer = QHBoxLayout(foot)
    footer.setContentsMargins(16, 10, 16, 10)
    licenses = QPushButton('글꼴 라이선스')
    ok = QPushButton('확인')
    ok.setObjectName('primary')
    ok.setStyleSheet('padding:6px 24px;font-size:13px;')

    def show_licenses():
        child = QDialog(dlg)
        child.setWindowTitle('글꼴 라이선스')
        child.setStyleSheet(QSS)
        child.resize(500, 450)
        child_layout = QVBoxLayout(child)
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText('\n\n'.join(Path(asset_path('fonts/' + name + '-OFL.txt')).read_text(encoding='utf-8')
                                      for name in ('Rajdhani', 'Pretendard')))
        child_layout.addWidget(text)
        back = QPushButton('About으로 돌아가기')
        back.clicked.connect(child.accept)
        child_layout.addWidget(back)
        child.exec_()

    licenses.clicked.connect(show_licenses)
    ok.clicked.connect(dlg.accept)
    footer.addWidget(licenses)
    footer.addStretch()
    footer.addWidget(ok)
    layout.addWidget(foot)
    return dlg


def show_about(parent):
    dlg = create_about(parent)
    dlg.exec_()
    dlg.deleteLater()
