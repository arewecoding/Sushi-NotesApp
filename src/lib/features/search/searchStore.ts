/**
 * Search Store — State management for lexical global search.
 *
 * Searches note titles plus indexed block content.
 */

import { writable, get } from "svelte/store";
import { searchFast } from "$lib/ipc/clients/apiClient";
import type { SearchResultItem } from "$lib/ipc/clients/_apiTypes";

export const searchResults = writable<SearchResultItem[]>([]);
export const searchLoading = writable(false);
export const selectedIndex = writable(-1);
export const lastQuery = writable("");
export const searchMessage = writable("");

const RECENT_KEY = "sushi_recent_searches";
const MAX_RECENT = 5;

function loadRecentSearches(): string[] {
    try {
        const raw = localStorage.getItem(RECENT_KEY);
        return raw ? JSON.parse(raw) : [];
    } catch {
        return [];
    }
}

export const recentSearches = writable<string[]>(loadRecentSearches());

export function addRecentSearch(query: string): void {
    const trimmed = query.trim();
    if (!trimmed) return;

    recentSearches.update((prev) => {
        const filtered = prev.filter((q) => q !== trimmed);
        const updated = [trimmed, ...filtered].slice(0, MAX_RECENT);
        localStorage.setItem(RECENT_KEY, JSON.stringify(updated));
        return updated;
    });
}

let debounceTimer: ReturnType<typeof setTimeout> | null = null;
const DEBOUNCE_MS = 150;

/**
 * Run lexical search with debouncing.
 */
export function performSearch(query: string): void {
    lastQuery.set(query);
    selectedIndex.set(-1);
    searchMessage.set("");

    if (!query.trim()) {
        searchResults.set([]);
        searchLoading.set(false);
        return;
    }

    searchLoading.set(true);

    if (debounceTimer) clearTimeout(debounceTimer);

    debounceTimer = setTimeout(async () => {
        try {
            const response = await searchFast(query, 10);
            if (get(lastQuery) === query) {
                searchResults.set(response.results);
                searchMessage.set(response.message ?? "");
            }
        } catch (err) {
            console.error("search_fast failed:", err);
            if (get(lastQuery) === query) {
                searchResults.set([]);
                searchMessage.set("Search is temporarily unavailable.");
            }
        } finally {
            if (get(lastQuery) === query) {
                searchLoading.set(false);
            }
        }
    }, DEBOUNCE_MS);
}

/**
 * Reset all search state (call when modal closes).
 */
export function resetSearch(): void {
    if (debounceTimer) clearTimeout(debounceTimer);
    searchResults.set([]);
    searchLoading.set(false);
    selectedIndex.set(-1);
    lastQuery.set("");
    searchMessage.set("");
}
