import { writable } from 'svelte/store';

export type TableToolbarState = {
    addRow: (direction: 'above' | 'below') => void;
    addCol: (direction: 'left' | 'right') => void;
    deleteRow: () => void;
    deleteCol: () => void;
    setAlign: (align: 'left' | 'center' | 'right') => void;
    setType: (type: 'text' | 'number' | 'checkbox' | 'select') => void;
    cycleSort: () => void;
    applySort: () => void;
    clearSort: () => void;
    toggleProp: (key: 'has_header_row' | 'has_header_col' | 'stripe_rows') => void;
    exportTable: (format: 'markdown' | 'csv' | 'tsv') => void;

    hasSelectedCell: boolean;
    canDeleteRow: boolean;
    canDeleteCol: boolean;
    selectedColType: string;
    isSortColSelected: boolean;
    sortDir: 'asc' | 'desc';
    isSortActive: boolean;
    hasHeaderRow: boolean;
    hasHeaderCol: boolean;
    stripeRows: boolean;
};

export const activeTableToolbar = writable<TableToolbarState | null>(null);
