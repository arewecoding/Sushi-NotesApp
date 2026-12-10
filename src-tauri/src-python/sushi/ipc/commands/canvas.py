"""Canvas IPC command handlers."""

import structlog

from pytauri import AppHandle, Manager
from sushi.vault_service import VaultService
from sushi.models import ok, err, SAVE_FAILED, CANVAS_NOT_FOUND, LOAD_FAILED, NOTE_NOT_FOUND, CreateCanvasFileRequest, OpenCanvasFileRequest, SaveCanvasFileRequest, DeleteCanvasFileRequest, RenameCanvasFileRequest, GetResourcePathRequest, SaveCanvasBlockRequest, LoadCanvasBlockRequest
from sushi.ipc.registry import commands

log = structlog.get_logger(__name__)


@commands.command()
async def create_canvas_file_cmd(
    body: CreateCanvasFileRequest, app_handle: AppHandle
) -> dict:
    """Create a new canvas file."""
    try:
        vault_service: VaultService = Manager.state(app_handle, VaultService)
        res = vault_service.create_canvas_file(body.title, body.directory)
        return ok(res)
    except Exception as e:
        log.error("create_canvas_failed", error=str(e), title=body.title)
        return err(SAVE_FAILED, str(e))

@commands.command()
async def open_canvas_file_cmd(
    body: OpenCanvasFileRequest, app_handle: AppHandle
) -> dict:
    """Open and load a canvas file, applying migrations."""
    try:
        vault_service: VaultService = Manager.state(app_handle, VaultService)
        data = vault_service.open_canvas_file(body.path)
        return ok({"data": data})
    except FileNotFoundError as e:
        log.error("canvas_not_found", error=str(e), path=body.path)
        return err(CANVAS_NOT_FOUND, str(e))
    except Exception as e:
        log.error("open_canvas_failed", error=str(e), path=body.path)
        return err(LOAD_FAILED, str(e))

@commands.command()
async def save_canvas_file_cmd(
    body: SaveCanvasFileRequest, app_handle: AppHandle
) -> dict:
    """Save an infinite canvas file state."""
    try:
        vault_service: VaultService = Manager.state(app_handle, VaultService)
        vault_service.save_canvas_file(body.file_id, body.path, body.canvas_data)
        return ok({})
    except Exception as e:
        log.error("save_canvas_failed", error=str(e), file_id=body.file_id)
        return err(SAVE_FAILED, str(e))

@commands.command()
async def delete_canvas_file_cmd(
    body: DeleteCanvasFileRequest, app_handle: AppHandle
) -> dict:
    """Delete a canvas file."""
    try:
        vault_service: VaultService = Manager.state(app_handle, VaultService)
        vault_service.delete_canvas_file(body.file_id, body.path)
        return ok({})
    except Exception as e:
        log.error("delete_canvas_failed", error=str(e), file_id=body.file_id)
        return err(SAVE_FAILED, str(e))

@commands.command()
async def rename_canvas_file_cmd(
    body: RenameCanvasFileRequest, app_handle: AppHandle
) -> dict:
    """Rename a canvas or book file on disk and update the database."""
    try:
        vault_service: VaultService = Manager.state(app_handle, VaultService)
        new_path = vault_service.rename_canvas_file(
            body.file_id, body.old_path, body.new_name
        )
        return ok({"new_path": new_path})
    except FileNotFoundError as e:
        log.error("rename_canvas_not_found", error=str(e), file_id=body.file_id)
        return err(CANVAS_NOT_FOUND, str(e))
    except FileExistsError as e:
        log.error("rename_canvas_conflict", error=str(e), file_id=body.file_id)
        return err(SAVE_FAILED, str(e))
    except Exception as e:
        log.error("rename_canvas_failed", error=str(e), file_id=body.file_id)
        return err(SAVE_FAILED, str(e))

@commands.command()
async def get_resource_path_cmd(
    body: GetResourcePathRequest, app_handle: AppHandle
) -> dict:
    """Resolves the absolute OS path for a resource, with lazy integrity checks.

    Routes through ResourceManager.resolve_resource_path() so that missing files
    trigger recovery (canvas) or a regeneration_required signal (thumbnail).
    """
    try:
        from sushi.filesys import get_note_filepath
        vault_service: VaultService = Manager.state(app_handle, VaultService)
        note_path = get_note_filepath(vault_service.db, body.note_id)
        if not note_path:
            return err(NOTE_NOT_FOUND, f"Note {body.note_id} not found")

        result = vault_service.resource_manager.resolve_resource_path(
            filename=body.filename,
            note_dir=note_path.parent,
            block_id=body.block_id,
            block_data=body.block_data,
        )
        return ok(result)
    except Exception as e:
        log.error("get_resource_path_failed", error=str(e), note_id=body.note_id)
        return err(NOTE_NOT_FOUND, str(e))

@commands.command()
async def save_canvas_block_cmd(
    body: SaveCanvasBlockRequest, app_handle: AppHandle
) -> dict:
    """Save an embedded canvas block's data and thumbnail inside a note's resources dir."""
    try:
        vault_service: VaultService = Manager.state(app_handle, VaultService)
        thumb_filename = vault_service.save_canvas_block(
            body.note_id,
            body.block_id,
            body.canvas_ref,
            body.canvas_data,
            body.thumbnail_data_url,
        )
        return ok({"thumbnail_ref": thumb_filename})
    except FileNotFoundError as e:
        log.error("canvas_block_save_note_not_found", error=str(e), note_id=body.note_id)
        return err(NOTE_NOT_FOUND, str(e))
    except Exception as e:
        log.error("canvas_block_save_failed", error=str(e), note_id=body.note_id)
        return err(SAVE_FAILED, str(e))

@commands.command()
async def load_canvas_block_cmd(
    body: LoadCanvasBlockRequest, app_handle: AppHandle
) -> dict:
    """Load an embedded canvas block's stored data from a note's resources dir."""
    try:
        vault_service: VaultService = Manager.state(app_handle, VaultService)
        data = vault_service.load_canvas_block(body.note_id, body.canvas_ref)
        return ok({"data": data})
    except FileNotFoundError as e:
        log.error("canvas_block_load_note_not_found", error=str(e), note_id=body.note_id)
        return err(NOTE_NOT_FOUND, str(e))
    except Exception as e:
        log.error("canvas_block_load_failed", error=str(e), note_id=body.note_id)
        return err(LOAD_FAILED, str(e))
