"""Two small, visually distinct synthetic exports for the library checks."""
import struct
import zlib


def figure(version):
    def chunk(tag, raw):
        return struct.pack('>I', len(raw)) + tag + raw + struct.pack('>I', zlib.crc32(tag + raw))

    def pixel(x, y):
        if (x - 258)**2 + (y - 49)**2 < 28**2:
            return b'\xff\xb8\x44'
        if y > 140 - (x + version * 55) % 140 * .45:
            return b'\x12\x37\x50'
        if y > 95 + 19 * ((x - version * 60) % 120 / 60 - 1)**2:
            return b'\x13\x88\x89' if version == 1 else b'\xc8\x54\x39'
        return b'\xe2\xf6\xf7' if version == 1 else b'\xff\xea\xdb'

    rows = b''.join(b'\0' + b''.join(pixel(x, y) for x in range(320)) for y in range(180))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 320, 180, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))
