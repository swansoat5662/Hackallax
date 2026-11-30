"""Tile rendered frames into one picture for a quick look: python video/contact_sheet.py <folder> <out.png> [columns] [width]"""
import glob
import os
import sys

from PIL import Image, ImageDraw

folder, out = sys.argv[1], sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 4
width = int(sys.argv[4]) if len(sys.argv) > 4 else 480
files = sorted(f for f in glob.glob(os.path.join(folder, "frame_*.png")) if "_s" not in os.path.basename(f) or os.path.basename(f).endswith("_s0.png"))
tiles = []
for f in files:
    im = Image.open(f).convert("RGB")
    im = im.resize((width, round(width * im.height / im.width)), Image.LANCZOS)
    ImageDraw.Draw(im).text((8, 6), os.path.basename(f)[6:11], fill=(255, 255, 255))
    tiles.append(im)
rows = (len(tiles) + cols - 1) // cols
sheet = Image.new("RGB", (cols * width, rows * tiles[0].height), (20, 20, 20))
for i, im in enumerate(tiles):
    sheet.paste(im, ((i % cols) * width, (i // cols) * im.height))
sheet.save(out)
print(out, len(tiles), "frames")
