"""Tables IPC command handlers."""

import structlog

from pytauri import AppHandle
from sushi.models import ParseCSVPayload, ExportCSVPayload, ExportMarkdownPayload, ok, err
from sushi.ipc.registry import commands

log = structlog.get_logger(__name__)


@commands.command()
async def parse_table_csv_cmd(
    body: ParseCSVPayload, app_handle: AppHandle
) -> dict:
    """Parse CSV text into TableBlock rows and columns using csv module."""
    import csv
    import io
    import uuid
    try:
        if not body.csv_text.strip():
            return err("EMPTY_INPUT", "CSV text cannot be empty.")

        reader = csv.reader(io.StringIO(body.csv_text), delimiter=body.delimiter)
        raw_rows = list(reader)

        if not raw_rows:
            return err("EMPTY_INPUT", "No rows found in CSV.")

        first_row = raw_rows[0]
        has_numeric = any(cell.strip().replace('.', '', 1).isdigit() and cell.strip() != '' for cell in first_row)

        if has_numeric:
            header_labels = [f"Column {i+1}" for i in range(len(first_row))]
            data_rows = raw_rows
        else:
            header_labels = first_row
            data_rows = raw_rows[1:]

        cols = []
        for label in header_labels:
            cols.append({
                "id": str(uuid.uuid4()),
                "header": label,
                "width": 120,
                "align": "left",
                "type": "text",
                "options": []
            })

        rows = []
        for raw_row in data_rows:
            padded_row = raw_row + [""] * max(0, len(cols) - len(raw_row))
            trimmed_row = padded_row[:len(cols)]

            cells = {}
            for col, cell_val in zip(cols, trimmed_row):
                cells[col["id"]] = {"value": cell_val, "raw": cell_val, "checked": False, "tags": []}

            rows.append({
                "id": str(uuid.uuid4()),
                "cells": cells,
                "height": "comfortable"
            })

        return ok({"columns": cols, "rows": rows})
    except Exception as e:
        log.error("parse_table_csv_failed", error=str(e))
        return err("PARSE_FAILED", str(e))

@commands.command()
async def export_table_csv_cmd(
    body: ExportCSVPayload, app_handle: AppHandle
) -> dict:
    import csv
    import io
    try:
        output = io.StringIO()
        writer = csv.writer(output, delimiter=body.delimiter, lineterminator='\n')

        headers = [c.get("header", "") for c in body.columns]
        writer.writerow(headers)

        for row in body.rows:
            cells = row.get("cells", {})
            out_row = []
            for c in body.columns:
                cell = cells.get(c.get("id"), {})
                ctype = c.get("type", "text")
                if ctype == "checkbox":
                    out_row.append("true" if cell.get("checked", False) else "false")
                else:
                    out_row.append(str(cell.get("value", "")))
            writer.writerow(out_row)

        return ok({"csv_text": output.getvalue()})
    except Exception as e:
        log.error("export_table_csv_failed", error=str(e))
        return err("EXPORT_FAILED", str(e))

@commands.command()
async def export_table_markdown_cmd(
    body: ExportMarkdownPayload, app_handle: AppHandle
) -> dict:
    try:
        headers = []
        align_map = {}
        for c in body.columns:
            header_text = c.get("header", "")
            headers.append(header_text)
            align_map[c.get("id")] = c.get("align", "left")

        grid = [headers]
        for row in body.rows:
            cells = row.get("cells", {})
            row_data = []
            for c in body.columns:
                cell = cells.get(c.get("id"), {})
                ctype = c.get("type", "text")
                if ctype == "checkbox":
                    v = "☑" if cell.get("checked", False) else "☐"
                if ctype == "select":
                    v = cell.get("value", "")
                else:
                    v = str(cell.get("value", ""))
                row_data.append(v)
            grid.append(row_data)

        # Calculate column widths
        col_widths = [0] * len(body.columns)
        for row_idx, row_data in enumerate(grid):
            for i, cell_val in enumerate(row_data):
                col_widths[i] = max(col_widths[i], len(cell_val))

        def pad(text, width, align="left"):
            if align == "right":
                return text.rjust(width)
            elif align == "center":
                return text.center(width)
            else:
                return text.ljust(width)

        md_lines = []
        header_line = "| " + " | ".join(pad(headers[i], col_widths[i], "center") for i in range(len(headers))) + " |"
        md_lines.append(header_line)

        # Separator line
        sep_parts = []
        for i, c in enumerate(body.columns):
            w = max(3, col_widths[i])
            a = c.get("align", "left")
            if a == "center":
                sep_parts.append(":" + "-" * w + ":")
            elif a == "right":
                sep_parts.append("-" * (w + 1) + ":")
            else:
                sep_parts.append(":" + "-" * (w + 1))
        md_lines.append("|" + "|".join(sep_parts) + "|")

        for row_data in grid[1:]:
            padded_cells = [pad(row_data[i], col_widths[i], align_map[body.columns[i].get("id")]) for i in range(len(row_data))]
            md_lines.append("| " + " | ".join(padded_cells) + " |")

        return ok({"markdown": "\\n".join(md_lines) + "\\n"})
    except Exception as e:
        log.error("export_table_markdown_failed", error=str(e))
        return err("EXPORT_FAILED", str(e))
