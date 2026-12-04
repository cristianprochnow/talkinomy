"""PNG sólido, PDF mínimo e MP3 de silêncio para o modo stub e para faltas de ferramenta."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path


def solid_png(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        checksum = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", checksum)

    row = b"\x00" + bytes(rgb) * width
    raw = row * height
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def write_solid_png(path: Path, rgb: tuple[int, int, int] = (232, 236, 241)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(solid_png(960, 540, rgb))


def minimal_pdf(text: str = "Talkinomy") -> bytes:
    safe = "".join(char if 32 <= ord(char) < 127 and char not in "()\\" else " " for char in text)
    stream = f"BT /F1 18 Tf 48 700 Td ({safe[:80]}) Tj ET".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>"
        ),
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode("ascii"))
        output.extend(body)
        output.extend(b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        (
            f"trailer<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(output)


def write_minimal_pdf(path: Path, text: str = "Talkinomy") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(minimal_pdf(text))


# Um frame MPEG-1 Layer III, 128 kbps, 44,1 kHz, estéreo, sem padding (417 bytes).
_MP3_FRAME = bytes.fromhex("fffb9000") + b"\x00" * 413


def write_tiny_mp3(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_MP3_FRAME * 8)
