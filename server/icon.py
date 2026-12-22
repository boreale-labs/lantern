"""A server's icon (SPEC.md § 4.2): what a PNG or a JPEG says of itself, read
from its structure without decoding a pixel.

    describe(data) -> ("image/png", 256)

It raises ValueError for what `about` may not carry (L-4.2-13): another
format, an animated PNG, an image that is not square or not of 64 to 512
pixels a side, more than 256 KiB, a file cut short. Standard library only.
"""
import zlib

SIZE_LIMIT = 256 * 1024     # SPEC.md § 13
SIDES = (64, 512)
PNG = b"\x89PNG\r\n\x1a\n"
FRAMES = set(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}    # a JPEG's SOF markers; DHT, JPG and DAC are not frames


def png_size(data):
    """(width, height) of a whole, still PNG (its chunks, their CRC, IEND last)."""
    at, size, pixels = len(PNG), None, False
    while True:
        length = int.from_bytes(data[at:at + 4], "big")
        kind, end = data[at + 4:at + 8], at + 12 + length
        if len(kind) < 4 or end > len(data):
            raise ValueError("a PNG cut short")
        body = data[at + 8:end - 4]
        if zlib.crc32(kind + body) != int.from_bytes(data[end - 4:end], "big"):
            raise ValueError("a PNG chunk whose CRC is wrong")
        if (size is None) != (kind == b"IHDR"):
            raise ValueError("a PNG has one IHDR, its first chunk")
        if kind == b"IHDR":
            if length != 13:
                raise ValueError("an IHDR is 13 bytes")
            size = int.from_bytes(body[:4], "big"), int.from_bytes(body[4:8], "big")
        if kind == b"acTL":
            raise ValueError("an animated PNG")
        pixels = pixels or kind == b"IDAT"
        if kind == b"IEND":
            if not pixels:
                raise ValueError("a PNG without pixels")
            return size
        at = end


def jpeg_size(data):
    """(width, height) of a JPEG, from its frame header; its scan and its end marker must be there."""
    at, size = 2, None
    while True:
        if data[at:at + 1] != b"\xff":
            raise ValueError("a JPEG cut short, or not one")
        while data[at + 1:at + 2] == b"\xff":     # fill bytes
            at += 1
        marker, length = data[at + 1:at + 2], int.from_bytes(data[at + 2:at + 4], "big")
        if not marker or length < 2 or at + 2 + length > len(data):
            raise ValueError("a JPEG cut short")
        if marker[0] in FRAMES:
            if length < 8 or size:
                raise ValueError("a JPEG has one frame header")
            size = int.from_bytes(data[at + 7:at + 9], "big"), int.from_bytes(data[at + 5:at + 7], "big")
        if marker[0] == 0xDA:       # the scan: what follows is pixels, up to the end marker
            if size is None or b"\xff\xd9" not in data[at + 2 + length:]:
                raise ValueError("a JPEG cut short")
            return size
        at += 2 + length


def picture(data):
    """(type, (width, height)) of a whole, still PNG or JPEG, or ValueError."""
    if data.startswith(PNG):
        return "image/png", png_size(data)
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", jpeg_size(data)
    raise ValueError("neither a PNG nor a JPEG")


def describe(data):
    """(type, side in pixels) of an icon `about` may carry, or ValueError."""
    if len(data) > SIZE_LIMIT:
        raise ValueError(f"{len(data)} bytes, over {SIZE_LIMIT}")
    kind, (width, height) = picture(data)
    if width != height or not SIDES[0] <= width <= SIDES[1]:
        raise ValueError(f"{width}x{height}: an icon is square, of {SIDES[0]} to {SIDES[1]} pixels a side")
    return kind, width
