"""Read-only: list named PlaceObject2 placements (name, char id, x, y) in a GFX file."""
import struct
import sys

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
from gfxscan import header_end, load  # noqa: E402


class Bits:
    def __init__(self, data, pos):
        self.d, self.p, self.b = data, pos, 0

    def u(self, n):
        v = 0
        for _ in range(n):
            byte = self.d[self.p]
            v = (v << 1) | ((byte >> (7 - self.b)) & 1)
            self.b += 1
            if self.b == 8:
                self.b, self.p = 0, self.p + 1
        return v

    def s(self, n):
        v = self.u(n)
        if n and v & (1 << (n - 1)):
            v -= 1 << n
        return v

    def align(self):
        if self.b:
            self.b, self.p = 0, self.p + 1


def matrix(data, pos):
    b = Bits(data, pos)
    sx = sy = 1.0
    if b.u(1):
        n = b.u(5)
        sx, sy = b.s(n) / 65536, b.s(n) / 65536
    if b.u(1):
        n = b.u(5)
        b.s(n), b.s(n)
    n = b.u(5)
    tx, ty = b.s(n), b.s(n)
    b.align()
    return tx / 20, ty / 20, sx, sy, b.p


def walk(body, pos, end, owner, out):
    while pos < end:
        (cl,) = struct.unpack_from("<H", body, pos)
        code, length = cl >> 6, cl & 0x3F
        pos += 2
        if length == 0x3F:
            (length,) = struct.unpack_from("<I", body, pos)
            pos += 4
        if code == 39:  # DefineSprite
            (sid,) = struct.unpack_from("<H", body, pos)
            walk(body, pos + 4, pos + length, sid, out)
        elif code == 26:  # PlaceObject2
            flags = body[pos]
            (depth,) = struct.unpack_from("<H", body, pos + 1)
            p = pos + 3
            cid = None
            if flags & 2:
                (cid,) = struct.unpack_from("<H", body, p)
                p += 2
            x = y = None
            sx = sy = 1.0
            if flags & 4:
                x, y, sx, sy, p = matrix(body, p)
            if flags & 8:  # colour transform, skip by parsing
                b = Bits(body, p)
                has_add, has_mul = b.u(1), b.u(1)
                n = b.u(4)
                for _ in range(4 * (has_add + has_mul)):
                    b.s(n)
                b.align()
                p = b.p
            if flags & 16:
                p += 2
            name = None
            if flags & 32:
                q = body.find(b"\0", p)
                name = body[p:q].decode("utf-8", "replace")
            if name and not (flags & 1 and cid is None and x is None):
                out.append((owner, depth, cid, name, x, y, round(sx, 2), round(sy, 2)))
        elif code == 0 and owner == 0:
            break
        pos += length


if __name__ == "__main__":
    _sig, _ver, _size, body = load(sys.argv[1])
    out = []
    walk(body, header_end(body), len(body), 0, out)
    rect = body[:17]
    nb = rect[0] >> 3
    b = Bits(body, 0)
    b.u(5)
    vals = [b.s(nb) / 20 for _ in range(4)]
    print("stage (xmin,xmax,ymin,ymax):", vals)
    seen = set()
    want = sys.argv[2] if len(sys.argv) > 2 else None
    import re

    for owner, depth, cid, name, x, y, sx, sy in out:
        key = (owner, name)
        if key in seen:
            continue
        seen.add(key)
        if want and not re.search(want, name):
            continue
        print(f"sprite {owner:>4} depth {depth:>3} char {cid} name={name} x={x} y={y} scale=({sx},{sy})")
