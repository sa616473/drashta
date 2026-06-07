"""Minimal PDF generator (stdlib only) for receipt export."""

from __future__ import annotations

from typing import Iterable, List


def render_receipt_pdf(
    *,
    title: str,
    sections: Iterable[tuple[str, List[str]]],
) -> bytes:
    """
    Build a simple single-page PDF from titled sections of text lines.

    Uses PDF 1.4 text operators — no third-party dependencies.
    """
    lines: List[str] = [title, ""]
    for heading, body in sections:
        lines.append(heading)
        lines.extend(body)
        lines.append("")

    content = _pdf_content_stream(lines)
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R "
            b"/MediaBox [0 0 612 792] /Contents 4 0 R "
            b"/Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        f"4 0 obj << /Length {len(content)} >> stream\n".encode() + content + b"endstream\nendobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_start = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode())
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_start}\n%%EOF\n".encode()
    )
    return bytes(pdf)


def _pdf_content_stream(lines: List[str]) -> bytes:
    y = 750
    parts = ["BT", "/F1 11 Tf", "50 750 Td"]
    for line in lines:
        safe = _escape_pdf_text(line)
        if parts[-1] != "50 750 Td" and y != 750:
            parts.append(f"0 -14 Td")
        else:
            y = 750
        parts.append(f"({safe}) Tj")
        y -= 14
    parts.append("ET")
    return "\n".join(parts).encode("latin-1", errors="replace") + b"\n"


def _escape_pdf_text(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
        .replace("**", "")
    )
