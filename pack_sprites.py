# Packs rendered animation frames into WebP sprite sheets + JSON placement data for the game.
import json, os, glob, re
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); FR = os.path.join(HERE, "anim_frames"); OUT = os.path.join(HERE, "assets", "anim")
os.makedirs(OUT, exist_ok=True)
seqs = {}
for f in glob.glob(os.path.join(FR, "*.png")):
    m = re.match(r"(.+)_(\d+)\.png$", os.path.basename(f))
    if m: seqs.setdefault(m.group(1), {})[int(m.group(2))] = f
data = {}
for name, frames in sorted(seqs.items()):
    keys = sorted(frames)
    ims = []
    for k in keys:
        im = Image.open(frames[k]).convert("RGBA")
        a = im.getchannel("A").point(lambda v: 0 if v < 10 else v)   # drop faint shadow-catcher haze
        im.putalpha(a); ims.append(im)
    W, H = ims[0].size
    box = None
    for im in ims:
        b = im.getbbox()
        if b: box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    box = (max(0, box[0] - 2), max(0, box[1] - 2), min(W, box[2] + 2), min(H, box[3] + 2))
    cw, ch = box[2] - box[0], box[3] - box[1]
    cols = min(len(ims), max(1, 12000 // cw)); rows = -(-len(ims) // cols)
    sheet = Image.new("RGBA", (cw * cols, ch * rows), (0, 0, 0, 0))
    for i, im in enumerate(ims): sheet.paste(im.crop(box), ((i % cols) * cw, (i // cols) * ch))
    sheet.save(os.path.join(OUT, name + ".webp"), "WEBP", quality=82, method=5)
    data[name] = {"x": box[0] / W, "y": box[1] / H, "w": cw / W, "h": ch / H, "cols": cols, "rows": rows, "first": keys[0], "n": len(ims)}
    print(name, len(ims), box, os.path.getsize(os.path.join(OUT, name + ".webp")) // 1024, "KB")
json.dump(data, open(os.path.join(OUT, "sprites.json"), "w"), indent=0)
with open(os.path.join(OUT, "sprites.js"), "w") as f: f.write("window.SPRITES = " + json.dumps(data) + ";")
