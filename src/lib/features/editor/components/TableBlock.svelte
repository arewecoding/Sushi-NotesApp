<script lang="ts">
    import { createEventDispatcher, tick } from 'svelte';
    import { onMount, onDestroy } from 'svelte';
    import type { TableBlock, TableRow, ColumnDef, CellData, SortDir } from '$lib/types/table';
    import { parseTableCsvCmd, exportTableCsvCmd, exportTableMarkdownCmd } from '$lib/ipc/clients/apiClient';
    import { activeTableToolbar } from "$lib/features/editor/tableToolbarStore";
    import { GripVertical } from "lucide-svelte";

    let { block, noteId }: { block: TableBlock; noteId: string } = $props();

    const dispatch = createEventDispatcher<{
        change: TableBlock;
        delete: void;
        focus: void;
        blur: void;
    }>();

    // =============== STATE (Local, non-reactive buffers) ===============
    
    // Write buffer for in-flight edits before confirmation
    const pendingEdits = new Map<string, string>(); // "rowId:colId" -> value

    // Selection & Focus
    let selectedCell: { rowId: string; colId: string } | null = $state(null);
    let editingCell: { rowId: string; colId: string } | null = $state(null);
    let selectionRange: { start: {rowId: string, colId: string}, end: {rowId: string, colId: string} } | null = $state(null);
    let isFocused = $state(false);

    // Sort State
    let sortColId: string | null = $state(null);
    let sortDir: SortDir = $state("asc");
    
    // Columns & Sorting Computations
    // derived sorting:
    let sortedRowIds = $derived.by(() => {
        if (!sortColId) return block.data.rows.map(r => r.id);
        const colType = block.data.columns.find(c => c.id === sortColId)?.type || 'text';
        return [...block.data.rows].sort((a, b) => {
            let va = a.cells[sortColId!]?.value || '';
            let vb = b.cells[sortColId!]?.value || '';
            
            if (colType === 'number') {
                const na = parseFloat(va);
                const nb = parseFloat(vb);
                if (!isNaN(na) && !isNaN(nb)) {
                    return sortDir === 'asc' ? na - nb : nb - na;
                }
            }
            if (colType === 'checkbox') {
                 let ca = a.cells[sortColId!]?.checked ? 1 : 0;
                 let cb = b.cells[sortColId!]?.checked ? 1 : 0;
                 return sortDir === 'asc' ? ca - cb : cb - ca;
            }
            
            const cmp = va.localeCompare(vb);
            return sortDir === 'asc' ? cmp : -cmp;
        }).map(r => r.id);
    });

    // Column Resize
    let resizingColId:   string | null = $state(null);
    let resizeStartX     = 0;
    let resizeStartWidth = 0;
    let colWidths = $state<Record<string, number>>({});

    $effect(() => {
        // sync col widths on block change when not resizing
        if (!resizingColId) {
            let cw: Record<string, number> = {};
            block.data.columns.forEach(c => cw[c.id] = c.width);
            colWidths = cw;
        }
    });

    // Drag Reorder
    let draggingRowId: string | null = $state(null);
    let draggingColId: string | null = $state(null);
    let dragOverIndex = $state(-1);

    // Number validation
    let validationErrors = $state(new Set<string>()); // "rowId:colId"

    // Select Tool State
    let selectDropdownOpenFor: { rowId: string; colId: string } | null = $state(null);
    let newSelectOption = $state("");

    // Tracking user alignment sets
    let userHasSetAlign = $state(new Set<string>()); // track colId

    // References
    let containerEl: HTMLElement | null = $state(null);

    // =============== UTILS ===============

    function applyEditsAndDispatch() {
        if (pendingEdits.size === 0) return;
        
        let newBlock = JSON.parse(JSON.stringify(block)) as TableBlock;
        
        for (const [key, val] of pendingEdits.entries()) {
            const [rowId, colId] = key.split(":");
            const row = newBlock.data.rows.find(r => r.id === rowId);
            if (row) {
                // Number validation logic
                const col = newBlock.data.columns.find(c => c.id === colId);
                let finalVal = val;
                
                if (col && col.type === 'number') {
                    const parsed = parseFloat(val);
                    if (!isNaN(parsed) && val.trim() !== '') {
                        finalVal = parsed.toString(); // Wait, let's keep it simple, or up to 4 decimals?
                        // Format to at most 4 decimals
                        finalVal = Math.round(parsed * 10000) / 10000 + "";
                        validationErrors.delete(key);
                    } else if (val.trim() === '') {
                        finalVal = "";
                        validationErrors.delete(key);
                    } else {
                        validationErrors.add(key);
                    }
                }

                if (!row.cells[colId]) {
                    row.cells[colId] = { value: finalVal, raw: val, checked: false, tags: [] };
                } else {
                    row.cells[colId].value = finalVal;
                    row.cells[colId].raw = val;
                }
            }
        }
        
        pendingEdits.clear();
        validationErrors = validationErrors; // trigger reactivity
        dispatch("change", newBlock);
    }

    function dispatchBlockUpdate(mutator: (b: TableBlock) => void) {
        // Clone block and apply any pending edits locally before the mutation.
        // This avoids a double-dispatch race where the prop might be stale.
        let newBlock = JSON.parse(JSON.stringify(block)) as TableBlock;
        
        // Apply pending edits into the clone
        if (pendingEdits.size > 0) {
            for (const [key, val] of pendingEdits.entries()) {
                const [rowId, colId] = key.split(":");
                const row = newBlock.data.rows.find(r => r.id === rowId);
                if (row) {
                    if (!row.cells[colId]) {
                        row.cells[colId] = { value: val, raw: val, checked: false, tags: [] };
                    } else {
                        row.cells[colId].value = val;
                        row.cells[colId].raw = val;
                    }
                }
            }
            pendingEdits.clear();
        }
        
        mutator(newBlock);
        dispatch("change", newBlock);
    }

    // =============== INTERACTION HANDLERS ===============

    function handleCellClick(rowId: string, colId: string, event: MouseEvent) {
        event.stopPropagation();
        selectedCell = { rowId, colId };
        isFocused = true;
        dispatch("focus");
        focusContainer(rowId, colId);
    }

    function handleCellDblClick(rowId: string, colId: string, event: MouseEvent) {
        event.stopPropagation();
        const col = block.data.columns.find(c => c.id === colId);
        if (col?.type !== 'checkbox' && col?.type !== 'select') {
             enterEditMode(rowId, colId);
        }
    }

    function enterEditMode(rowId: string, colId: string) {
        selectedCell = { rowId, colId };
        editingCell = { rowId, colId };
        // Wait for contenteditable to render, then select text
        tick().then(() => {
            const el = document.getElementById(`cell-input-${rowId}-${colId}`);
            if (el) {
                el.focus();
                // Select all text natively
                const range = document.createRange();
                range.selectNodeContents(el);
                const sel = window.getSelection();
                sel?.removeAllRanges();
                sel?.addRange(range);
            }
        });
    }

    function cancelEditMode() {
        if (!editingCell) return;
        const key = `${editingCell.rowId}:${editingCell.colId}`;
        pendingEdits.delete(key);
        // Clear sort if active
        sortColId = null;
        editingCell = null;
    }

    function confirmEdit(rowId: string, colId: string, content: string) {
        const key = `${rowId}:${colId}`;
        pendingEdits.set(key, content);
        editingCell = null;
        applyEditsAndDispatch();
    }

    function handleCellBlur(rowId: string, colId: string, event: FocusEvent) {
        if (editingCell?.rowId === rowId && editingCell?.colId === colId) {
             const el = event.target as HTMLElement;
             confirmEdit(rowId, colId, el.textContent || "");
        }
    }

    function moveCell(dr: number, dc: number) {
        if (!selectedCell) return;
        applyEditsAndDispatch();

        const cIdx = block.data.columns.findIndex(c => c.id === selectedCell!.colId);
        const rIdx = sortedRowIds.findIndex(id => id === selectedCell!.rowId);
        
        let nextC = cIdx + dc;
        let nextR = rIdx + dr;

        if (nextC >= block.data.columns.length) {
            nextC = 0;
            nextR += 1;
        } else if (nextC < 0) {
            nextC = block.data.columns.length - 1;
            nextR -= 1;
        }

        if (nextR >= 0 && nextR < sortedRowIds.length) {
             selectedCell = { rowId: sortedRowIds[nextR], colId: block.data.columns[nextC].id };
             focusContainer(selectedCell.rowId, selectedCell.colId);
        }
    }

    function focusContainer(rowId: string, colId: string) {
        tick().then(() => {
             const el = document.getElementById(`cell-container-${rowId}-${colId}`);
             if (el) el.focus();
        });
    }

    function handleCellKeyDown(e: KeyboardEvent, rowId: string, colId: string) {
        e.stopPropagation();

        if (e.key === "Tab") {
            e.preventDefault(); // prevent inserting tab char
            if (editingCell) {
                const el = e.target as HTMLElement;
                confirmEdit(rowId, colId, el.textContent || "");
            }
            if (e.shiftKey) {
                moveCell(0, -1);
            } else {
                moveCell(0, 1);
            }
            return;
        }

        if (e.key === "Enter") {
            e.preventDefault();
            if (editingCell) {
                if (e.ctrlKey) {
                    // insert newline inside contenteditable
                    document.execCommand('insertLineBreak');
                } else {
                    const el = e.target as HTMLElement;
                    confirmEdit(rowId, colId, el.textContent || "");
                    moveCell(1, 0);
                }
            } else {
                const col = block.data.columns.find(c => c.id === colId);
                if (col?.type !== 'checkbox' && col?.type !== 'select') {
                    enterEditMode(rowId, colId);
                } else if (col?.type === 'select') {
                    selectDropdownOpenFor = { rowId, colId };
                }
            }
            return;
        }

        if (e.key === "Escape") {
            if (editingCell) {
                cancelEditMode();
                focusContainer(rowId, colId); // restore focus
            }
            return;
        }

        if (!editingCell) {
            if (e.key === "ArrowRight") moveCell(0, 1);
            else if (e.key === "ArrowLeft") moveCell(0, -1);
            else if (e.key === "ArrowDown") moveCell(1, 0);
            else if (e.key === "ArrowUp") moveCell(-1, 0);
            else if (e.key === "Backspace" || e.key === "Delete") {
                confirmEdit(rowId, colId, ""); // clear cell
            }
            else if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
                // Printable key typed while selected -> enter edit mode replacing contents
                const col = block.data.columns.find(c => c.id === colId);
                if (col?.type !== "checkbox" && col?.type !== "select") {
                    enterEditMode(rowId, colId);
                    // text replacement will be naturally handled by the browser replacing selection
                }
            }
            else if (e.key === 'a' && (e.ctrlKey || e.metaKey)) {
                e.preventDefault();
                // Select all (just set range)
                if (sortedRowIds.length > 0 && block.data.columns.length > 0) {
                    selectionRange = {
                        start: { rowId: sortedRowIds[0], colId: block.data.columns[0].id },
                        end: { rowId: sortedRowIds[sortedRowIds.length-1], colId: block.data.columns[block.data.columns.length-1].id }
                    };
                }
            }
        }
    }

    function handleCheckboxToggle(rowId: string, colId: string, e: Event) {
        const input = e.target as HTMLInputElement;
        dispatchBlockUpdate(b => {
             const r = b.data.rows.find(r => r.id === rowId);
             if (r) {
                 if (!r.cells[colId]) r.cells[colId] = { value: "true", raw: "true", checked: input.checked, tags: [] };
                 else r.cells[colId].checked = input.checked;
             }
        });
    }

    // =============== COLUMN RESIZE ===============

    function startColResize(e: MouseEvent, colId: string, startWidth: number) {
        e.preventDefault();
        e.stopPropagation();
        resizingColId = colId;
        resizeStartX = e.clientX;
        resizeStartWidth = startWidth;
        document.addEventListener('mousemove', onColResizeMove);
        document.addEventListener('mouseup', onColResizeUp);
    }
    
    function onColResizeMove(e: MouseEvent) {
        if (!resizingColId) return;
        const newWidth = Math.max(60, resizeStartWidth + (e.clientX - resizeStartX));
        colWidths[resizingColId] = newWidth;
    }

    function onColResizeUp(e: MouseEvent) {
        if (!resizingColId) return;
        document.removeEventListener('mousemove', onColResizeMove);
        document.removeEventListener('mouseup', onColResizeUp);
        
        const finalWidth = colWidths[resizingColId];
        const rId = resizingColId;
        resizingColId = null;

        dispatchBlockUpdate(b => {
            const col = b.data.columns.find(c => c.id === rId);
            if (col) col.width = finalWidth;
        });
    }

    // =============== ROW REORDER ===============
    
    function startRowReorder(e: MouseEvent, rowId: string) {
        if (sortColId) return; // Cannot drag sort while inherently sorted
        e.preventDefault();
        e.stopPropagation();
        draggingRowId = rowId;
        dragOverIndex = -1;
        document.addEventListener('mousemove', onRowReorderMove);
        document.addEventListener('mouseup', onRowReorderUp);
    }

    function onRowReorderMove(e: MouseEvent) {
        if (!draggingRowId || !containerEl) return;
        
        const rowEls = Array.from(containerEl.querySelectorAll('tr[data-id]'));
        let minDiff = Infinity;
        let idx = -1;
        rowEls.forEach((el, i) => {
            const rect = el.getBoundingClientRect();
            // Check top boundary
            const diffTop = Math.abs(e.clientY - rect.top);
            if (diffTop < minDiff) {
                minDiff = diffTop;
                idx = i;
            }
            // Check bottom boundary
            const diffBottom = Math.abs(e.clientY - rect.bottom);
            if (diffBottom < minDiff) {
                minDiff = diffBottom;
                idx = i + 1;
            }
        });
        dragOverIndex = idx;
    }

    function onRowReorderUp(e: MouseEvent) {
        document.removeEventListener('mousemove', onRowReorderMove);
        document.removeEventListener('mouseup', onRowReorderUp);
        
        if (draggingRowId && dragOverIndex !== -1) {
             dispatchBlockUpdate(b => {
                const oldIdx = b.data.rows.findIndex(r => r.id === draggingRowId);
                let newIdx = dragOverIndex;
                 if (oldIdx !== -1) {
                     const [removed] = b.data.rows.splice(oldIdx, 1);
                     if (newIdx > oldIdx) newIdx--; // adjust for removed item
                     b.data.rows.splice(newIdx, 0, removed);
                 }
             });
        }
        draggingRowId = null;
        dragOverIndex = -1;
    }

    // =============== COL REORDER ===============
    
    function startColReorder(e: MouseEvent, colId: string) {
        e.preventDefault();
        e.stopPropagation();
        draggingColId = colId;
        dragOverIndex = -1;
        document.addEventListener('mousemove', onColReorderMove);
        document.addEventListener('mouseup', onColReorderUp);
    }

    function onColReorderMove(e: MouseEvent) {
        if (!draggingColId || !containerEl) return;
        
        const colEls = Array.from(containerEl.querySelectorAll('th[data-id]'));
        let minDiff = Infinity;
        let idx = -1;
        colEls.forEach((el, i) => {
            const rect = el.getBoundingClientRect();
            const diffLeft = Math.abs(e.clientX - rect.left);
            if (diffLeft < minDiff) {
                minDiff = diffLeft;
                idx = i;
            }
            const diffRight = Math.abs(e.clientX - rect.right);
            if (diffRight < minDiff) {
                minDiff = diffRight;
                idx = i + 1;
            }
        });
        dragOverIndex = idx;
    }

    function onColReorderUp(e: MouseEvent) {
        document.removeEventListener('mousemove', onColReorderMove);
        document.removeEventListener('mouseup', onColReorderUp);
        
        if (draggingColId && dragOverIndex !== -1) {
             dispatchBlockUpdate(b => {
                const oldIdx = b.data.columns.findIndex(c => c.id === draggingColId);
                let newIdx = dragOverIndex;
                 if (oldIdx !== -1) {
                     const [removed] = b.data.columns.splice(oldIdx, 1);
                     if (newIdx > oldIdx) newIdx--;
                     b.data.columns.splice(newIdx, 0, removed);
                 }
             });
        }
        draggingColId = null;
        dragOverIndex = -1;
    }

    // =============== TOOLBAR ACTIONS ===============

    function addRow(direction: 'above' | 'below') {
        dispatchBlockUpdate(b => {
            const id = crypto.randomUUID();
            const newRow: TableRow = { id, cells: {}, height: b.data.row_height };
            b.data.columns.forEach(c => {
                newRow.cells[c.id] = { value: "", raw: "", checked: false, tags: [] };
            });

            if (selectedCell) {
                const idx = b.data.rows.findIndex(r => r.id === selectedCell!.rowId);
                if (idx !== -1) {
                    b.data.rows.splice(direction === 'above' ? idx : idx + 1, 0, newRow);
                } else {
                    b.data.rows.push(newRow);
                }
            } else {
                b.data.rows.push(newRow);
            }
        });
    }

    function addCol(direction: 'left' | 'right') {
        dispatchBlockUpdate(b => {
            const id = crypto.randomUUID();
            const newCol: ColumnDef = { id, header: "New Col", width: 120, align: "left", type: "text", options: [] };
            
            b.data.rows.forEach(r => {
                r.cells[id] = { value: "", raw: "", checked: false, tags: [] };
            });

            if (selectedCell) {
                const idx = b.data.columns.findIndex(c => c.id === selectedCell!.colId);
                if (idx !== -1) {
                    b.data.columns.splice(direction === 'left' ? idx : idx + 1, 0, newCol);
                } else {
                    b.data.columns.push(newCol);
                }
            } else {
                b.data.columns.push(newCol);
            }
        });
    }

    function deleteRow() {
        if (!selectedCell || block.data.rows.length <= 1) return;
        dispatchBlockUpdate(b => {
            b.data.rows = b.data.rows.filter(r => r.id !== selectedCell!.rowId);
            selectedCell = null;
        });
    }

    function deleteCol() {
        if (!selectedCell || block.data.columns.length <= 1) return;
        const targetColId = selectedCell.colId;
        dispatchBlockUpdate(b => {
            b.data.columns = b.data.columns.filter(c => c.id !== targetColId);
            b.data.rows.forEach(r => {
                delete r.cells[targetColId];
            });
            selectedCell = null;
        });
    }

    function setAlign(align: 'left' | 'center' | 'right') {
        if (!selectedCell) return;
        dispatchBlockUpdate(b => {
            const col = b.data.columns.find(c => c.id === selectedCell!.colId);
            if (col) {
                col.align = align;
                userHasSetAlign.add(col.id);
            }
        });
    }

    function setType(type: 'text' | 'number' | 'checkbox' | 'select') {
        if (!selectedCell) return;
        dispatchBlockUpdate(b => {
            const col = b.data.columns.find(c => c.id === selectedCell!.colId);
            if (col) {
                col.type = type;
                if (type === 'number' && !userHasSetAlign.has(col.id)) {
                    col.align = 'right';
                }
                
                // Conversions
                if (type === 'checkbox') {
                    b.data.rows.forEach(r => {
                        const cell = r.cells[col.id];
                        if (cell) {
                            const v = cell.value.toLowerCase().trim();
                            cell.checked = (v === 'true' || v === '1' || v === 'yes');
                        }
                    });
                } else if (type === 'number') {
                     b.data.rows.forEach(r => {
                        const cell = r.cells[col.id];
                        if (cell) {
                            if (isNaN(parseFloat(cell.value))) {
                                cell.value = "";
                            }
                        }
                    });
                } else if (type === 'select') {
                     const opts = new Set<string>();
                     b.data.rows.forEach(r => {
                        const cell = r.cells[col.id];
                        if (cell && cell.value.trim() !== '') opts.add(cell.value.trim());
                     });
                     col.options = Array.from(opts);
                }
            }
        });
    }

    function cycleSort() {
        if (!selectedCell) return;
        if (sortColId === selectedCell.colId) {
            sortDir = sortDir === 'asc' ? 'desc' : 'asc';
        } else {
            sortColId = selectedCell.colId;
            sortDir = 'asc';
        }
    }

    function applySort() {
        if (!sortColId) return;
        dispatchBlockUpdate(b => {
             const orderedRows = sortedRowIds.map(id => b.data.rows.find(r => r.id === id)!);
             b.data.rows = orderedRows;
        });
        sortColId = null;
    }

    function toggleProp(key: 'has_header_row' | 'has_header_col' | 'stripe_rows') {
        dispatchBlockUpdate(b => {
            b.data[key] = !b.data[key];
        });
    }

    async function exportTable(format: 'markdown' | 'csv' | 'tsv') {
        try {
            let res: any;
            if (format === 'markdown') {
                res = await exportTableMarkdownCmd(block.data.columns, block.data.rows);
                await navigator.clipboard.writeText(res.markdown);
            } else {
                const delim = format === 'csv' ? ',' : '\t';
                res = await exportTableCsvCmd(block.data.columns, block.data.rows, delim);
                await navigator.clipboard.writeText(res.csvText);
            }
            alert(`Copied as ${format.toUpperCase()}`);
        } catch (e) {
            console.error("Export failed", e);
        }
    }

    // =============== PASTE HANDLER ===============

    async function handlePaste(e: ClipboardEvent) {
        const text = e.clipboardData?.getData("text/plain");
        if (!text) return;
        
        let delim = '';
        if (text.includes('\t')) delim = '\t';
        else if (text.includes(',')) delim = ',';
        
        if (!delim) return;

        e.preventDefault();
        try {
            const res = await parseTableCsvCmd(text, delim);
            const { columns, rows } = res as any;

            if (confirm("Paste as table? [OK] replacing from selected cell, [Cancel] to ignore")) {
               dispatchBlockUpdate(b => {
                   if (!selectedCell || (b.data.rows.length === 1 && b.data.columns.length === 1)) {
                        b.data.columns = columns;
                        b.data.rows = rows;
                   } else {
                        // Merge logic
                        const cIdx = b.data.columns.findIndex(c => c.id === selectedCell!.colId);
                        const rIdx = b.data.rows.findIndex(r => r.id === selectedCell!.rowId);
                        
                        rows.forEach((pRow: any, i: number) => {
                             let targetRow = b.data.rows[rIdx + i];
                             if (!targetRow) {
                                  targetRow = { id: crypto.randomUUID(), cells: {}, height: "comfortable" };
                                  b.data.columns.forEach(c => targetRow.cells[c.id] = {value:"", raw:"", checked:false, tags:[]});
                                  b.data.rows.push(targetRow);
                             }
                             columns.forEach((pCol: any, j: number) => {
                                 let targetCol = b.data.columns[cIdx + j];
                                 if (!targetCol) {
                                     targetCol = { id: crypto.randomUUID(), header: pCol.header, width: 120, align:"left", type:"text", options:[] };
                                     b.data.columns.push(targetCol);
                                 }
                                 targetRow.cells[targetCol.id] = pRow.cells[pCol.id];
                             });
                        });
                   }
               });
            }
        } catch (err) {
            console.error("Paste parse failed", err);
        }
    }

    // Global click outside to blur logic
    function handleGlobalClick(e: MouseEvent) {
        if (containerEl && !containerEl.contains(e.target as Node)) {
             // If clicking inside the global table toolbar, do NOT blur.
             const isToolbarClick = (e.target as HTMLElement).closest('.table-toolbar');
             if (isToolbarClick) return;

             if (isFocused) {
                 isFocused = false;
                 selectedCell = null;
                 if (editingCell) cancelEditMode();
                 selectDropdownOpenFor = null;
                 activeTableToolbar.set(null);
                 dispatch("blur");
             }
        }
    }
    
    $effect(() => {
        if (isFocused) {
            activeTableToolbar.set({
                addRow,
                addCol,
                deleteRow,
                deleteCol,
                setAlign,
                setType,
                cycleSort,
                applySort,
                clearSort: () => sortColId = null,
                toggleProp,
                exportTable,
                hasSelectedCell: !!selectedCell,
                canDeleteRow: block.data.rows.length > 1,
                canDeleteCol: block.data.columns.length > 1,
                selectedColType: selectedCell ? (block.data.columns.find(c => c.id === selectedCell.colId)?.type || 'text') : 'text',
                isSortColSelected: selectedCell ? sortColId === selectedCell.colId : false,
                sortDir,
                isSortActive: !!sortColId,
                hasHeaderRow: block.data.has_header_row,
                hasHeaderCol: block.data.has_header_col,
                stripeRows: block.data.stripe_rows
            });
        }
    });
    
    onMount(() => {
        document.addEventListener('mousedown', handleGlobalClick);
    });
    onDestroy(() => {
        document.removeEventListener('mousedown', handleGlobalClick);
    });

</script>

<div
    bind:this={containerEl}
    class="table-block-wrapper group"
    onpaste={handlePaste}
>
    <!-- Toolbar extracted to MainArea -->

    <div class="table-scroll">
        <div class="table-frame">
            <table class="sushi-table" role="grid">
            <thead>
                <tr>
                    <th class="table-handle-cell"></th> <!-- Handle space -->
                    {#each block.data.columns as col, cIdx}
                        <th 
                            data-id={col.id}
                            class="table-header-cell {block.data.has_header_row ? 'table-header-strong' : ''} text-{col.align}"
                            style="width: {colWidths[col.id] || col.width}px; height: 32px;"
                            scope="col"
                        >
                            <!-- Drag Handle -->
                            <!-- svelte-ignore a11y_no_static_element_interactions -->
                            <div 
                                class="absolute left-0 top-0 bottom-0 w-4 pl-1 cursor-grab text-muted-foreground opacity-0 group-hover:opacity-100 flex items-center justify-center -translate-x-full transition-opacity" 
                                onmousedown={(e) => startColReorder(e, col.id)}
                            ><GripVertical size={14} /></div>
                            
                            <input 
                                type="text"
                                class="table-header-input"
                                value={col.header}
                                onblur={(e) => {
                                    const val = e.currentTarget.value;
                                    if (val !== col.header) {
                                        dispatchBlockUpdate(b => {
                                            const c = b.data.columns.find(cr => cr.id === col.id);
                                            if (c) c.header = val;
                                        });
                                    }
                                }}
                            />

                            <!-- Resize Handle -->
                            <!-- svelte-ignore a11y_no_static_element_interactions -->
                            <div 
                                class="absolute right-0 top-0 h-full w-1.5 cursor-col-resize hover:bg-orange-500/60 opacity-0 group-hover:opacity-100 z-10"
                                aria-label={`Resize column ${col.header}`}
                                onmousedown={(e) => startColResize(e, col.id, colWidths[col.id] || col.width)}
                            ></div>

                            {#if dragOverIndex === cIdx && draggingColId !== null}
                                <div class="absolute w-0.5 bg-orange-500 h-full top-0 left-0 z-10 -ml-[1px]"></div>
                            {/if}
                        </th>
                    {/each}
                    {#if dragOverIndex === block.data.columns.length && draggingColId !== null}
                        <th class="p-0 border-0 relative"><div class="absolute w-0.5 bg-orange-500 h-full top-0 left-0 z-10 -ml-[1px]"></div></th>
                    {/if}
                </tr>
            </thead>
            <tbody>
                {#each sortedRowIds as rowId, rIdx}
                    {@const row = block.data.rows.find(r => r.id === rowId)!}
                    <tr 
                        data-id={rowId}
                        class="table-row group/row {block.data.stripe_rows && rIdx % 2 === 1 ? 'table-row-striped' : ''}"
                    >
                        <!-- Row drag handle -->
                        <td class="table-row-handle-cell">
                            <!-- svelte-ignore a11y_no_static_element_interactions -->
                            <div 
                                class="cursor-grab text-muted-foreground opacity-0 group-hover/row:opacity-100 flex items-center justify-center w-full h-full transition-opacity"
                                onmousedown={(e) => startRowReorder(e, rowId)}
                            ><GripVertical size={14} /></div>
                            {#if dragOverIndex === rIdx && draggingRowId !== null}
                                <div class="absolute h-0.5 bg-orange-500 w-[2000px] left-0 top-0 z-10 -mt-[1px]"></div>
                            {/if}
                        </td>

                        {#each block.data.columns as col, colIdx}
                            {@const cell = row.cells[col.id] || {value: "", raw: "", checked: false}}
                            {@const isEditing = editingCell?.rowId === rowId && editingCell?.colId === col.id}
                            {@const isSelected = selectedCell?.rowId === rowId && selectedCell?.colId === col.id}
                            {@const isInvalid = validationErrors.has(`${rowId}:${col.id}`)}
                            
                            <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
                            <td 
                                id="cell-container-{rowId}-{col.id}"
                                tabindex={isSelected ? 0 : -1}
                                class="table-cell
                                       {block.data.has_header_col && colIdx === 0 ? 'table-cell-header-col' : ''}
                                       {isSelected && !isEditing ? 'table-cell-selected z-10' : ''}
                                       {isEditing ? 'table-cell-editing z-20' : ''}
                                       {isInvalid ? 'table-cell-invalid' : ''}
                                       {block.data.row_height === 'compact' ? 'h-7' : block.data.row_height === 'spacious' ? 'h-14' : 'h-10'}
                                       text-{col.align}"
                                onclick={(e) => handleCellClick(rowId, col.id, e)}
                                ondblclick={(e) => handleCellDblClick(rowId, col.id, e)}
                                onkeydown={(e) => handleCellKeyDown(e, rowId, col.id)}
                            >
                                {#if col.type === 'checkbox'}
                                    <div class="flex items-center justify-{col.align === 'left' ? 'start' : col.align === 'right' ? 'end' : 'center'} w-full h-full">
                                        <input 
                                            type="checkbox" 
                                            class="table-checkbox"
                                            checked={cell.checked}
                                            onchange={(e) => handleCheckboxToggle(rowId, col.id, e)}
                                        />
                                    </div>
                                    
                                {:else if col.type === 'select'}
                                    <div class="w-full h-full flex items-center justify-{col.align === 'left' ? 'start' : col.align === 'right' ? 'end' : 'center'} truncate">
                                        {#if cell.value}
                                            <span class="table-select-pill">{cell.value}</span>
                                        {/if}
                                    </div>
                                    
                                    {#if selectDropdownOpenFor?.rowId === rowId && selectDropdownOpenFor?.colId === col.id}
                                        <div class="table-select-menu">
                                            <input 
                                                type="text" 
                                                class="table-select-input"
                                                placeholder="New option... (Enter)"
                                                bind:value={newSelectOption}
                                                onkeydown={(e) => {
                                                    if (e.key === 'Enter' && newSelectOption.trim()) {
                                                        e.preventDefault();
                                                        e.stopPropagation();
                                                        dispatchBlockUpdate(b => {
                                                            const tc = b.data.columns.find(c => c.id === col.id);
                                                            if (tc && !tc.options.includes(newSelectOption)) {
                                                                tc.options.push(newSelectOption);
                                                            }
                                                            const tr = b.data.rows.find(r => r.id === rowId);
                                                            if (tr) {
                                                                tr.cells[col.id].value = newSelectOption;
                                                            }
                                                        });
                                                        selectDropdownOpenFor = null;
                                                        newSelectOption = "";
                                                    } else if (e.key === 'Escape') {
                                                        selectDropdownOpenFor = null;
                                                    }
                                                }}
                                            />
                                            {#each col.options as opt}
                                                <button class="table-select-option" onclick={() => {
                                                        dispatchBlockUpdate(b => {
                                                            const tr = b.data.rows.find(r => r.id === rowId);
                                                            if (tr) tr.cells[col.id].value = opt;
                                                        });
                                                        selectDropdownOpenFor = null;
                                                }}>{opt}</button>
                                            {/each}
                                        </div>
                                    {/if}

                                {:else}
                                    <div 
                                        id="cell-input-{rowId}-{col.id}"
                                        contenteditable={isEditing}
                                        class="outline-none w-full truncate {isEditing ? 'overflow-visible whitespace-normal' : ''}"
                                        onblur={(e) => handleCellBlur(rowId, col.id, e)}
                                    >
                                        <!-- Only read from buffer if we are editing and typing, else source of truth -->
                                        {pendingEdits.has(`${rowId}:${col.id}`) ? pendingEdits.get(`${rowId}:${col.id}`) : cell.value}
                                    </div>
                                {/if}
                            </td>
                        {/each}
                    </tr>
                {/each}
                {#if dragOverIndex === sortedRowIds.length && draggingRowId !== null}
                    <tr><td colspan={block.data.columns.length + 1} class="relative p-0 border-0 h-0"><div class="absolute h-0.5 bg-orange-500 w-[2000px] left-0 top-0 z-10 -mt-[1px]"></div></td></tr>
                {/if}
            </tbody>
            </table>
        </div>
    </div>

    <!-- Caption -->
    <div class="table-caption-wrap">
        <textarea 
            class="table-caption"
            placeholder="Add a descriptive caption..."
            rows="1"
            value={block.data.caption || ""}
            oninput={(e) => {
                const target = e.currentTarget;
                target.style.height = 'auto';
                target.style.height = target.scrollHeight + 'px';
            }}
            onblur={(e) => {
                const val = e.currentTarget.value;
                if (val !== block.data.caption) {
                    dispatchBlockUpdate(b => b.data.caption = val);
                }
            }}
        ></textarea>
    </div>
</div>

<style>
    .table-block-wrapper {
        position: relative;
        display: flex;
        width: 100%;
        flex-direction: column;
        gap: 8px;
        overflow: visible;
        outline: none;
        background: transparent;
        color: #a1a1aa;
        font-family: var(--sushi-font-mono);
        font-size: 12.5px;
    }

    .table-scroll {
        position: relative;
        width: 100%;
        overflow-x: auto;
        padding: 10px 12px 4px;
    }

    .table-frame {
        display: inline-block;
        min-width: 100%;
        overflow: hidden;
        border: 1px solid rgba(255, 255, 255, 0.065);
        border-radius: 7px;
        background: #101012;
        box-shadow: none;
    }

    .sushi-table {
        position: relative;
        min-width: 100%;
        border-collapse: collapse;
        table-layout: fixed;
    }

    .table-handle-cell,
    .table-row-handle-cell {
        width: 24px;
        padding: 0;
        border: 0;
        background: rgba(255, 255, 255, 0.015);
    }

    .table-row-handle-cell {
        position: relative;
        vertical-align: middle;
    }

    .table-header-cell {
        position: relative;
        height: 32px;
        overflow: hidden;
        border-right: 1px solid rgba(255, 255, 255, 0.06);
        border-bottom: 1px solid rgba(255, 255, 255, 0.07);
        background: rgba(255, 255, 255, 0.025);
        color: #a1a1aa;
        font-size: 12px;
        font-weight: 500;
        vertical-align: middle;
        transition: background 0.12s ease;
    }

    .table-header-cell:last-child,
    .table-cell:last-child {
        border-right: 0;
    }

    .table-header-strong {
        background: rgba(255, 255, 255, 0.04);
        color: #d4d4d8;
        font-weight: 600;
    }

    .table-header-input {
        width: 100%;
        border: 0;
        border-radius: 4px;
        background: transparent;
        color: inherit;
        font: inherit;
        outline: none;
        padding: 6px 8px;
        text-align: center;
    }

    .table-header-input:focus {
        box-shadow: inset 0 0 0 1px rgba(249, 115, 22, 0.35);
    }

    .table-row {
        position: relative;
        transition: background 0.12s ease;
    }

    .table-row:hover,
    .table-row-striped {
        background: rgba(255, 255, 255, 0.025);
    }

    .table-cell {
        position: relative;
        cursor: default;
        border-right: 1px solid rgba(255, 255, 255, 0.055);
        border-bottom: 1px solid rgba(255, 255, 255, 0.055);
        padding: 0 8px;
        vertical-align: middle;
        color: #a1a1aa;
        transition:
            background 0.12s ease,
            box-shadow 0.12s ease;
    }

    .table-cell-header-col {
        background: rgba(255, 255, 255, 0.025);
        color: #d4d4d8;
        font-weight: 500;
    }

    .table-cell-selected {
        background: rgba(249, 115, 22, 0.075);
        box-shadow: inset 0 0 0 1px rgba(249, 115, 22, 0.45);
    }

    .table-cell-editing {
        background: rgba(255, 255, 255, 0.045);
        box-shadow: inset 0 0 0 1px rgba(249, 115, 22, 0.7);
    }

    .table-cell-invalid {
        background: rgba(239, 68, 68, 0.12);
        box-shadow: inset 0 0 0 1px rgba(239, 68, 68, 0.5);
    }

    .table-checkbox {
        width: 15px;
        height: 15px;
        cursor: pointer;
        accent-color: #f97316;
    }

    .table-select-pill {
        display: inline-flex;
        max-width: 90%;
        align-items: center;
        overflow: hidden;
        border: 1px solid rgba(249, 115, 22, 0.24);
        border-radius: 999px;
        background: rgba(249, 115, 22, 0.085);
        color: #fdba74;
        font-size: 11px;
        font-weight: 500;
        padding: 1px 8px;
        text-overflow: ellipsis;
        white-space: nowrap;
    }

    .table-select-menu {
        position: absolute;
        left: 0;
        top: 100%;
        z-index: 50;
        display: flex;
        width: max-content;
        min-width: 100%;
        flex-direction: column;
        gap: 3px;
        margin-top: 4px;
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 7px;
        background: #18181b;
        padding: 4px;
        box-shadow: 0 12px 32px rgba(0, 0, 0, 0.5);
    }

    .table-select-input {
        width: 100%;
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 5px;
        background: #101012;
        color: #d4d4d8;
        font: inherit;
        font-size: 12px;
        outline: none;
        padding: 5px 8px;
    }

    .table-select-input:focus {
        border-color: rgba(249, 115, 22, 0.55);
    }

    .table-select-option {
        width: 100%;
        overflow: hidden;
        border: 0;
        border-radius: 5px;
        background: transparent;
        color: #a1a1aa;
        cursor: pointer;
        font: inherit;
        font-size: 12px;
        padding: 5px 8px;
        text-align: left;
        text-overflow: ellipsis;
        transition:
            background 0.12s ease,
            color 0.12s ease;
        white-space: nowrap;
    }

    .table-select-option:hover {
        background: rgba(255, 255, 255, 0.055);
        color: #f4f4f5;
    }

    .table-caption-wrap {
        display: flex;
        width: 100%;
        justify-content: center;
        padding: 0 24px 10px;
    }

    .table-caption {
        width: 100%;
        max-width: 760px;
        resize: none;
        border: 1px solid transparent;
        border-radius: 6px;
        background: transparent;
        color: #71717a;
        font: inherit;
        font-size: 12px;
        line-height: 1.6;
        outline: none;
        padding: 5px 10px;
        text-align: center;
        transition:
            border-color 0.12s ease,
            color 0.12s ease;
    }

    .table-caption:hover,
    .table-caption:focus {
        border-color: rgba(255, 255, 255, 0.08);
        color: #a1a1aa;
    }
</style>
