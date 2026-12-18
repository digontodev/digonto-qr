"""Result tests for Digonto QR: every style and every kind of content scans back to exactly what was put in."""
import os
import sys

import cv2
import numpy as np

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QByteArray, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402
from PySide6.QtSvg import QSvgRenderer  # noqa: E402

app = QGuiApplication.instance() or QGuiApplication([])
from qrkit import core, payloads, render  # noqa: E402

R = []
det = cv2.QRCodeDetector()
try:
    wechat = cv2.wechat_qrcode_WeChatQRCode()       # a second, stronger reader (like phone apps)
except Exception:  # noqa: BLE001
    wechat = None


def ck(n, ok, x=""):
    R.append((n, bool(ok)))
    print(("PASS " if ok else "FAIL ") + n + (f"  ({x})" if x != "" else ""))


def raster(svg, px=900):
    r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    s = r.defaultSize()
    k = px / max(s.width(), s.height())
    img = QImage(int(s.width() * k), int(s.height() * k), QImage.Format_RGB32)
    img.fill(Qt.white)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    r.render(p)
    p.end()
    b = img.constBits()
    a = np.frombuffer(b, np.uint8).reshape(img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), :3].copy()
    return a


try:
    import zxingcpp
except ImportError:
    zxingcpp = None


def scan(a):
    out = set()
    if zxingcpp is not None:                        # ZXing: the reader inside many phone scanner apps
        out.update(r.text for r in zxingcpp.read_barcodes(a) if r.text)
    v, _, _ = det.detectAndDecode(a)
    if v:
        out.add(v)
    if wechat is not None:
        res, _ = wechat.detectAndDecode(a)
        out.update(x for x in res if x)
    return out


def text_of(qr_text, style=None, level="M"):
    q = core.encode(qr_text, level)
    return scan(raster(render.build_svg(q, style or {})))


cases = {"Link": {"url": "digonto.dev/video"}, "Text": {"text": "Hallo Köln! বাংলা 😀"},
         "Wi-Fi": {"ssid": "Home;Net", "pw": "pa:ss,word", "sec": "WPA"},
         "Contact": {"name": "Razaur Rahman", "tel": "+49 221 123456", "mail": "info@digonto.dev", "org": "Digonto"},
         "E-mail": {"to": "info@digonto.dev", "subject": "Hello", "body": "Two words"},
         "Phone": {"tel": "+49 221 123456"}, "SMS": {"tel": "+49 221 123456", "text": "Hi"},
         "WhatsApp": {"tel": "+49 151 2345678", "text": "Hallo"}, "Location": {"lat": "50.9375", "lon": "6.9603"}}
for kind, v in cases.items():
    try:
        txt = payloads.build(kind, {k2: v2 for k2, v2 in v.items()})
    except Exception as e:  # noqa: BLE001
        ck(f"{kind}: content", False, e)
        continue
    got = text_of(txt)
    ck(f"{kind}: scans back exactly", txt in got and bool(txt), (txt[:60], [g[:60] for g in got]))
link = payloads.build("Link", {"url": "https://digonto.dev"})
for dots in render.DOT_STYLES:
    got = text_of(link, {"dots": dots})
    ck(f"dot style '{dots}' scans", link in got)
for eo in render.EYE_OUTER:
    for ei in render.EYE_INNER:
        got = text_of(link, {"eye_outer": eo, "eye_inner": ei})
        ck(f"eyes {eo}/{ei} scan", link in got)
got = text_of(link, {"gradient": "linear", "fg": "#1D1548", "fg2": "#D8456A", "frame": "rounded"})
ck("gradient + frame scans", link in got)
for lvl in ("L", "M", "Q", "H"):
    long = "https://digonto.dev/?" + "x" * 300
    ck(f"error level {lvl} with a long link scans", long in text_of(long, level=lvl))
# with a logo in the middle (level H)
from PIL import Image  # noqa: E402
import io  # noqa: E402
b = io.BytesIO()
Image.new("RGB", (200, 200), (216, 69, 106)).save(b, "PNG")
q = core.encode(link, "H")
svg = render.build_svg(q, {"plate": "rounded"}, logo={"data": b.getvalue(), "mime": "image/png", "w": 200, "h": 200})
ck("logo in the middle still scans (level H)", link in scan(raster(svg)))
print(f"\n{sum(o for _, o in R)}/{len(R)} passed")
sys.exit(0 if all(o for _, o in R) else 1)
