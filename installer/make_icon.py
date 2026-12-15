# Draws the LinForm icon (a form card with a check badge on a blue tile) -> assets/*.png, assets/linform.ico, extension/icons/*.png
import sys, os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QImage, QPainter, QColor, QLinearGradient, QBrush, QPen, QPainterPath
from PySide6.QtCore import Qt, QRectF, QPointF
from PIL import Image

S = 512
img = QImage(S, S, QImage.Format.Format_ARGB32); img.fill(Qt.GlobalColor.transparent)
p = QPainter(img); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
g = QLinearGradient(0, 0, 0, S); g.setColorAt(0, QColor("#3b82f6")); g.setColorAt(1, QColor("#1e40af"))
p.setPen(Qt.PenStyle.NoPen); p.setBrush(QBrush(g)); p.drawRoundedRect(QRectF(16, 16, S - 32, S - 32), 112, 112)          # tile
p.setBrush(QColor(0, 0, 0, 40)); p.drawRoundedRect(QRectF(118, 112, 276, 322), 34, 34)                                      # card shadow
p.setBrush(QColor("#ffffff")); p.drawRoundedRect(QRectF(110, 96, 276, 322), 34, 34)                                         # form card
p.setBrush(QColor("#1d4ed8")); p.drawRoundedRect(QRectF(146, 138, 120, 30), 15, 15)                                         # title bar
for i, w in enumerate((204, 204, 150)):                                                                                       # fields
    y = 196 + i * 62
    p.setBrush(QColor("#dbeafe")); p.drawRoundedRect(QRectF(146, y, w, 40), 14, 14)
    p.setBrush(QColor("#60a5fa")); p.drawRoundedRect(QRectF(160, y + 14, 70 + 22 * i, 12), 6, 6)
p.setBrush(QColor(0, 0, 0, 45)); p.drawEllipse(QPointF(388, 396), 84, 84)                                                   # badge shadow
p.setBrush(QColor("#16a34a")); p.setPen(QPen(QColor("#ffffff"), 14)); p.drawEllipse(QPointF(384, 386), 80, 80)            # badge
chk = QPainterPath(); chk.moveTo(346, 388); chk.lineTo(374, 418); chk.lineTo(424, 356)
pen = QPen(QColor("#ffffff"), 24, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
p.setPen(pen); p.setBrush(Qt.BrushStyle.NoBrush); p.drawPath(chk); p.end()

os.makedirs("assets", exist_ok=True); os.makedirs("extension/icons", exist_ok=True)
for n in (16, 32, 48, 64, 128, 256, 512):
    img.scaled(n, n, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).save(f"assets/linform-{n}.png")
for n in (16, 32, 48, 128):
    img.scaled(n, n, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).save(f"extension/icons/icon{n}.png")
img.scaled(256, 256, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).save("assets/linform.png")
Image.open("assets/linform-512.png").save("assets/linform.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icons written")

