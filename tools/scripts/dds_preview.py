import glob, os, sys
from PIL import Image
src, out = sys.argv[1], sys.argv[2]
for p in sorted(glob.glob(os.path.join(src, "*.dds"))):
    im = Image.open(p).convert("RGBA")
    w, h = im.size
    s = 6 if max(w, h) <= 64 else (3 if max(w, h) <= 256 else 1)
    bg = Image.new("RGBA", im.size, (70, 80, 110, 255))
    bg.alpha_composite(im)
    bg = bg.resize((w * s, h * s), Image.NEAREST).convert("RGB")
    name = os.path.splitext(os.path.basename(p))[0] + ".png"
    bg.save(os.path.join(out, name))
    print(f"{os.path.basename(p)}: {w}x{h} mode {Image.open(p).mode} -> {name} x{s}")
