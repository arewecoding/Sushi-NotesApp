"""
Sushi PDF Service
==================
Domain service for PDF rendering and annotation management.
Uses PyMuPDF (pymupdf) for SVG export and text extraction.

PDF bytes are read directly from disk by Python — never passed over IPC.
SVG is the primary render format (resolution-independent, CSS-scalable).
Image-heavy pages fall back to high-res PNG bitmap.
"""

import io
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import pymupdf
import structlog

from sushi.filesys import atomic_write
from sushi.domains.pdf.registry import get_or_assign_uuid
from sushi.resource_manager import ResourceManager

log = structlog.get_logger(__name__)

# ── Constants ────────────────────────────────────────────────────────
SVG_SIZE_THRESHOLD_BYTES = 2 * 1024 * 1024  # 2MB — fall back to bitmap above this
BITMAP_FALLBACK_DPI = 216                    # 3× base DPI (72 * 3) for HiDPI


class PDFService:
    """Owns the PDF rendering and annotation domain.

    Responsibilities:
    - Open/close PDF documents (tracked by UUID)
    - Render pages to SVG (or fallback PNG for image-heavy pages)
    - Extract per-character bounding boxes for text selection
    - Save/load annotation sidecars via ResourceManager

    Public method signatures:
        open_pdf(path: str) -> dict
        render_page(pdf_id: str, page_num: int) -> dict
        close_pdf(pdf_id: str) -> None
        save_annotation(pdf_id: str, page_num: int, annotation_data: str) -> None
        load_annotation(pdf_id: str, page_num: int) -> str | None
    """

    def __init__(self, vault_path: Path, resource_manager: ResourceManager):
        self._vault_path = vault_path
        self._resource_manager = resource_manager
        # pdf_uuid -> {doc: pymupdf.Document, path: str, page_count: int}
        self._open_documents: Dict[str, Dict[str, Any]] = {}

    # ══════════════════════════════════════════════════════════════════════════
    # OPEN / CLOSE
    # ══════════════════════════════════════════════════════════════════════════

    def open_pdf(self, path: str) -> dict:
        """Open a PDF file and return metadata.

        Assigns a UUID on first import via pdf_registry.
        Keeps the document handle in memory for on-demand page rendering.

        Args:
            path: Absolute path to the PDF file.

        Returns:
            {pdf_id: str, page_count: int, title: str}
        """
        pdf_path = Path(path).resolve()
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        pdf_id = get_or_assign_uuid(str(pdf_path), self._vault_path)

        # If already open, return cached metadata
        if pdf_id in self._open_documents:
            cached = self._open_documents[pdf_id]
            log.debug("pdf_already_open", pdf_id=pdf_id)
            return {
                "pdf_id": pdf_id,
                "page_count": cached["page_count"],
                "title": cached["title"],
            }

        doc = pymupdf.open(str(pdf_path))
        page_count = len(doc)
        title = pdf_path.stem  # Use filename stem as title

        self._open_documents[pdf_id] = {
            "doc": doc,
            "path": str(pdf_path),
            "page_count": page_count,
            "title": title,
        }

        log.info("pdf_opened", pdf_id=pdf_id, page_count=page_count, path=str(pdf_path))
        return {
            "pdf_id": pdf_id,
            "page_count": page_count,
            "title": title,
        }

    def close_pdf(self, pdf_id: str) -> None:
        """Close an open PDF and free resources.

        Args:
            pdf_id: UUID of the PDF document.
        """
        entry = self._open_documents.pop(pdf_id, None)
        if entry:
            try:
                entry["doc"].close()
            except Exception:
                pass
            log.info("pdf_closed", pdf_id=pdf_id)

    def get_page_sizes(self, pdf_id: str) -> List[Dict[str, Any]]:
        """Return all page dimensions in PDF points without rendering.

        Fast — iterates page rects only, no content extraction.

        Args:
            pdf_id: UUID of the open PDF document.

        Returns:
            List of {page_num: int, width_pts: float, height_pts: float}
        """
        entry = self._open_documents.get(pdf_id)
        if not entry:
            raise KeyError(f"PDF not open: {pdf_id}")

        doc = entry["doc"]
        return [
            {
                "page_num": i,
                "width_pts": doc[i].rect.width,
                "height_pts": doc[i].rect.height,
            }
            for i in range(entry["page_count"])
        ]

    # ══════════════════════════════════════════════════════════════════════════
    # RENDER
    # ══════════════════════════════════════════════════════════════════════════

    def render_page(self, pdf_id: str, page_num: int) -> dict:
        """Render a PDF page to SVG (or fallback PNG) and extract char bboxes.

        SVG is the primary format for resolution-independent rendering.
        Pages where the SVG exceeds 2MB (image-heavy) fall back to a
        high-res PNG bitmap at 216 DPI (3× base).

        Args:
            pdf_id: UUID of the open PDF document.
            page_num: Zero-based page index.

        Returns:
            {
                render_type: "svg" | "bitmap",
                svg_content?: str,           # Present when render_type == "svg"
                image_data?: list[int],      # Present when render_type == "bitmap"
                page_width_pts: float,
                page_height_pts: float,
                chars: [{char, x, y, w, h}],
            }
        """
        entry = self._open_documents.get(pdf_id)
        if not entry:
            raise KeyError(f"PDF not open: {pdf_id}")

        doc = entry["doc"]
        if page_num < 0 or page_num >= entry["page_count"]:
            raise IndexError(f"Page {page_num} out of range (0-{entry['page_count'] - 1})")

        page = doc[page_num]
        page_width_pts = page.rect.width
        page_height_pts = page.rect.height

        # Extract per-character bounding boxes
        chars = self._extract_char_bboxes(page)

        # Try SVG first
        svg_content = page.get_svg_image()
        svg_bytes = len(svg_content.encode("utf-8"))

        if svg_bytes > SVG_SIZE_THRESHOLD_BYTES:
            # Fallback: high-res bitmap for image-heavy pages
            pixmap = page.get_pixmap(dpi=BITMAP_FALLBACK_DPI)
            png_bytes = pixmap.tobytes("png")

            log.debug(
                "pdf_page_rendered_bitmap",
                pdf_id=pdf_id, page_num=page_num,
                svg_bytes=svg_bytes, png_size=len(png_bytes),
                char_count=len(chars),
            )

            return {
                "render_type": "bitmap",
                "image_data": list(png_bytes),
                "page_width_pts": page_width_pts,
                "page_height_pts": page_height_pts,
                "chars": chars,
            }

        log.debug(
            "pdf_page_rendered_svg",
            pdf_id=pdf_id, page_num=page_num,
            svg_bytes=svg_bytes, char_count=len(chars),
        )

        return {
            "render_type": "svg",
            "svg_content": svg_content,
            "page_width_pts": page_width_pts,
            "page_height_pts": page_height_pts,
            "chars": chars,
        }

    def _extract_char_bboxes(self, page: Any) -> List[Dict[str, Any]]:
        """Extract per-character bounding boxes from a PDF page.

        Uses PyMuPDF's rawdict text extraction which provides character-level
        bounding boxes. PyMuPDF coordinates are already top-left origin.

        Args:
            page: pymupdf Page object.

        Returns:
            List of {char: str, x: float, y: float, w: float, h: float}
            in top-left-origin coordinates (PDF user-space units).
        """
        chars: List[Dict[str, Any]] = []

        try:
            text_dict = page.get_text("rawdict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)
        except Exception:
            return chars

        for block in text_dict.get("blocks", []):
            if block.get("type") != 0:  # 0 = text block
                continue
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    for char_info in span.get("chars", []):
                        c = char_info.get("c", "")
                        if not c or c in ("\n", "\r", "\t"):
                            continue
                        bbox = char_info.get("bbox", (0, 0, 0, 0))
                        x = bbox[0]
                        y = bbox[1]
                        w = bbox[2] - bbox[0]
                        h = bbox[3] - bbox[1]
                        if w > 0 and h > 0:
                            chars.append({
                                "char": c,
                                "x": round(x, 2),
                                "y": round(y, 2),
                                "w": round(w, 2),
                                "h": round(h, 2),
                                "index": len(chars),
                            })

        return chars

    # ══════════════════════════════════════════════════════════════════════════
    # ANNOTATIONS
    # ══════════════════════════════════════════════════════════════════════════

    def save_annotation(self, pdf_id: str, page_num: int, annotation_data: str) -> None:
        """Save annotation data for a specific PDF page.

        Writes directly to the annotation sidecar file on disk using atomic_write
        so that load_annotation reads from the exact same path.

        Args:
            pdf_id: UUID of the PDF document.
            page_num: Zero-based page index.
            annotation_data: Serialized canvas JSON string from engine.serialize().
        """
        entry = self._open_documents.get(pdf_id)
        if not entry:
            raise KeyError(f"PDF not open: {pdf_id}")

        annot_dir = (
            self._vault_path / ".sushi-resources" / "pdf-annotations" / pdf_id
        )
        annot_dir.mkdir(parents=True, exist_ok=True)

        annot_path = annot_dir / f"page-{page_num}.jcanvas"
        atomic_write(annot_path, annotation_data)

        log.info(
            "pdf_annotation_saved",
            pdf_id=pdf_id,
            page_num=page_num,
            path=str(annot_path),
        )

    def load_annotation(self, pdf_id: str, page_num: int) -> Optional[str]:
        """Load annotation data for a specific PDF page.

        Args:
            pdf_id: UUID of the PDF document.
            page_num: Zero-based page index.

        Returns:
            Serialized canvas JSON string, or None if no annotation exists for this page.
        """
        # Check if annotation file exists on disk
        annot_path = (
            self._vault_path / ".sushi-resources" / "pdf-annotations"
            / pdf_id / f"page-{page_num}.jcanvas"
        )

        if not annot_path.exists():
            return None

        try:
            return annot_path.read_text(encoding="utf-8")
        except Exception as e:
            log.error("pdf_annotation_load_failed", pdf_id=pdf_id,
                      page_num=page_num, error=str(e))
            return None
