"""Read-only: list ExportAssets names, character types, and text-field details in a GFX file."""
import struct
import sys

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
from gfxscan import header_end, load, tags  # noqa: E402

NAMES = {2: "shape", 22: "shape2", 32: "shape3", 83: "shape4", 37: "edittext", 39: "sprite",
         11: "text", 33: "text2", 48: "font2", 75: "font3", 1009: "gfx-image", 6: "bits", 21: "jpeg2",
         35: "jpeg3", 36: "lossless2", 20: "lossless"}

if __name__ == "__main__":
    _sig, _ver, _size, body = load(sys.argv[1])
    chars = {}
    exports = []
    for code, pos, length in tags(body):
        if code == 56:
            (count,) = struct.unpack_from("<H", body, pos)
            p = pos + 2
            for _ in range(count):
                (cid,) = struct.unpack_from("<H", body, p)
                q = body.find(b"\0", p + 2)
                exports.append((cid, body[p + 2:q].decode("utf-8", "replace")))
                p = q + 1
        elif code in NAMES:
            (cid,) = struct.unpack_from("<H", body, pos)
            chars[cid] = NAMES[code]
            if code == 37:
                # variable name is the second-to-last string; just pull printable strings from the tail
                tail = body[pos:pos + length]
                strs = [s.decode("utf-8", "replace") for s in tail.split(b"\0") if 2 < len(s) < 60 and s.isascii()]
                chars[cid] = "edittext " + " / ".join(strs[-3:])
    print("exports:")
    for cid, name in exports:
        print(f"  {cid:>4} {name}  [{chars.get(cid, '?')}]")
    want = [int(x) for x in sys.argv[2:]]
    for cid in want:
        print(f"char {cid}: {chars.get(cid, 'unknown (not a define tag I track)')}")
