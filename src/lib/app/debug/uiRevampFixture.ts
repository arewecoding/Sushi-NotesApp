import type { NoteBlock, NoteContent, NoteListItem } from "$lib/ipc/clients/_apiTypes";

export const uiRevampNotes: NoteListItem[] = [
    { noteId: "ui-revamp-note", noteTitle: "Sushi UI v0.2" },
    { noteId: "ui-revamp-links", noteTitle: "Linked References" },
    { noteId: "ui-revamp-canvas", noteTitle: "Canvas Experiments" },
];

export const uiRevampBlocks: NoteBlock[] = [
    {
        blockId: "ui-text-intro",
        type: "text",
        version: "1",
        tags: [],
        backlinks: [],
        data: {
            content:
                "The new Sushi editor should feel compact, finished, and quiet. **Important text** stays readable without glowing badges, _emphasis_ is subtle, and `inline code` belongs to the same surface.\n\n- dense block rhythm\n- hover controls without layout shift\n- links like [[Linked References|ui-revamp-links]] and https://example.com",
        },
    },
    {
        blockId: "ui-todo-followup",
        type: "todo",
        version: "1",
        tags: [],
        backlinks: [],
        data: {
            checked: false,
            content: "Tighten artifact blocks after prose is visually stable.",
        },
    },
    {
        blockId: "ui-link-reference",
        type: "link",
        version: "1",
        tags: [],
        backlinks: [],
        data: {
            title: "Linked References",
            path: "Vault / Research / Linked References",
            refType: "note",
            noteId: "ui-revamp-links",
        },
    },
    {
        blockId: "ui-code-sample",
        type: "code",
        version: "1",
        tags: [],
        backlinks: [],
        data: {
            language: "javascript",
            code:
                "type BlockShell = {\n    leftGutter: 28;\n    contentMax: 800;\n    rightGutter: 32;\n};\n\nexport function describe(shell: BlockShell) {\n    return `Sushi shell: ${shell.contentMax}px`;\n}",
        },
    },
    {
        blockId: "ui-latex-sample",
        type: "latex",
        version: "1",
        tags: [],
        backlinks: [],
        data: {
            content: "E = mc^2",
        },
    },
    {
        blockId: "ui-table-sample",
        type: "table",
        version: "1",
        tags: [],
        backlinks: [],
        data: {
            columns: [
                { id: "status", header: "Status", width: 150, align: "left", type: "select", options: ["Ready", "Review", "Blocked"] },
                { id: "area", header: "Area", width: 220, align: "left", type: "text", options: [] },
                { id: "done", header: "Done", width: 90, align: "center", type: "checkbox", options: [] },
            ],
            rows: [
                {
                    id: "row-shell",
                    height: "comfortable",
                    cells: {
                        status: { value: "Ready", raw: "Ready", checked: false, tags: [] },
                        area: { value: "Block shell", raw: "Block shell", checked: false, tags: [] },
                        done: { value: "", raw: "", checked: true, tags: [] },
                    },
                },
                {
                    id: "row-artifacts",
                    height: "comfortable",
                    cells: {
                        status: { value: "Review", raw: "Review", checked: false, tags: [] },
                        area: { value: "Artifact styling", raw: "Artifact styling", checked: false, tags: [] },
                        done: { value: "", raw: "", checked: false, tags: [] },
                    },
                },
            ],
            has_header_row: true,
            has_header_col: false,
            stripe_rows: false,
            row_height: "comfortable",
            caption: "Frontend harness table",
        },
    },
    {
        blockId: "ui-canvas-placeholder",
        type: "canvas",
        version: "1",
        tags: [],
        backlinks: [],
        data: {
            canvas_ref: "debug-ui-revamp.jcanvas",
            thumbnail_ref: null,
            page_size: { preset: "16:9", width: 1280, height: 720 },
        },
    },
    {
        blockId: "ui-image-placeholder",
        type: "image",
        version: "1",
        tags: [],
        backlinks: [],
        data: {
            caption: "Reference image placeholder",
            alt: "Reference image placeholder",
        },
    },
    {
        blockId: "ui-loading-code",
        type: "loading",
        version: "1",
        tags: [],
        backlinks: [],
        data: {
            blockType: "code",
        },
    },
    {
        blockId: "ui-failed-block",
        type: "failed",
        version: "1",
        tags: [],
        backlinks: [],
        data: {
            blockType: "canvas",
            error: "Preview data is unavailable in the browser harness.",
        },
    },
    {
        blockId: "ui-quote-outro",
        type: "text",
        version: "1",
        tags: [],
        backlinks: [],
        data: {
            content: "> The block UI should read like one coherent editor surface, not a stack of old widgets.",
        },
    },
];

export const uiRevampNoteContent: NoteContent = {
    noteId: "ui-revamp-note",
    title: "Sushi UI v0.2 Research Notes",
    blocks: uiRevampBlocks,
};
