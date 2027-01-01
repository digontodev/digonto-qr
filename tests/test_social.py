"""Social tab: links are right, and every network's code scans with its logo in the middle."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, HERE)
import tempfile  # noqa: E402

os.environ["DIGONTO_BASE"] = tempfile.mkdtemp()
import numpy as np  # noqa: E402
import zxingcpp  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
import digonto_qr as q  # noqa: E402
from qrkit import social  # noqa: E402

bad = 0


def ck(name, ok, x=""):
    global bad
    bad += not ok
    print(("PASS " if ok else "FAIL ") + name, x if not ok else "")


for net, text, want in (
        ("Instagram", "@digonto.dev", "https://www.instagram.com/digonto.dev"), ("Instagram", "instagram.com/abc", "https://instagram.com/abc"),
        ("Instagram", "https://www.instagram.com/abc/", "https://www.instagram.com/abc/"), ("Instagram", " @ ", ""), ("TikTok", "@abc", "https://www.tiktok.com/@abc"),
        ("YouTube", "abc", "https://www.youtube.com/@abc"), ("WhatsApp", "+49 151 234-5678", "https://wa.me/491512345678"),
        ("WhatsApp", "0049 151 2345678", "https://wa.me/491512345678"), ("WhatsApp", "abc", ""), ("LinkedIn", "abc", "https://www.linkedin.com/in/abc"),
        ("LinkedIn", "company/digonto", "https://www.linkedin.com/company/digonto"), ("Reddit", "r/linux", "https://www.reddit.com/r/linux"),
        ("Facebook", "my page", "https://www.facebook.com/my%20page"), ("Bluesky", "a.bsky.social", "https://bsky.app/profile/a.bsky.social")):
    got = social.link(net, text)
    ck(f"{net} {text!r}", got == want, got)


def scan(w, px=500):
    img = w.raster(w.svg()[0], px).convertToFormat(QImage.Format_RGB888)
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())[:, :img.width() * 3].reshape(img.height(), img.width(), 3)
    return [r.text for r in zxingcpp.read_barcodes(a.copy())]


w = q.Main()
w.type.setCurrentText("Social")
for net in social.NAMES:
    w.fields["net"].setCurrentText(net)
    w.fields["user"].setText("+49 151 2345678" if net == "WhatsApp" else "digonto")
    ck(f"{net}: logo follows the drop-down", w.logo and w.logo.get("auto") == net)
    ck(f"{net}: scans", w.current_text() in scan(w), scan(w))
w.fields["net"].setCurrentText("Instagram")
for d, b in w.dot_tiles.items():
    for e, b2 in w.eye_tiles.items():
        b.click()
        b2.click()
        ck(f"shape {d} + eyes {e}: picked and scans", b.isChecked() and b2.isChecked() and w.dots.currentData() == d
           and sum(x.isChecked() for x in w.eye_tiles.values()) == 1 and w.current_text() in scan(w), scan(w))
w.fields["net"].setCurrentText("YouTube")
f = os.path.join(tempfile.mkdtemp(), "a.dqr")
w.project_path = f
w.save_project()
w2 = q.Main(f)
ck("project opens again with its logo", w2.kind == "Social" and w2.logo["auto"] == "YouTube" and w2.current_text() == w.current_text())
w2.type.setCurrentText("Link")
ck("the logo goes away with the Social tab", w2.logo is None)
w2._set_logo(w2._social_image("X", 50))               # stands for the user's own picture: no "auto"
own = w2.logo
w2.type.setCurrentText("Social")
w2.fields["net"].setCurrentText("TikTok")
ck("your own logo stays", w2.logo is own)
w2.clear_logo()
w2.fields["net"].setCurrentText("X")
ck("after removing it, the network's logo is back", w2.logo["auto"] == "X")
w3 = q.Main()
w3.type.setCurrentText("Social")
w3._saved = w3._snap()
w3.new()
ck("New starts without a logo", w3.logo is None and w3.kind == "Link")
print("failed:", bad)
os._exit(1 if bad else 0)
