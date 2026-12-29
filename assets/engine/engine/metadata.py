"""Write Google Spherical Video V2 and Stereo Video boxes in a conventional tail-moov MP4."""

import os
from struct import pack, unpack_from


def box(tag, payload):
    return pack(">I4s", len(payload) + 8, tag) + payload


def full(tag, payload):
    return box(tag, b"\0" * 4 + payload)


def tags(vr):
    result = full(b"st3d", b"\x02")  # left eye, then right eye
    if vr:
        # 180 x 180 is a 360 x 180 sphere cropped 25% at each horizontal end.
        proj = full(b"prhd", pack(">iii", 0, 0, 0)) + full(
            b"equi", pack(">IIII", 0, 0, 1 << 30, 1 << 30)
        )
        result += box(b"sv3d", full(b"svhd", b"Hemisphere VR180\0") + box(b"proj", proj))
    return result


def children(data, start):
    while start < len(data):
        n, tag = unpack_from(">I4s", data, start)
        if n < 8 or start + n > len(data):
            raise ValueError("Invalid MP4 child box")
        yield tag, data[start + 8 : start + n]
        start += n


def inject(path, vr=True):
    count = 0

    def edit(tag, data):
        nonlocal count
        if tag in (b"avc1", b"hvc1", b"hev1"):
            count += 1
            rest = b"".join(box(k, v) for k, v in children(data, 78) if k not in (b"st3d", b"sv3d"))
            return box(tag, data[:78] + rest + tags(vr))
        if tag not in (b"moov", b"trak", b"mdia", b"minf", b"stbl", b"stsd"):
            return box(tag, data)
        start = 8 if tag == b"stsd" else 0
        return box(tag, data[:start] + b"".join(edit(k, v) for k, v in children(data, start)))

    with open(path, "r+b") as f:
        end = f.seek(0, os.SEEK_END)
        f.seek(0)
        while f.tell() < end:
            pos = f.tell()
            size, key = unpack_from(">I4s", f.read(8))
            if size == 1:
                size = unpack_from(">Q", f.read(8))[0]
            if size < 8 or pos + size > end:
                raise ValueError("Invalid MP4")
            if key == b"moov" and pos + size == end:
                new = edit(key, f.read())
                if count != 1:
                    raise ValueError(f"Expected one video track, found {count}")
                f.seek(pos)
                f.write(new)
                f.truncate()
                return
            f.seek(pos + size)
    raise ValueError("Please use a non-fragmented tail-moov file")
