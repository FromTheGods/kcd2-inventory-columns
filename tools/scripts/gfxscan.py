"""Read-only scan of a Scaleform GFX/SWF file: tags, constant pools, strings."""
import struct
import sys
import zlib


def load(path):
    raw = open(path, "rb").read()
    sig = raw[:3]
    if sig in (b"CFX", b"CWS"):
        body = zlib.decompress(raw[8:])
    else:
        body = raw[8:]
    return sig, raw[3], struct.unpack("<I", raw[4:8])[0], body


def header_end(body):
    nbits = body[0] >> 3
    rect_bytes = (5 + 4 * nbits + 7) // 8
    return rect_bytes + 4  # frame rate + frame count


def tags(body):
    pos = header_end(body)
    while pos < len(body):
        (code_len,) = struct.unpack_from("<H", body, pos)
        code, length = code_len >> 6, code_len & 0x3F
        pos += 2
        if length == 0x3F:
            (length,) = struct.unpack_from("<I", body, pos)
            pos += 4
        yield code, pos, length
        pos += length


def pools(body):
    out = []
    i = 0
    n = len(body)
    while i < n - 5:
        if body[i] != 0x88:
            i += 1
            continue
        length, count = struct.unpack_from("<HH", body, i + 1)
        end = i + 3 + length
        if length < 4 or count < 1 or count > 4000 or end > n:
            i += 1
            continue
        p = i + 5
        strs = []
        ok = True
        for _ in range(count):
            q = body.find(b"\0", p, end)
            if q < 0:
                ok = False
                break
            strs.append(body[p:q].decode("utf-8", "replace"))
            p = q + 1
        if ok and p == end:
            out.append((i, strs))
            i = end
        else:
            i += 1
    return out


if __name__ == "__main__":
    path = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else "summary"
    sig, ver, size, body = load(path)
    if mode == "summary":
        print(f"sig={sig.decode()} version={ver} declared={size} body={len(body)}")
        counts = {}
        for code, _pos, _len in tags(body):
            counts[code] = counts.get(code, 0) + 1
        print("tags:", dict(sorted(counts.items())))
        ps = pools(body)
        print("pools:", len(ps))
        for off, strs in ps:
            print(f"  @{off} n={len(strs)} first={strs[:6]}")
    elif mode == "grep":
        import re

        rx = re.compile(sys.argv[3])
        for off, strs in pools(body):
            hits = [s for s in strs if rx.search(s)]
            if hits:
                print(f"@{off} ({strs[1] if len(strs) > 1 else ''}): {hits}")
    elif mode == "pool":
        want = int(sys.argv[3])
        for off, strs in pools(body):
            if off == want:
                print(" | ".join(strs))
