"""Pdf IPC command handlers."""

import structlog

from pytauri import AppHandle, Manager
from sushi.models import OpenPdfRequest, RenderPdfPageRequest, SavePdfAnnotationRequest, LoadPdfAnnotationRequest, ClosePdfRequest, GetPageSizesRequest, ok, err, LOAD_FAILED, PDF_NOT_FOUND, PDF_RENDER_FAILED, PDF_ANNOTATION_SAVE_FAILED
from sushi.pdf_service import PDFService
from sushi.ipc.registry import commands

log = structlog.get_logger(__name__)


@commands.command()
async def open_pdf_cmd(
    body: OpenPdfRequest, app_handle: AppHandle
) -> dict:
    """Open a PDF file for annotation and return metadata."""
    try:
        pdf_service: PDFService = Manager.state(app_handle, PDFService)
        result = pdf_service.open_pdf(body.path)
        return ok(result)
    except FileNotFoundError as e:
        log.error("open_pdf_file_not_found", error=str(e), path=body.path)
        return err(PDF_NOT_FOUND, str(e))
    except Exception as e:
        log.error("open_pdf_failed", error=str(e), path=body.path)
        return err(LOAD_FAILED, str(e))

@commands.command()
async def render_pdf_page_cmd(
    body: RenderPdfPageRequest, app_handle: AppHandle
) -> dict:
    """Render a specific page of an open PDF."""
    try:
        pdf_service: PDFService = Manager.state(app_handle, PDFService)
        result = pdf_service.render_page(body.pdf_id, body.page_num)
        return ok(result)
    except KeyError as e:
        log.error("render_pdf_not_open", error=str(e), pdf_id=body.pdf_id)
        return err(PDF_NOT_FOUND, str(e))
    except IndexError as e:
        log.error("render_pdf_page_out_of_range", error=str(e), pdf_id=body.pdf_id, page_num=body.page_num)
        return err(PDF_RENDER_FAILED, str(e))
    except Exception as e:
        log.error("render_pdf_page_failed", error=str(e), pdf_id=body.pdf_id)
        return err(PDF_RENDER_FAILED, str(e))

@commands.command()
async def save_pdf_annotation_cmd(
    body: SavePdfAnnotationRequest, app_handle: AppHandle
) -> dict:
    """Save annotation data for a specific PDF page."""
    log.info("save_annotation_called", pdf_id=body.pdf_id, page_num=body.page_num)
    try:
        pdf_service: PDFService = Manager.state(app_handle, PDFService)
        pdf_service.save_annotation(body.pdf_id, body.page_num, body.annotation_data)
        return ok({})
    except KeyError as e:
        log.error("save_annotation_pdf_not_open", error=str(e), pdf_id=body.pdf_id)
        return err(PDF_NOT_FOUND, str(e))
    except Exception as e:
        log.error("save_annotation_failed", error=str(e), pdf_id=body.pdf_id)
        return err(PDF_ANNOTATION_SAVE_FAILED, str(e))

@commands.command()
async def load_pdf_annotation_cmd(
    body: LoadPdfAnnotationRequest, app_handle: AppHandle
) -> dict:
    """Load annotation data for a specific PDF page."""
    try:
        pdf_service: PDFService = Manager.state(app_handle, PDFService)
        data = pdf_service.load_annotation(body.pdf_id, body.page_num)
        return ok({"annotation_data": data})
    except Exception as e:
        log.error("load_annotation_failed", error=str(e), pdf_id=body.pdf_id)
        return err(LOAD_FAILED, str(e))

@commands.command()
async def close_pdf_cmd(
    body: ClosePdfRequest, app_handle: AppHandle
) -> dict:
    """Close an open PDF and free resources."""
    try:
        pdf_service: PDFService = Manager.state(app_handle, PDFService)
        pdf_service.close_pdf(body.pdf_id)
        return ok({})
    except Exception as e:
        log.error("close_pdf_failed", error=str(e), pdf_id=body.pdf_id)
        return err(LOAD_FAILED, str(e))

@commands.command()
async def get_pdf_page_sizes_cmd(
    body: GetPageSizesRequest, app_handle: AppHandle
) -> dict:
    """Return all page dimensions in PDF points without rendering."""
    try:
        pdf_service: PDFService = Manager.state(app_handle, PDFService)
        sizes = pdf_service.get_page_sizes(body.pdf_id)
        return ok({"sizes": sizes})
    except KeyError as e:
        log.error("get_page_sizes_not_open", error=str(e), pdf_id=body.pdf_id)
        return err(PDF_NOT_FOUND, str(e))
    except Exception as e:
        log.error("get_page_sizes_failed", error=str(e), pdf_id=body.pdf_id)
        return err(PDF_NOT_FOUND, str(e))
