"""Fetch photos from Google Drive links (files shared as 'anyone with the link'),
size them for Instagram and save them under images/.

Usage: python fetch_photo.py "ID=name.jpg@center; ID2=name2.jpg@keep; ..."
  center: 0-1 vertical (or horizontal for wide photos) crop center for a 4:5 crop (default 0.5)
  keep:   keep the photo's own shape (only if it is between 4:5 and 1.91:1), resized to 1080 wide
  full:   keep the photo as downloaded (up to 3000 wide), for banners and covers
"""
import io
import sys
import urllib.request

from PIL import Image, ImageOps


def fetch(file_id, size=2400):
    url = f"https://drive.google.com/thumbnail?id={file_id}&sz=w{size}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return ImageOps.exif_transpose(Image.open(io.BytesIO(r.read()))).convert("RGB")


def to_4x5(img, center):
    w, h = img.size
    if w / h > 4 / 5:
        cw = round(h * 4 / 5)
        x0 = min(max(round(center * w - cw / 2), 0), w - cw)
        img = img.crop((x0, 0, x0 + cw, h))
    else:
        ch = round(w * 5 / 4)
        y0 = min(max(round(center * h - ch / 2), 0), h - ch)
        img = img.crop((0, y0, w, y0 + ch))
    return img.resize((1080, 1350), Image.LANCZOS)


specs = " ".join(sys.argv[1:])
if len(sys.argv) == 3 and "=" not in specs:  # old form: ID name [center]
    specs = f"{sys.argv[1]}={sys.argv[2]}"
elif len(sys.argv) == 4 and "=" not in sys.argv[1]:
    specs = f"{sys.argv[1]}={sys.argv[2]}@{sys.argv[3]}"
for spec in [s.strip() for s in specs.split(";") if s.strip()]:
    file_id, rest = spec.split("=", 1)
    name, _, mode = rest.partition("@")
    img = fetch(file_id.strip(), 3000 if mode.strip() == "full" else 2400)
    print(f"{name}: downloaded {img.size[0]}x{img.size[1]}")
    if mode.strip() == "full":
        pass
    elif mode.strip() == "keep":
        w, h = img.size
        img = img.resize((1080, round(1080 * h / w)), Image.LANCZOS)
    else:
        img = to_4x5(img, float(mode) if mode.strip() else 0.5)
    img.save(f"images/{name.strip()}", "JPEG", quality=92)
    print(f"  saved images/{name.strip()} {img.size[0]}x{img.size[1]}")
