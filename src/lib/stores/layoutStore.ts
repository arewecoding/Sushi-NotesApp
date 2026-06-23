/**
 * layoutStore.ts
 * ==============
 * UI-layout state: open/closed panels, panel widths, active right-panel tab,
 * and search modal visibility. These writable stores are consumed by the
 * three layout components (NavRail, LeftPanel, RightPanel) and the SearchModal.
 */
import { writable, derived } from 'svelte/store';

export const isRightPanelOpen = writable(true);
export const isLeftPanelOpen = writable(true);
export const isSearchOpen = writable(false);
export const leftPanelWidth = writable(256);
export const rightPanelWidth = writable(300);
export const rightPanelTab = writable<'details' | 'chat'>('chat');
export const activeMainTab = writable<'notes' | 'canvas'>('notes');

export const viewportWidth = writable(1024);
export const isMobileMode = derived(viewportWidth, ($w) => $w < 768);

let wasMobileMode = false;
isMobileMode.subscribe(isMobile => {
    if (isMobile && !wasMobileMode) {
        // If suddenly shortened to mobile width, or started small
        isLeftPanelOpen.set(false);
        isRightPanelOpen.set(false);
    }
    wasMobileMode = isMobile;
});

// Enforce mutual exclusivity in mobile mode
import { get } from 'svelte/store';
isLeftPanelOpen.subscribe(open => {
    if (open && get(isMobileMode)) {
        isRightPanelOpen.set(false);
    }
});
isRightPanelOpen.subscribe(open => {
    if (open && get(isMobileMode)) {
        isLeftPanelOpen.set(false);
    }
});
