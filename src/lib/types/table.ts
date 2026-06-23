export type CellType    = "text" | "number" | "checkbox" | "select";
export type Alignment   = "left" | "center" | "right";
export type RowHeight   = "compact" | "comfortable" | "spacious";
export type SortDir     = "asc" | "desc";

export interface CellData {
    value:   string;
    raw:     string;
    checked: boolean;
    tags:    string[];
}

export interface ColumnDef {
    id:      string;
    header:  string;
    width:   number;
    align:   Alignment;
    type:    CellType;
    options: string[];
}

export interface TableRow {
    id:     string;
    cells:  Record<string, CellData>;
    height: RowHeight;
}

export interface TableBlockData {
    columns:        ColumnDef[];
    rows:           TableRow[];
    has_header_row: boolean;
    has_header_col: boolean;
    stripe_rows:    boolean;
    row_height:     RowHeight;
    caption:        string;
}

export interface TableBlock {
    blockId:   string;
    type:      "table";
    data:      TableBlockData;
    version:   string;
    tags:      string[];
    backlinks: unknown[];
}
