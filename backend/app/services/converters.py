"""
Document conversion helpers.

`convert_docx_to_pdf` turns a .docx into a PDF, trying the best available engine:
  1. LibreOffice (`soffice --headless`) — highest fidelity (recommended on servers)
  2. `docx2pdf` (MS Word, if present)
  3. a pure-Python text fallback via PyMuPDF — always available, text-only

The fallback guarantees an upload never fails just because office tooling isn't
installed; on a server with LibreOffice you get a faithful PDF.
"""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import tempfile

import structlog

log = structlog.get_logger(__name__)


def _windows_soffice() -> str | None:
    for p in (
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ):
        if os.path.exists(p):
            return p
    return None


def _via_libreoffice(docx_bytes: bytes) -> bytes | None:
    soffice = shutil.which("soffice") or shutil.which("libreoffice") or _windows_soffice()
    if not soffice:
        return None
    tmp = tempfile.mkdtemp(prefix="ckc_docx_")
    try:
        src = os.path.join(tmp, "in.docx")
        with open(src, "wb") as f:
            f.write(docx_bytes)
        subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf", "--outdir", tmp, src],
            timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        out = os.path.join(tmp, "in.pdf")
        if os.path.exists(out):
            with open(out, "rb") as f:
                return f.read()
    except Exception as exc:  # noqa: BLE001
        log.info("libreoffice_convert_failed", error=str(exc))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return None


def _via_docx2pdf(docx_bytes: bytes) -> bytes | None:
    tmp = tempfile.mkdtemp(prefix="ckc_docx_")
    try:
        src = os.path.join(tmp, "in.docx")
        out = os.path.join(tmp, "in.pdf")
        with open(src, "wb") as f:
            f.write(docx_bytes)
        from docx2pdf import convert  # noqa: PLC0415
        convert(src, out)
        if os.path.exists(out):
            with open(out, "rb") as f:
                return f.read()
    except Exception as exc:  # noqa: BLE001
        log.info("docx2pdf_convert_failed", error=str(exc))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return None


def _wrap(text: str, width: int = 95):
    words = text.split(" ")
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return lines or [""]


def _via_fitz_text(docx_bytes: bytes) -> bytes | None:
    """Pure-python fallback: extract paragraph text and lay it out as a PDF."""
    try:
        import docx  # noqa: PLC0415
        import fitz  # noqa: PLC0415

        d = docx.Document(io.BytesIO(docx_bytes))
        doc = fitz.open()
        page = doc.new_page()
        height = page.rect.height
        y = 60.0
        for para in d.paragraphs:
            for line in _wrap(para.text, 95):
                if y > height - 60:
                    page = doc.new_page()
                    y = 60.0
                page.insert_text((50, y), line, fontsize=11, fontname="helv")
                y += 16.0
            y += 4.0  # paragraph spacing
        return doc.tobytes()
    except Exception as exc:  # noqa: BLE001
        log.warning("fitz_text_convert_failed", error=str(exc))
        return None


def convert_docx_to_pdf(docx_bytes: bytes) -> bytes | None:
    return _via_libreoffice(docx_bytes) or _via_docx2pdf(docx_bytes) or _via_fitz_text(docx_bytes)
