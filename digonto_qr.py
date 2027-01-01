"""Digonto QR - QR codes for links, Wi-Fi, menus and contacts, with your own style. PySide6 only."""
try:
    from digonto_i18n import tr as _t
except ImportError:  # pragma: no cover
    def _t(s):
        return s

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QMarginsF, QPoint, QPointF, QRectF, QSize, QSizeF, Qt, QTimer
from PySide6.QtGui import (QAction, QColor, QFont, QFontMetricsF, QIcon, QImage, QPageSize, QPainter, QPainterPath, QPdfWriter,
                           QPixmap, QPolygonF)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
                               QPlainTextEdit, QPushButton, QScrollArea, QSlider, QSpinBox, QVBoxLayout, QWidget)

import digonto_ui as ui
from qrkit import __version__ as VERSION
from qrkit import render, social
from qrkit.core import TooLong, encode
from qrkit.payloads import FIELDS, TYPES, build

APP_NAME = "Digonto QR"
SLUG = "digonto-qr"
WIN = sys.platform.startswith("win")
LEVELS = [("Low (7 %)", "L"), ("Medium (15 %)", "M"), ("High (25 %)", "Q"), ("Max (30 %)", "H")]
NICE = {"square": "Square", "rounded": "Rounded", "dots": "Dots", "diamond": "Diamond", "liquid": "Liquid", "leaf": "Leaf",
        "vbars": "Vertical bars", "hbars": "Horizontal bars", "circle": "Circle", "none": "None", "box": "Box", "banner": "Banner"}


# ---- shared recent list (read by Digonto Studio)
def base_dir():
    env = (os.environ.get("DIGONTO_BASE") or os.environ.get("PROTTOY_BASE"))
    return env if env else os.path.dirname(os.path.dirname(HERE))


def add_recent(path):
    rp = os.path.join(base_dir(), "recent.json")
    try:
        with open(rp, encoding="utf-8") as f:
            items = [r for r in json.load(f) if isinstance(r, dict)]
    except (OSError, ValueError):
        items = []
    items = [r for r in items if r.get("path") != path]
    items.insert(0, {"app": SLUG, "path": path, "time": time.time()})
    try:
        os.makedirs(base_dir(), exist_ok=True)
        with open(rp, "w", encoding="utf-8") as f:
            json.dump(items[:40], f)
    except OSError:
        pass


def text_path(text, bold=True):
    """text -> SVG path data, 1 unit = font height; returns {"d", "w"} (no font files needed in the exported SVG)"""
    f = QFont()
    f.setPixelSize(100)
    f.setBold(bold)
    f.setFamilies(["Helvetica Neue", "Segoe UI", "DejaVu Sans", "Arial"])
    p = QPainterPath()
    p.addText(0, 80, f, text)
    out = []
    for i in range(p.elementCount()):
        e = p.elementAt(i)
        if e.type == QPainterPath.MoveToElement:
            out.append(f"M{e.x / 100:.4f} {e.y / 100:.4f}")
        elif e.type == QPainterPath.LineToElement:
            out.append(f"L{e.x / 100:.4f} {e.y / 100:.4f}")
        elif e.type == QPainterPath.CurveToElement:
            c1, c2 = e, p.elementAt(i + 1)
            end = p.elementAt(i + 2)
            out.append(f"C{c1.x / 100:.4f} {c1.y / 100:.4f} {c2.x / 100:.4f} {c2.y / 100:.4f} {end.x / 100:.4f} {end.y / 100:.4f}")
    # close each sub-path
    d = "".join(out).replace("M", "ZM")[1:] + "Z" if out else ""
    return {"d": d, "w": QFontMetricsF(f).horizontalAdvance(text) / 100.0, "text": text}


class ColorButton(QPushButton):
    def __init__(self, color, on_change):
        super().__init__()
        self.setFixedSize(38, 26)
        self.on_change = on_change
        self.set(color)
        self.clicked.connect(self.pick)

    def set(self, c):
        self.color = c
        self.setStyleSheet(f"QPushButton{{background:{c}; border:1px solid #9787A3; border-radius:5px;}}")

    def pick(self):
        c = QColorDialog.getColor(QColor(self.color), self, "Choose a color")
        if c.isValid():
            self.set(c.name().upper())
            self.on_change()


def _shrink(root):
    """the right panel is a fixed 250 px column: let buttons, drop-downs and fields get narrower"""
    from PySide6.QtWidgets import QSizePolicy
    for b in root.findChildren(QPushButton):
        if isinstance(b, ColorButton):
            continue
        p = b.sizePolicy()
        p.setHorizontalPolicy(QSizePolicy.Ignored)
        b.setSizePolicy(p)
        if b.text():
            b.setMinimumWidth(min(70, b.fontMetrics().horizontalAdvance(b.text()) + 16))
    for c in root.findChildren(QComboBox):
        c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        c.setMinimumContentsLength(4)
        c.setMinimumWidth(40)
    for e in root.findChildren(QLineEdit):
        e.setMinimumWidth(40)
    for t in root.findChildren(QLabel):
        t.setWordWrap(False)
        t.setMinimumWidth(0)


def labeled(text):
    l = QLabel(text.upper())
    l.setStyleSheet("/*dg-keep*/font-size:11px; font-weight:700; color:#BBA6CF; letter-spacing:1px; margin-top:4px; background:transparent;")
    return l


class Preview(QLabel):
    """the code on a white card with a soft shadow, in the middle of the dark desk (prototype)"""

    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(260, 260)
        self.setStyleSheet("/*dg-keep*/background:transparent; color:#BBA6CF;")
        self.pix = None

    def show_image(self, img):
        self.pix = QPixmap.fromImage(img)
        self.update()

    def rescale(self):
        self.update()

    def paintEvent(self, e):
        if self.pix is None:
            return super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        side = min(self.width(), self.height()) * 0.62
        side = max(160, min(side, 560))
        pw, ph = self.pix.width(), self.pix.height()
        k = side / max(pw, ph)
        iw, ih = pw * k, ph * k
        pad = side * 0.07
        card = QRectF((self.width() - iw) / 2 - pad, (self.height() - ih) / 2 - pad, iw + 2 * pad, ih + 2 * pad)
        p.setPen(Qt.NoPen)
        for i in range(10, 0, -1):
            g = i * 3.6
            p.setBrush(QColor(0, 0, 0, 9))
            p.drawRoundedRect(card.adjusted(-g, -g + 12, g, g + 12), 22 + g, 22 + g)
        p.setBrush(QColor("#FFFFFF"))
        p.drawRoundedRect(card, 22, 22)
        p.drawPixmap(QRectF(card.left() + pad, card.top() + pad, iw, ih), self.pix, QRectF(self.pix.rect()))


class BulkDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(_t("Many codes from a list"))
        self.resize(520, 440)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("One code per line. Use  name ; text  to choose the file name (for example  table-1 ; https://pizzneapol.de/t/1)."))
        self.box = QPlainTextEdit()
        lay.addWidget(self.box, 1)
        row = QHBoxLayout()
        row.addWidget(QLabel(_t("Format")))
        self.fmt = QComboBox()
        self.fmt.addItems(["PNG", "SVG", "PDF"])
        row.addWidget(self.fmt)
        row.addWidget(QLabel(_t("Size (PNG)")))
        self.px = QSpinBox()
        self.px.setRange(200, 8000)
        self.px.setValue(1200)
        row.addWidget(self.px)
        row.addStretch()
        lay.addLayout(row)
        bb = QDialogButtonBox(QDialogButtonBox.Cancel)
        go = bb.addButton("Choose folder and make codes", QDialogButtonBox.AcceptRole)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def entries(self):
        out = []
        for i, line in enumerate(self.box.toPlainText().splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            name, text = (x.strip() for x in line.split(";", 1)) if ";" in line and not line.lower().startswith(("wifi:", "http")) else (f"code-{len(out) + 1}", line)
            name = "".join(c if c.isalnum() or c in "-_ ." else "_" for c in name) or f"code-{i}"
            out.append((name, text))
        return out


class Main(QMainWindow):
    def __init__(self, path=None):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.icon = ui.app_icon(HERE, SLUG)
        self.setWindowIcon(self.icon)
        ui.fit_window(self, 1240, 800)
        self.setMinimumSize(600, 420)
        self.logo = None
        self.label_cache = {}
        self.fields = {}
        self.kind = "Link"
        self.last_text = ""
        self.project_path = None
        self.build_menu()

        body = QWidget()
        h = QHBoxLayout(body)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.rail = ui.Rail(
            [("new", "new", "New QR code (Ctrl+N)", self.start_new),
             ("open", "open", "Open project (Ctrl+O)", self.open_dialog),
             ("save", "save", "Save project (Ctrl+S)", self.save_project),
             ("export", "export", "Export PNG / SVG (PDF and more: click and choose)", self.rail_export)],
            [("settings", "settings", "Settings and help", self.rail_settings)])
        if "export" in self.rail.buttons:
            self.rail.buttons["export"].setText(_t("  Export PNG / SVG"))
        h.addWidget(self.rail, 0)
        self._toast = None
        editor = QWidget()
        eh = QHBoxLayout(editor)
        eh.setContentsMargins(0, 0, 0, 0)
        eh.setSpacing(0)
        self._more = self.right_panel()              # all the detailed settings: under "More options" in the left panel
        eh.addWidget(self.left_panel(), 0)
        eh.addWidget(self.center_panel(), 1)
        self.start = ui.StartScreen(
            "QR codes for links, Wi-Fi, menus, contacts and more - with your logo and colours",
            [("Create new project", "new", self.start_new, True), ("Open project …", "open", self.open_dialog, False)],
            "or drop a Digonto QR project here", lambda: ui.recent_paths(SLUG), self.open_project)
        from PySide6.QtWidgets import QStackedWidget
        self.centre = QStackedWidget()
        self.centre.addWidget(self.start)
        self.centre.addWidget(editor)
        h.addWidget(self.centre, 1)
        self.setAcceptDrops(True)
        hd = ui.make_header(APP_NAME, "QR codes for links, Wi-Fi, menus and contacts", self.icon, self.about)
        ui.wrap_with_header(self, hd, body)

        self.timer = QTimer(self, singleShot=True, interval=120, timeout=self.update_preview)
        self.build_fields()
        if path and os.path.isfile(path):
            self.open_project(path)
        else:
            self.update_preview()
            self.show_start()
        QTimer.singleShot(300, lambda: setattr(self, "_saved", self._snap()))

    # ---- menu
    def build_menu(self):
        mb = self.menuBar()
        fm = mb.addMenu(_t("File"))
        for text, sc, fn in (("New", "Ctrl+N", self.new), ("Open project ...", "Ctrl+O", self.open_dialog),
                             ("Save project", "Ctrl+S", self.save_project), ("Save project as ...", "Ctrl+Shift+S", lambda: self.save_project(True)), ("Close project", "Ctrl+W", self.new)):
            fm.addAction(QAction(text, self, shortcut=sc, triggered=fn))
        fm.addSeparator()
        for text, fn in (("Export PNG ...", lambda: self.export("png")), ("Export SVG ...", lambda: self.export("svg")),
                         ("Export PDF ...", lambda: self.export("pdf")), ("Many codes from a list ...", self.bulk)):
            fm.addAction(QAction(text, self, triggered=fn))
        fm.addAction(QAction(_t("Copy image"), self, shortcut="Ctrl+C", triggered=self.copy_image))
        fm.addSeparator()
        fm.addAction(QAction(_t("Exit"), self, shortcut="Ctrl+Q", triggered=self.close))
        fm.addAction(QAction(_t("Quit (force)"), self, shortcut="Ctrl+Shift+Q", triggered=lambda: os._exit(0)))
        hm = mb.addMenu(_t("Help"))
        hm.addAction(QAction(_t("About Digonto QR"), self, triggered=self.about))

    def rail_export(self):
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        m.addAction(_t("Save project as …"), lambda: self.save_project(True))
        m.addSeparator()
        m.addAction(_t("Export PNG …"), lambda: self.export("png"))
        m.addAction(_t("Export SVG …"), lambda: self.export("svg"))
        m.addAction(_t("Export PDF …"), lambda: self.export("pdf"))
        m.addSeparator()
        m.addAction(_t("Copy the picture (Ctrl+C)"), self.copy_image)
        m.addAction(_t("Many codes from a list …"), self.bulk)
        b = self.rail.button("export")
        m.exec(b.mapToGlobal(b.rect().bottomLeft()))

    def rail_settings(self):
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        m.addAction(_t("New"), self.start_new)
        m.addAction(_t("Open project …"), self.open_dialog)
        m.addAction(_t("Save project as …"), lambda: self.save_project(True))
        m.addSeparator()
        m.addAction(_t("Many codes from a list …"), self.bulk)
        m.addAction(_t("Copy the picture"), self.copy_image)
        m.addSeparator()
        m.addAction(_t("About Digonto QR"), self.about)
        b = self.rail.button("settings")
        m.exec(b.mapToGlobal(b.rect().bottomRight()) - QPoint(m.sizeHint().width(), -4))

    # ---- panels
    def left_panel(self):
        """prototype: CONTENT (type tabs + the fields), DOTS, EYES, COLORS, LOGO AND FRAME - and More options"""
        outer = QScrollArea()
        outer.setFixedWidth(330)
        outer.setWidgetResizable(True)
        outer.setFrameShape(QFrame.NoFrame)
        outer.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.setObjectName("dgLeft")
        outer.setStyleSheet("/*dg-keep*/QScrollArea#dgLeft{background:transparent; border:none; border-right:1px solid rgba(255,255,255,0.10);}")
        w = QWidget()
        w.setStyleSheet("/*dg-keep*/background:transparent;")
        v = QVBoxLayout(w)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(8)
        v.addWidget(labeled("Content"))
        self.type = QComboBox()                       # (kept: the tabs below drive it)
        self.type.addItems(TYPES)
        self.type.currentTextChanged.connect(self.set_kind)
        self.type.currentTextChanged.connect(lambda _t: self._sync_tiles())
        tabs = QGridLayout()                          # two rows: five tabs do not fit next to each other
        tabs.setSpacing(4)
        self.type_tabs = {}
        for kind, icon in (("Link", "M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"),
                           ("Wi-Fi", "M5 12.5a10 10 0 0 1 14 0M8.5 16a5 5 0 0 1 7 0M2 8.8a15 15 0 0 1 20 0M12 20h.01"),
                           ("Contact", "M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z"),
                           ("Social", "M18 8a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM18 22a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM8.6 13.5l6.8 4M15.4 6.5l-6.8 4")):
            b = self._tab_btn(kind, icon)
            b.clicked.connect(lambda _=False, k=kind: self.type.setCurrentText(k))
            tabs.addWidget(b, len(self.type_tabs) // 3, len(self.type_tabs) % 3, Qt.AlignLeft)
            self.type_tabs[kind] = b
        more = self._tab_btn("More", "M6 9l6 6 6-6")
        more.setToolTip(_t("Text, e-mail, phone, SMS, WhatsApp, location"))
        more.clicked.connect(self._type_menu)
        self.more_tab = more
        tabs.addWidget(more, len(self.type_tabs) // 3, len(self.type_tabs) % 3, Qt.AlignLeft)
        tabs.setColumnStretch(3, 1)
        v.addLayout(tabs)
        self.form_host = QWidget()
        self.form = QFormLayout(self.form_host)
        self.form.setContentsMargins(0, 2, 0, 0)
        self.form.setLabelAlignment(Qt.AlignLeft)
        self.form.setRowWrapPolicy(QFormLayout.WrapAllRows)
        self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.form.setVerticalSpacing(6)
        v.addWidget(self.form_host)
        # DOTS / EYES: tiles
        v.addSpacing(4)
        v.addWidget(labeled("Dots"))
        self.dot_tiles = self._tiles(v, ["square", "rounded", "dots", "leaf", "diamond", "liquid", "vbars", "hbars"], "dot", lambda k: self._set_combo(self.dots, k))
        v.addWidget(labeled("Eyes"))
        self.eye_tiles = self._tiles(v, ["square", "rounded", "circle", "leaf", "diamond"], "eye", self._set_eyes)
        v.addWidget(labeled("Colors"))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.col_tiles = []
        for c in ("#1D1548", "#4A1F6E", "#E8577E", "#000000"):
            b = QPushButton()
            b.setFixedSize(30, 30)
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.setToolTip(_t("Code colour ") + c)
            b.clicked.connect(lambda _=False, c=c: (self.fg.set(c), self.changed(), self._sync_tiles()))
            row.addWidget(b)
            self.col_tiles.append((c, b))
        plus = QPushButton("+")
        plus.setFixedSize(30, 30)
        plus.setToolTip(_t("Other code colour … (gradient, background and eye colours: More options)"))
        plus.setFocusPolicy(Qt.NoFocus)
        plus.setStyleSheet("/*dg-keep*/QPushButton{border:1px solid rgba(255,255,255,0.18); border-radius:8px; background:transparent; color:#F3EAF7; font-size:16px; padding:0;"
                           " min-height:28px; max-height:28px; min-width:28px; max-width:28px;}"
                           " QPushButton:hover{background:rgba(255,255,255,0.08);}")
        plus.clicked.connect(lambda: (self.fg.pick(), self._sync_tiles()))
        row.addWidget(plus)
        row.addStretch(1)
        v.addLayout(row)
        v.addWidget(labeled("Logo and frame"))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.logo_btn = self._pill("Logo", "M3 5h18v14H3zM3 16l5-5 4 4 3-3 6 6M8.5 9.5a1.5 1.5 0 1 0 0-.01")
        self.logo_btn.clicked.connect(self._logo_click)
        self.frame_btn = self._pill("Frame", "M3 7h18v10H3z")
        self.frame_btn.setCheckable(True)
        self.frame_btn.clicked.connect(self._frame_click)
        row.addWidget(self.logo_btn)
        row.addWidget(self.frame_btn)
        row.addStretch(1)
        v.addLayout(row)
        v.addSpacing(6)
        self.more_btn = QPushButton(_t("More options  ▾"))
        self.more_btn.setCheckable(True)
        self.more_btn.setFocusPolicy(Qt.NoFocus)
        self.more_btn.setStyleSheet("/*dg-keep*/QPushButton{border:none; background:transparent; color:#BBA6CF; text-align:left; padding:4px 0; font-size:12px;}"
                                    " QPushButton:hover{color:#FFD08A;}")
        self.more_btn.toggled.connect(self._more_toggled)
        v.addWidget(self.more_btn)
        self.more_box = QWidget()
        mv = QVBoxLayout(self.more_box)
        mv.setContentsMargins(0, 0, 0, 0)
        mv.addWidget(labeled("Error correction"))
        self.level = QComboBox()
        for t, _ in LEVELS:
            self.level.addItem(t)
        self.level.setCurrentIndex(1)
        self.level.currentIndexChanged.connect(self.changed)
        mv.addWidget(self.level)
        inner = self._more.takeWidget()          # the old right column's content, without its own scroll bar
        inner.setMaximumWidth(16777215)
        inner.setStyleSheet("/*dg-keep*/background:transparent;")
        self._more.deleteLater()
        mv.addWidget(inner)
        b = QPushButton(_t("Many codes from a list ..."))
        b.clicked.connect(self.bulk)
        mv.addWidget(b)
        self.more_box.setVisible(False)
        v.addWidget(self.more_box)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("/*dg-keep*/background:rgba(255,255,255,0.05); border-radius:8px; padding:9px; color:#BBA6CF; font-size:12px;")
        v.addWidget(self.hint)
        v.addStretch(1)
        outer.setWidget(w)
        return outer

    # ---- the prototype's small controls
    TILE_QSS = ("/*dg-keep*/QPushButton{border:1px solid rgba(255,255,255,0.18); border-radius:8px; background:transparent; padding:0;"
                " min-height:40px; max-height:40px; min-width:40px; max-width:40px;}"
                " QPushButton:hover{background:rgba(255,255,255,0.08);}"
                " QPushButton:checked{background:rgba(255,179,71,0.16); border:1px solid #FFB347;}")

    def _line_icon(self, d, color="#F3EAF7", size=16):
        fr = getattr(ui, "_dg_frame", None)
        if fr is not None:
            return fr.stroke_icon(d, size, color, 2.0)
        return QIcon()

    def _tab_btn(self, text, d):
        b = QPushButton(" " + text)
        b.setCheckable(True)
        b.setIcon(self._line_icon(d, "#F3EAF7", 14))
        b.setIconSize(QSize(14, 14))
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.NoFocus)
        b.setStyleSheet("/*dg-keep*/QPushButton{border:1px solid transparent; border-radius:8px; background:transparent; padding:6px 8px;"
                        " color:#F3EAF7; font-size:13px;} QPushButton:hover{background:rgba(255,255,255,0.06);}"
                        " QPushButton:checked{background:rgba(255,179,71,0.16); color:#FFD08A;}")
        return b

    def _pill(self, text, d):
        b = QPushButton(" " + text)
        b.setIcon(self._line_icon(d))
        b.setIconSize(QSize(16, 16))
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.NoFocus)
        b.setFixedHeight(32)
        b.setStyleSheet("/*dg-keep*/QPushButton{border:1px solid rgba(255,255,255,0.18); border-radius:8px; background:transparent; padding:0 12px;"
                        " min-height:30px; max-height:30px;"
                        " color:#F3EAF7; font-weight:600; font-size:13px;} QPushButton:hover{background:rgba(255,255,255,0.08);}"
                        " QPushButton:checked{background:rgba(255,179,71,0.16); border:1px solid #FFB347; color:#FFD08A;}")
        return b

    def _tile_icon(self, kind, style):
        pm = QPixmap(36, 36)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#F3EAF7"))
        r = QRectF(9, 9, 18, 18)
        if kind == "eye":
            outer = QPainterPath()
            inner = QPainterPath()
            if style == "circle":
                outer.addEllipse(QRectF(5, 5, 26, 26)); inner.addEllipse(QRectF(9, 9, 18, 18))
            elif style == "rounded":
                outer.addRoundedRect(QRectF(5, 5, 26, 26), 8, 8); inner.addRoundedRect(QRectF(9, 9, 18, 18), 5, 5)
            elif style == "leaf":
                for path, rr, k in ((outer, QRectF(5, 5, 26, 26), 12), (inner, QRectF(9, 9, 18, 18), 8)):
                    path.moveTo(rr.left() + k, rr.top()); path.lineTo(rr.right(), rr.top()); path.lineTo(rr.right(), rr.bottom() - k)
                    path.quadTo(rr.right(), rr.bottom(), rr.right() - k, rr.bottom()); path.lineTo(rr.left(), rr.bottom())
                    path.lineTo(rr.left(), rr.top() + k); path.quadTo(rr.left(), rr.top(), rr.left() + k, rr.top())
            else:
                outer.addRect(QRectF(5, 5, 26, 26)); inner.addRect(QRectF(9, 9, 18, 18))
            p.drawPath(outer.subtracted(inner))
            p.drawPath(QPainterPath(inner).translated(0, 0) if False else self._eye_dot(style))
        elif style == "dots":
            p.drawEllipse(r)
        elif style == "diamond":
            p.drawPolygon(QPolygonF([QPointF(18, 7), QPointF(29, 18), QPointF(18, 29), QPointF(7, 18)]))
        elif style == "liquid":                      # two dots that flow together
            blob = QPainterPath()
            blob.addRoundedRect(QRectF(7, 7, 13, 22), 6.5, 6.5)
            low = QPainterPath()
            low.addRoundedRect(QRectF(7, 16, 22, 13), 6.5, 6.5)
            p.drawPath(blob.united(low))
        elif style in ("vbars", "hbars"):
            for a, b0, ln in ((7, 7, 22), (15, 13, 16), (23, 7, 14)):
                p.drawRoundedRect(QRectF(a, b0, 6, ln) if style == "vbars" else QRectF(b0, a, ln, 6), 3, 3)
        elif style == "rounded":
            p.drawRoundedRect(r, 5, 5)
        elif style == "leaf":
            path = QPainterPath()
            path.moveTo(r.left() + 9, r.top()); path.lineTo(r.right(), r.top()); path.lineTo(r.right(), r.bottom() - 9)
            path.quadTo(r.right(), r.bottom(), r.right() - 9, r.bottom()); path.lineTo(r.left(), r.bottom()); path.lineTo(r.left(), r.top() + 9)
            path.quadTo(r.left(), r.top(), r.left() + 9, r.top())
            p.drawPath(path)
        else:
            p.drawRect(r)
        p.end()
        pm.setDevicePixelRatio(2)
        return QIcon(pm)

    def _eye_dot(self, style):
        q = QPainterPath()
        r = QRectF(13, 13, 10, 10)
        if style == "circle":
            q.addEllipse(r)
        elif style == "diamond":
            q.addPolygon(QPolygonF([QPointF(18, 11), QPointF(25, 18), QPointF(18, 25), QPointF(11, 18), QPointF(18, 11)]))
        elif style == "rounded":
            q.addRoundedRect(r, 3, 3)
        else:
            q.addRect(r)
        return q

    def _tiles(self, v, styles, kind, fn):
        row = QGridLayout()
        row.setSpacing(8)
        per_row = 5 if len(styles) == 5 else 4
        out = {}
        for st in styles:
            b = QPushButton()
            b.setCheckable(True)
            b.setFixedSize(42, 42)
            b.setIcon(self._tile_icon(kind, st))
            b.setIconSize(QSize(18, 18))
            b.setStyleSheet(self.TILE_QSS)
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.setToolTip(NICE.get(st, st) + ("" if kind == "dot" else " eyes"))
            b.clicked.connect(lambda _=False, st=st: (fn(st), self._sync_tiles()))
            row.addWidget(b, len(out) // per_row, len(out) % per_row)
            out[st] = b
        row.setColumnStretch(per_row, 1)
        v.addLayout(row)
        return out

    def _set_combo(self, combo, key):
        i = combo.findData(key)
        if i >= 0:
            combo.setCurrentIndex(i)

    def _set_eyes(self, key):
        self._set_combo(self.eye_outer, {"diamond": "square"}.get(key, key))       # diamond: a square eye with a diamond inside
        self._set_combo(self.eye_inner, {"leaf": "rounded"}.get(key, key))

    def _type_menu(self):
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        for k in TYPES:
            if k not in self.type_tabs:
                m.addAction(k, lambda k=k: self.type.setCurrentText(k))
        m.exec(self.more_tab.mapToGlobal(self.more_tab.rect().bottomLeft()))
        self._sync_tiles()

    def _logo_click(self):
        if self.logo:
            from PySide6.QtWidgets import QMenu
            m = QMenu(self)
            m.addAction(_t("Choose another logo …"), self.pick_logo)
            m.addAction(_t("Remove the logo"), self.clear_logo)
            m.exec(self.logo_btn.mapToGlobal(self.logo_btn.rect().bottomLeft()))
        else:
            self.pick_logo()
        self._sync_tiles()

    def _frame_click(self):
        if self.frame.currentData() == "none":
            self._set_combo(self.frame, "box")
            if not self.label.text().strip():
                self.label.setText(_t("SCAN ME"))
            self.frame_color.set("#1D1548")
            self.label_color.set("#FFFFFF")
        else:
            self._set_combo(self.frame, "none")
        self.changed()
        self._sync_tiles()

    def _more_toggled(self, on):
        self.more_box.setVisible(on)
        self.more_btn.setText(_t("More options  ▴") if on else "More options  ▾")

    def _sync_tiles(self):
        if not hasattr(self, "dot_tiles"):
            return
        for k, b in self.type_tabs.items():
            b.setChecked(self.type.currentText() == k)
        self.more_tab.setChecked(self.type.currentText() not in self.type_tabs)
        for k, b in self.dot_tiles.items():
            b.setChecked(self.dots.currentData() == k)
        for k, b in self.eye_tiles.items():
            b.setChecked(k == ("diamond" if (self.eye_outer.currentData(), self.eye_inner.currentData()) == ("square", "diamond")
                               else self.eye_outer.currentData()))
        fg = QColor(self.fg.color).name().lower()
        for c, b in self.col_tiles:
            on = c.lower() == fg
            b.setStyleSheet(f"/*dg-keep*/QPushButton{{background:{c}; border:{'2px solid #FFFFFF' if on else '1px solid rgba(255,255,255,0.18)'};"
                            " border-radius:8px; padding:0; min-height:28px; max-height:28px; min-width:28px; max-width:28px;}")
        self.logo_btn.setText(_t(" Logo ✓") if self.logo else " Logo")
        self.frame_btn.setChecked(self.frame.currentData() != "none")

    def toast(self, text, ms=4000):
        host = self.preview
        if self._toast is None:
            self._toast = QLabel(host)
            self._toast.setStyleSheet("/*dg-keep*/background:rgba(21,16,47,0.92); color:#F3EAF7; border:1px solid rgba(255,255,255,0.14);"
                                      " border-radius:8px; padding:6px 10px; font-size:12.5px;")
            self._toast_t = QTimer(self, singleShot=True, timeout=self._toast.hide)
        t = self._toast
        t.setText(text)
        t.adjustSize()
        t.move(14, host.height() - t.height() - 14)
        t.show()
        t.raise_()
        self._toast_t.start(max(2000, ms))

    def center_panel(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 10)
        w.setObjectName("dgDesk")
        w.setAttribute(Qt.WA_StyledBackground, True)
        w.setStyleSheet("/*dg-keep*/QWidget#dgDesk{background:#2A2440;}")
        self.preview = Preview()
        v.addWidget(self.preview, 1)
        self.info = QLabel("")
        self.info.setAlignment(Qt.AlignCenter)
        self.info.setStyleSheet("/*dg-keep*/color:#9C8FB5; font-size:12px; background:transparent;")
        v.addWidget(self.info)
        return w

    def right_panel(self):
        sc = QScrollArea()
        sc.setFixedWidth(250)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setStyleSheet("QScrollArea{background:white; border-left:1px solid #DDD3E9;}")
        w = QWidget()
        w.setStyleSheet("background:white;")
        v = QVBoxLayout(w)
        v.setContentsMargins(10, 12, 10, 14)

        def combo(items, cur, nice=True):
            c = QComboBox()
            for i in items:
                c.addItem(NICE.get(i, i), i)
            c.setCurrentIndex(items.index(cur))
            c.currentIndexChanged.connect(self.changed)
            return c

        d = render.DEFAULT
        v.addWidget(labeled("Dots"))
        self.dots = combo(render.DOT_STYLES, "square")
        v.addWidget(self.dots)
        row = QHBoxLayout()
        row.addWidget(QLabel(_t("Dot size")))
        self.dot_size = QSlider(Qt.Horizontal)
        self.dot_size.setRange(50, 100)
        self.dot_size.setValue(100)
        self.dot_size.valueChanged.connect(self.changed)
        row.addWidget(self.dot_size)
        v.addLayout(row)

        v.addWidget(labeled("Corner eyes"))
        self.eye_outer = combo(render.EYE_OUTER, "square")
        self.eye_inner = combo(render.EYE_INNER, "square")
        r2 = QHBoxLayout()
        r2.addWidget(QLabel(_t("Frame")))
        r2.addWidget(self.eye_outer, 1)
        v.addLayout(r2)
        r3 = QHBoxLayout()
        r3.addWidget(QLabel(_t("Center")))
        r3.addWidget(self.eye_inner, 1)
        v.addLayout(r3)
        self.eye_same = QCheckBox(_t("Same as the dots"))
        self.eye_same.setChecked(True)
        self.eye_same.toggled.connect(self.changed)
        self.eye_same.toggled.connect(lambda on: [b.setEnabled(not on) for b in (self.eye_c1, self.eye_c2)])
        v.addWidget(self.eye_same)
        r4 = QHBoxLayout()
        self.eye_c1 = ColorButton("#000000", self.changed)
        self.eye_c2 = ColorButton("#000000", self.changed)
        r4.addWidget(QLabel(_t("Frame")))
        r4.addWidget(self.eye_c1)
        r4.addWidget(QLabel(_t("Dot")))
        r4.addWidget(self.eye_c2)
        r4.addStretch()
        v.addLayout(r4)
        self.eye_c1.setEnabled(False)
        self.eye_c2.setEnabled(False)

        v.addWidget(labeled("Colors"))
        r5 = QHBoxLayout()
        self.fg = ColorButton("#1D1548", self.changed)
        self.fg2 = ColorButton("#C2395C", self.changed)
        self.bg = ColorButton("#FFFFFF", self.changed)
        r5.addWidget(QLabel(_t("Code")))
        r5.addWidget(self.fg)
        r5.addWidget(QLabel(_t("Back")))
        r5.addWidget(self.bg)
        r5.addStretch()
        v.addLayout(r5)
        self.bg_on = QCheckBox(_t("Solid background"))
        self.bg_on.setToolTip(_t("Off = transparent background"))
        self.bg_on.setChecked(True)
        self.bg_on.toggled.connect(self.changed)
        v.addWidget(self.bg_on)
        r6 = QHBoxLayout()
        self.grad = QComboBox()
        for k, t in (("none", "One color"), ("linear", "Gradient"), ("radial", "Radial gradient")):
            self.grad.addItem(t, k)
        self.grad.currentIndexChanged.connect(self.changed)
        r6.addWidget(self.grad, 1)
        r6.addWidget(self.fg2)
        v.addLayout(r6)
        r7 = QHBoxLayout()
        r7.addWidget(QLabel(_t("Angle")))
        self.angle = QSlider(Qt.Horizontal)
        self.angle.setRange(0, 360)
        self.angle.setValue(45)
        self.angle.valueChanged.connect(self.changed)
        r7.addWidget(self.angle)
        v.addLayout(r7)

        v.addWidget(labeled("Logo in the middle"))
        r8 = QHBoxLayout()
        b = QPushButton(_t("Choose ..."))
        b.clicked.connect(self.pick_logo)
        c = QPushButton(_t("Clear"))
        c.clicked.connect(self.clear_logo)
        r8.addWidget(b, 1)
        r8.addWidget(c, 1)
        v.addLayout(r8)
        r9 = QHBoxLayout()
        r9.addWidget(QLabel(_t("Size")))
        self.logo_size = QSlider(Qt.Horizontal)
        self.logo_size.setRange(8, 30)
        self.logo_size.setValue(20)
        self.logo_size.valueChanged.connect(self.changed)
        r9.addWidget(self.logo_size)
        v.addLayout(r9)
        r10 = QHBoxLayout()
        self.plate = combo(render.PLATES, "rounded")
        self.plate_color = ColorButton("#FFFFFF", self.changed)
        r10.addWidget(QLabel(_t("Behind it")))
        r10.addWidget(self.plate, 1)
        r10.addWidget(self.plate_color)
        v.addLayout(r10)

        v.addWidget(labeled("Frame and label"))
        self.frame = combo(render.FRAMES, "none")
        v.addWidget(self.frame)
        self.label = QLineEdit()
        self.label.setPlaceholderText(_t("Text under the code, for example Scan for our menu"))
        self.label.textChanged.connect(self.changed)
        v.addWidget(self.label)
        r11 = QHBoxLayout()
        self.frame_color = ColorButton("#C2395C", self.changed)
        r11.addWidget(QLabel(_t("Color")))
        r11.addWidget(self.frame_color)
        self.label_color = ColorButton("#FFFFFF", self.changed)
        r11.addWidget(QLabel(_t("Text")))
        r11.addWidget(self.label_color)
        r11.addStretch()
        v.addLayout(r11)

        v.addWidget(labeled("Export"))
        r12 = QHBoxLayout()
        for t in ("PNG", "SVG", "PDF"):
            b = QPushButton(t)
            b.clicked.connect(lambda _=False, t=t: self.export(t.lower()))
            r12.addWidget(b)
        v.addLayout(r12)
        r13 = QHBoxLayout()
        r13.addWidget(QLabel(_t("PNG size")))
        self.png_px = QSpinBox()
        self.png_px.setRange(200, 10000)
        self.png_px.setValue(2000)
        self.png_px.setSuffix(" px")
        r13.addWidget(self.png_px)
        v.addLayout(r13)
        sv = QPushButton(_t("Save project"))
        sv.setObjectName("primary")
        sv.clicked.connect(lambda: self.save_project())
        v.addWidget(sv)
        v.addStretch(1)
        _shrink(w)
        w.setMaximumWidth(234)
        sc.setWidget(w)
        return sc

    # ---- fields
    def set_kind(self, kind):
        self.kind = kind
        self.build_fields()
        self._social_logo()
        self.changed()

    def build_fields(self, values=None):
        while self.form.rowCount():
            self.form.removeRow(0)
        self.fields = {}
        for key, label, kind, default in FIELDS[self.kind]:
            val = (values or {}).get(key, default)
            if kind == "multi":
                w = QPlainTextEdit(val)
                w.setFixedHeight(90)
                w.textChanged.connect(self.changed)
            elif kind.startswith("choice:"):
                w = QComboBox()
                w.addItems(kind[7:].split(","))
                if key == "net":
                    w.setIconSize(QSize(18, 18))
                    w.setMaxVisibleItems(12)
                    for i, name in enumerate(social.NAMES):
                        w.setItemIcon(i, QIcon(QPixmap.fromImage(self._social_image(name, 54))))
                w.setCurrentText(val)
                w.currentIndexChanged.connect(self.changed)
                if key == "net":
                    w.currentIndexChanged.connect(self._social_logo)
            else:
                w = QLineEdit(val)
                w.textChanged.connect(self.changed)
            self.fields[key] = w
            self.form.addRow(label, w)
        first = self.fields.get("user") or next(iter(self.fields.values()))
        first.setFocus()
        self._social_hint()

    # ---- social networks: the logo follows the drop-down (your own logo always stays)
    @staticmethod
    def _social_image(net, px):
        img = QImage(px, px, QImage.Format_ARGB32)
        img.fill(0)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        QSvgRenderer(QByteArray(social.logo_svg(net).encode())).render(p, QRectF(0, 0, px, px))
        p.end()
        return img

    def _social_hint(self):
        if self.kind == "Social":
            net = self.fields["net"].currentText()
            self.form.labelForField(self.fields["user"]).setText(social.NETS[net][2])
            self.fields["user"].setPlaceholderText(social.NETS[net][1].format("...").split("://")[1])

    def _social_logo(self, *_):
        self._social_hint()
        if self.logo and not self.logo.get("auto"):
            return
        if self.kind == "Social":
            net = self.fields["net"].currentText()
            self._set_logo(self._social_image(net, 480))
            self.logo["auto"] = net
        else:
            self.logo = None

    def values(self):
        out = {}
        for k, w in self.fields.items():
            out[k] = w.toPlainText() if isinstance(w, QPlainTextEdit) else (w.currentText() if isinstance(w, QComboBox) else w.text())
        return out

    # ---- state -> picture
    def changed(self, *_):
        self.timer.start()

    def style(self):
        return {"dots": self.dots.currentData(), "dot_size": self.dot_size.value() / 100, "eye_outer": self.eye_outer.currentData(),
                "eye_inner": self.eye_inner.currentData(), "eye_same": self.eye_same.isChecked(),
                "eye_outer_color": self.eye_c1.color, "eye_inner_color": self.eye_c2.color, "fg": self.fg.color,
                "fg2": self.fg2.color, "gradient": self.grad.currentData(), "angle": self.angle.value(), "bg": self.bg.color,
                "bg_on": self.bg_on.isChecked(), "logo_size": self.logo_size.value() / 100, "plate": self.plate.currentData(),
                "plate_color": self.plate_color.color, "frame": self.frame.currentData(), "frame_color": self.frame_color.color,
                "label_color": self.label_color.color}

    def label_data(self):
        t = self.label.text().strip()
        if not t:
            return None
        if t not in self.label_cache:
            self.label_cache = {t: text_path(t)}
        return self.label_cache[t]

    def make_qr(self, text, st=None, logo=None):
        st = st or self.style()
        idx = self.level.currentIndex()
        lvl = LEVELS[idx][1]
        qr = encode(text, lvl)
        if logo:
            for lv in "MQH":
                if "LMQH".index(lv) >= "LMQH".index(lvl):
                    q2 = encode(text, lv)
                    if render.coverage(q2, {**render.DEFAULT, **st}, logo) <= {"M": 0.06, "Q": 0.11, "H": 0.17}[lv]:
                        return q2
            return encode(text, "H")
        return qr

    def svg(self, text=None, px=10):
        text = self.current_text() if text is None else text
        if not text:
            return None
        st = self.style()
        qr = self.make_qr(text, st, self.logo)
        return render.build_svg(qr, st, self.logo, self.label_data(), px), qr

    def current_text(self):
        return build(self.kind, self.values())

    def update_preview(self):
        text = self.current_text()
        self.last_text = text
        if not text:
            self.preview.clear()
            self.preview.pix = None
            self.preview.setText(_t("Fill in the form on the left"))
            self.info.setText("")
            self.hint.setText(_t("Your code appears here while you type."))
            return
        try:
            svg, qr = self.svg(text)
        except TooLong:
            self.preview.pix = None
            self.preview.setText(_t("Too much text for one QR code.\nShorten it or lower the error correction."))
            self.info.setText("")
            return
        self.svg_text, self.qr = svg, qr
        img = self.raster(svg, 900)
        self.preview.setText("")
        self.preview.show_image(img)
        self._sync_tiles()
        fr = getattr(self, "_dg_frame", None)
        if fr is not None:
            nm = os.path.splitext(os.path.basename(self.project_path))[0] if self.project_path else f"{self.kind} code"
            fr.set_subtitle("· " + nm)
        n = qr.size
        self.info.setText(f"Version {qr.version}  -  {n} x {n} modules  -  correction {qr.level}  -  {len(text.encode())} bytes")
        notes = []
        st = self.style()
        if self.logo:
            notes.append(f"Logo in the middle: correction was raised to {qr.level} so the code still scans.")
        if not st["bg_on"] and not self.logo:
            notes.append("Transparent background: put the code on a light, calm surface.")
        if self.contrast(st) < 3:
            notes.append("Low contrast between code and background - phones may not read it. Use a darker code color.")
        self.hint.setText(" ".join(notes) or "Higher correction keeps the code readable with a logo or a small scratch. Test with your phone before printing.")

    @staticmethod
    def lum(c):
        c = QColor(c)
        f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(c.redF()) + 0.7152 * f(c.greenF()) + 0.0722 * f(c.blueF())

    def contrast(self, st):
        if not st["bg_on"]:
            return 21
        cols = [st["fg"]] + ([st["fg2"]] if st["gradient"] != "none" else [])
        a = self.lum(st["bg"])
        worst = 21
        for c in cols:
            b = self.lum(c)
            hi, lo = max(a, b), min(a, b)
            worst = min(worst, (hi + 0.05) / (lo + 0.05))
        if st["bg"] and a < min(self.lum(c) for c in cols):
            worst = min(worst, 1.5)          # light code on dark background: many scanners fail
        return worst

    @staticmethod
    def raster(svg, px, transparent=False):
        r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
        sz = r.defaultSize()
        h = max(1, round(px * sz.height() / max(1, sz.width())))
        img = QImage(px, h, QImage.Format_ARGB32)
        img.fill(0 if transparent else 0xFFFFFFFF)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        r.render(p, QRectF(0, 0, px, h))
        p.end()
        return img

    # ---- logo
    def pick_logo(self):
        path, _ = QFileDialog.getOpenFileName(self, _t("Choose a logo"), "", "Images (*.png *.jpg *.jpeg *.webp *.bmp *.svg)")
        if not path:
            return
        img = QImage(path)
        if path.lower().endswith(".svg"):
            r = QSvgRenderer(path)
            if r.isValid():
                s = r.defaultSize()
                k = 512 / max(s.width(), s.height(), 1)
                img = QImage(int(s.width() * k), int(s.height() * k), QImage.Format_ARGB32)
                img.fill(0)
                p = QPainter(img)
                r.render(p)
                p.end()
        if img.isNull():
            QMessageBox.warning(self, APP_NAME, "This image could not be opened.")
            return
        if max(img.width(), img.height()) > 700:
            img = img.scaled(700, 700, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self._set_logo(img)
        self.changed()

    def _set_logo(self, img):
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.WriteOnly)
        img.save(buf, "PNG")
        self.logo = {"data": bytes(ba), "mime": "image/png", "w": img.width(), "h": img.height()}

    def clear_logo(self):
        self.logo = None
        self.changed()

    # ---- export
    def ask(self, ext, title):
        path, _ = QFileDialog.getSaveFileName(self, title, f"qr-code.{ext}", f"{ext.upper()} (*.{ext})")
        if path and not path.lower().endswith("." + ext):
            path += "." + ext
        return path

    def write_file(self, fmt, path, text, px=None):
        svg, _qr = self.svg(text)
        if fmt == "svg":
            with open(path, "w", encoding="utf-8") as f:
                f.write(svg)
        elif fmt == "png":
            img = self.raster(svg, px or self.png_px.value(), transparent=not self.bg_on.isChecked())
            if not img.save(path, "PNG"):
                raise OSError("could not write the file")
        else:
            r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
            s = r.defaultSize()
            w_mm = 80.0
            h_mm = w_mm * s.height() / s.width()
            pw = QPdfWriter(path)
            pw.setResolution(600)
            pw.setPageSize(QPageSize(QSizeF(w_mm, h_mm), QPageSize.Millimeter))
            pw.setPageMargins(QMarginsF(0, 0, 0, 0))
            pw.setTitle(_t("QR code"))
            p = QPainter(pw)
            r.render(p, QRectF(0, 0, pw.width(), pw.height()))
            p.end()

    def export(self, fmt):
        text = self.current_text()
        if not text:
            QMessageBox.information(self, APP_NAME, "Fill in the form first.")
            return
        path = self.ask(fmt, f"Export {fmt.upper()}")
        if not path:
            return
        try:
            self.write_file(fmt, path, text)
        except (OSError, TooLong) as e:
            QMessageBox.warning(self, APP_NAME, f"Could not save:\n{e}")
            return
        self.toast(f"Saved {path}", 6000)

    def copy_image(self):
        if getattr(self, "svg_text", None):
            QApplication.clipboard().setImage(self.raster(self.svg_text, 1200))
            self.toast("Copied the picture", 3000)

    def bulk(self):
        dlg = BulkDialog(self)
        if not dlg.exec():
            return
        items = dlg.entries()
        if not items:
            return
        folder = QFileDialog.getExistingDirectory(self, _t("Save the codes in this folder"))
        if not folder:
            return
        fmt = dlg.fmt.currentText().lower()
        ok, bad = 0, []
        for name, text in items:
            try:
                self.write_file(fmt, os.path.join(folder, f"{name}.{fmt}"), text, dlg.px.value())
                ok += 1
            except (OSError, TooLong) as e:
                bad.append(name)
        msg = f"{ok} code(s) saved in\n{folder}"
        if bad:
            msg += "\n\nToo long or not saved: " + ", ".join(bad)
        QMessageBox.information(self, APP_NAME, msg)

    # ---- project files (.dqr; older .pqr still open)
    def project(self):
        import base64
        d = {"app": SLUG, "version": 1, "kind": self.kind, "values": self.values(), "level": self.level.currentIndex(),
             "style": self.style(), "label": self.label.text()}
        if self.logo:
            d["logo"] = {**{k: v for k, v in self.logo.items() if k != "data"}, "data": base64.b64encode(self.logo["data"]).decode()}
        return d

    def _snap(self):
        try:
            return json.dumps(self.project(), sort_keys=True, default=str)
        except Exception:                      # noqa: BLE001
            return ""

    def maybe_save(self):
        """True when it is fine to leave this project (asks to save when it has changes)"""
        if self._snap() == getattr(self, "_saved", None):
            return True
        r = QMessageBox.question(self, APP_NAME, "Save changes to this project?", QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if r == QMessageBox.Save:
            self.save_project()
            return self._snap() == getattr(self, "_saved", None)
        return r == QMessageBox.Discard

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            if self.centre.currentIndex() == 0:
                self.start.set_dropping(True)

    def dragLeaveEvent(self, e):
        self.start.set_dropping(False)

    def dropEvent(self, e):
        self.start.set_dropping(False)
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if p.lower().endswith((".dqr", ".pqr")) and self.maybe_save():
                self.open_project(p)
                break

    def show_start(self):
        self.start.refresh()
        self.centre.setCurrentIndex(0)
        self.rail.set_enabled(["save", "export"], False)

    def show_editor(self):
        self.centre.setCurrentIndex(1)
        self.rail.set_enabled(["save", "export"], True)

    def start_new(self):
        self.new()
        self.show_editor()

    def new(self):
        if not self.maybe_save():
            return
        self.project_path = None
        self.type.setCurrentText("Link")
        self.build_fields()
        self.logo = None
        self.label.clear()
        self.changed()
        self._saved = self._snap()

    def open_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, _t("Open project"), "", "Digonto QR project (*.dqr *.pqr)")
        if path and self.maybe_save():
            self.open_project(path)

    def open_project(self, path):
        import base64
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            self.type.blockSignals(True)
            self.type.setCurrentText(d["kind"])
            self.type.blockSignals(False)
            self.kind = d["kind"]
            self.build_fields(d.get("values"))
            self.level.setCurrentIndex(int(d.get("level", 1)))
            s = d.get("style", {})
            for name, widget in (("dots", self.dots), ("eye_outer", self.eye_outer), ("eye_inner", self.eye_inner),
                                 ("gradient", self.grad), ("plate", self.plate), ("frame", self.frame)):
                i = widget.findData(s.get(name))
                if i >= 0:
                    widget.setCurrentIndex(i)
            self.dot_size.setValue(int(s.get("dot_size", 1) * 100))
            self.eye_same.setChecked(s.get("eye_same", True))
            for w, k in ((self.eye_c1, "eye_outer_color"), (self.eye_c2, "eye_inner_color"), (self.fg, "fg"), (self.fg2, "fg2"),
                         (self.bg, "bg"), (self.plate_color, "plate_color"), (self.frame_color, "frame_color"), (self.label_color, "label_color")):
                if k in s:
                    w.set(s[k])
            self.bg_on.setChecked(s.get("bg_on", True))
            self.angle.setValue(int(s.get("angle", 45)))
            self.logo_size.setValue(int(s.get("logo_size", 0.2) * 100))
            self.label.setText(d.get("label", ""))
            lg = d.get("logo")
            self.logo = {**lg, "data": base64.b64decode(lg["data"])} if lg else None
        except (OSError, ValueError, KeyError) as e:
            QMessageBox.warning(self, APP_NAME, f"This project could not be opened:\n{e}")
            return
        self.project_path = path
        add_recent(path)
        self.update_preview()
        self._saved = self._snap()
        self.show_editor()

    def save_project(self, as_new=False):
        path = self.project_path
        if as_new or not path:
            path = self.ask("dqr", "Save project")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.project(), f)
        except OSError as e:
            QMessageBox.warning(self, APP_NAME, f"Could not save:\n{e}")
            return
        self.project_path = path
        add_recent(path)
        self._saved = self._snap()
        self.toast(f"Saved {path}", 5000)

    def closeEvent(self, ev):
        if not self.maybe_save():
            ev.ignore()
            return
        ev.accept()
        QApplication.instance().quit()
        QTimer.singleShot(1500, lambda: os._exit(0))

    def about(self):
        html = ("<p>QR codes for links, Wi-Fi, menus, contacts and more, with your own dots, corner eyes, colours, gradient, "
                "logo and frame. Export PNG, SVG or PDF; make many codes from a list.</p>"
                "<p>The QR encoder is built into this program (no extra QR library).</p>")
        fr = getattr(ui, "_dg_frame", None)
        if fr is not None and hasattr(fr, "about_window"):
            fr.about_window(self, APP_NAME, VERSION, html, self.icon)
        else:
            QMessageBox.about(self, f"About {APP_NAME}", f"<h3>{APP_NAME} {VERSION}</h3>" + html)


def main():
    if "--version" in sys.argv:
        print(VERSION)
        return
    ui.mac_app_name(APP_NAME)
    app = QApplication(sys.argv)
    if ui.forward_to_running(SLUG, sys.argv[1:]):
        os._exit(0)
    ui.setup_app(app, APP_NAME, SLUG, ui.app_icon(HERE, SLUG))
    path = next((a for a in sys.argv[1:] if os.path.isfile(a)), None)
    w = Main(path)
    w.show()
    _extra = []

    def _new_window(p):
        x = Main(p)
        x.show()
        _extra.append(x)
        return x
    ui.serve_single(SLUG, w, _new_window)
    rc = app.exec()
    os._exit(rc)


if __name__ == "__main__":
    main()
