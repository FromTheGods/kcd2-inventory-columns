"""Convert an uncompressed 32-bit DDS (as the game's UI icons are) to PNG, for looking at it.

Run: python -I dds2png.py <in.dds> <out.png> [scale]
"""
import struct
import sys
import zlib


def read_dds(path):
    d = open(path, "rb").read()
    assert d[:4] == b"DDS ", "not a DDS file"
    height, width = struct.unpack_from("<II", d, 12)
    pf_flags, fourcc, bits, rm, gm, bm, am = struct.unpack_from("<I4sIIIII", d, 80)
    off = 128
    if fourcc == b"DX10":
        (dxgi,) = struct.unpack_from("<I", d, 128)
        off = 148
        order = "bgra" if dxgi in (87, 88, 91) else "rgba"
        assert dxgi in (28, 29, 87, 88, 91), f"unsupported DXGI format {dxgi}"
    else:
        assert fourcc == b"\0\0\0\0" and bits == 32, f"unsupported DDS (fourcc {fourcc}, {bits} bits)"
        order = "bgra" if rm == 0x00FF0000 else "rgba"
    px = d[off:off + width * height * 4]
    assert len(px) == width * height * 4, "file shorter than width x height x 4"
    return width, height, order, px


def write_png(path, width, height, order, px, scale=1):
    rows = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            a, b, c, al = px[(y * width + x) * 4:(y * width + x) * 4 + 4]
            r, g, bl = (c, b, a) if order == "bgra" else (a, b, c)
            # show on a mid-grey background so both light and dark icons are visible
            bg = 96
            r, g, bl = [(v * al + bg * (255 - al)) // 255 for v in (r, g, bl)]
            row += bytes((r, g, bl)) * scale
        rows += [b"\0" + bytes(row)] * scale

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width * scale, height * scale, 8, 2, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(b"".join(rows))))
        f.write(chunk(b"IEND", b""))


if __name__ == "__main__":
    w, h, order, px = read_dds(sys.argv[1])
    s = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    write_png(sys.argv[2], w, h, order, px, s)
    print(f"{sys.argv[1]}: {w}x{h} {order} -> {sys.argv[2]} (x{s})")
