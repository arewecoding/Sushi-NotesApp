import { writable } from 'svelte/store';

export const pdfNavState = writable<{
    pageNum: number;
    pageCount: number;
    zoomLevel: number;
    goNext: () => void;
    goPrev: () => void;
    goToPage: (n: number) => void;
    fitToPage: () => void;
    fitToWidth: () => void;
    setZoom: (z: number) => void;
    // Phase 13.5: view mode toggle
    viewMode: 'single_page' | 'continuous';
    toggleViewMode: () => void;
} | null>(null);
