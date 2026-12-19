"""Fetch a photo from a Google Drive link (file shared as 'anyone with the link'),
crop it to Instagram's 4:5 feed shape at 1080x1350 and save it under images/.

Usage: python fetch_photo.py <drive_file_id> <output_name.jpg> [vertical_center 0-1]
"""
import io
import sys
import urllib.request

from PIL import Image, ImageOps

file_id, out_name = sys.argv[1], sys.argv[2]
center = float(sys.argv[3]) if len(sys.argv) > 3 else 0.5
url = f"https://drive.google.com/thumbnail?id={file_id}&sz=w2400"
req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req, timeout=120) as r:
    data = r.read()
img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
w, h = img.size
print(f"downloaded {w}x{h}")
if w / h > 4 / 5:  # too wide: crop sides
    cw = round(h * 4 / 5)
    x0 = (w - cw) // 2
    img = img.crop((x0, 0, x0 + cw, h))
else:  # too tall: crop top/bottom around the chosen center
    ch = round(w * 5 / 4)
    y0 = min(max(round(center * h - ch / 2), 0), h - ch)
    img = img.crop((0, y0, w, y0 + ch))
img = img.resize((1080, 1350), Image.LANCZOS)
img.save(f"images/{out_name}", "JPEG", quality=92)
print(f"saved images/{out_name}")
