/**
 * markdownRenderer.ts
 * ===================
 * Rendering pipeline: markdown (marked) + LaTeX (KaTeX) + [[links]].
 * View mode:  renderViewHtml() — full block render
 * Edit mode:  renderLineHtml() — per-line render for Obsidian-style editing
 */
import { marked } from "marked";
import katex from "katex";
import { parseLinks } from "./linkParser";

// ── Utilities ───────────────────────────────────────────────────────────────

export function escapeHtml(s: string): string {
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function renderKatex(math: string, display: boolean): string {
    try {
        return katex.renderToString(math, {
            displayMode: display,
            throwOnError: false,
            output: "html",
        });
    } catch {
        return `<span class="katex-error">${display ? "$$" : "$"}${escapeHtml(math)}${display ? "$$" : "$"}</span>`;
    }
}

// Configure marked once
marked.use({ breaks: true, gfm: true });

// ── View-mode rendering ─────────────────────────────────────────────────────

/** Build a link HTML span from a raw [[...]] token. */
function linkToHtml(
    raw: string,
    notesList: Array<{ noteId: string; noteTitle: string }>
): string {
    for (const tok of parseLinks(raw)) {
        if (tok.type !== "link") continue;
        const title =
            tok.noteId
                ? (notesList.find((n) => n.noteId === tok.noteId)?.noteTitle ??
                    tok.display)
                : tok.display;
        const d = encodeURIComponent(raw);
        if (tok.linkType === "note")
            return `<span class="note-link note-link--note" data-link-type="note" data-note-id="${tok.noteId ?? ""}" data-raw="${d}" title="→ ${title}" contenteditable="false">${tok.display}</span>`;
        if (tok.linkType === "block")
            return `<span class="note-link note-link--block" data-link-type="block" data-note-id="${tok.noteId ?? ""}" data-block-id="${tok.blockId ?? ""}" data-raw="${d}" title="⚓ ${title} › block" contenteditable="false">${tok.display}</span>`;
        return `<span class="note-link note-link--web" data-link-type="web" data-url="${encodeURIComponent(tok.url ?? "")}" data-raw="${d}" title="↗ ${tok.url}" contenteditable="false">${tok.display} ↗</span>`;
    }
    return escapeHtml(raw);
}

/**
 * Full render for view mode — now uses line-by-line rendering to avoid
 * cross-line markdown behaviour (e.g. blockquotes bleeding into next line).
 * Each line becomes a <div class="md-line"> with rendered HTML and a
 * data-raw attribute preserving the original markdown.
 *
 * Also supports fenced code blocks (``` ... ```) — lines between fences
 * are collected and rendered as a <pre><code> block.
 */
export function renderViewHtml(
    rawText: string,
    notesList: Array<{ noteId: string; noteTitle: string }>,
    options?: { markdownTables?: boolean }
): string {
    if (!rawText.trim()) return "";
    const enableTables = options?.markdownTables !== false;

    const lines = rawText.split("\n");
    const parts: string[] = [];
    let inCodeFence = false;
    let codeFenceLines: string[] = [];
    let codeFenceLang = "";

    let inTable = false;
    let tableLines: string[] = [];

    for (const line of lines) {
        const fenceMatch = line.match(/^```(\w*)\s*$/);

        if (fenceMatch && !inCodeFence) {
            // Opening fence
            inCodeFence = true;
            codeFenceLang = fenceMatch[1] || "";
            codeFenceLines = [];
        } else if (/^```\s*$/.test(line) && inCodeFence) {
            // Closing fence — emit the code block
            const codeContent = escapeHtml(codeFenceLines.join("\n"));
            const langAttr = codeFenceLang ? ` data-lang="${escapeHtml(codeFenceLang)}"` : "";
            const langLabel = codeFenceLang
                ? `<span class="md-code-fence-lang">${escapeHtml(codeFenceLang)}</span>`
                : "";
            parts.push(
                `<div class="md-code-fence"${langAttr}>${langLabel}<pre><code>${codeContent}</code></pre></div>`
            );
            inCodeFence = false;
            codeFenceLines = [];
            codeFenceLang = "";
        } else if (inCodeFence) {
            // Inside a fence — collect raw lines
            codeFenceLines.push(line);
        } else if (enableTables && /^\s*\|.*\|\s*$/.test(line)) {
            // Table row detection (only when markdown tables flag is on)
            inTable = true;
            tableLines.push(line);
        } else {
            // Flush table if we were in one
            if (inTable) {
                const tableContent = tableLines.join("\n");
                const html = marked.parse(tableContent) as string;
                // Add a wrapper for styling if needed, but marked handles the table tags
                parts.push(`<div class="md-table-wrapper" data-raw="${encodeURIComponent(tableContent)}">${html}</div>`);
                inTable = false;
                tableLines = [];
            }

            // Normal line — check for indentation
            const html = renderLineHtml(line, notesList);
            const enc = encodeURIComponent(line);

            // Count leading spaces for indent guides
            const leadingMatch = line.match(/^( +)/);
            if (leadingMatch) {
                const spaces = leadingMatch[1].length;
                const levels = Math.floor(spaces / 4);
                if (levels > 0) {
                    // Build indent guide markers
                    let guides = "";
                    for (let g = 1; g <= levels; g++) {
                        const px = g * 4 * 7.8; // ~7.8px per ch in monospace
                        guides += `<span class="md-indent-guide" style="left:${px}px"></span>`;
                    }
                    parts.push(`<div class="md-line md-indented" data-raw="${enc}" style="--indent-px:${spaces * 7.8}px">${guides}${html}</div>`);
                    continue;
                }
            }

            parts.push(`<div class="md-line" data-raw="${enc}">${html}</div>`);
        }
    }

    // If we ended inside an unclosed fence, render collected lines as code anyway
    if (inCodeFence && codeFenceLines.length > 0) {
        const codeContent = escapeHtml(codeFenceLines.join("\n"));
        parts.push(
            `<div class="md-code-fence"><pre><code>${codeContent}</code></pre></div>`
        );
    }
    
    // Flush trailing table
    if (inTable && tableLines.length > 0) {
        const tableContent = tableLines.join("\n");
        const html = marked.parse(tableContent) as string;
        parts.push(`<div class="md-table-wrapper" data-raw="${encodeURIComponent(tableContent)}">${html}</div>`);
    }

    return parts.join("");
}

// ── Edit-mode: per-line renderer (Obsidian approach) ────────────────────────

/**
 * Render a single raw markdown line to HTML — no <p> wrapper.
 * Used in both view mode (via renderViewHtml) and edit mode.
 */
export function renderLineHtml(
    line: string,
    notesList: Array<{ noteId: string; noteTitle: string }>
): string {
    // Blank line — <br> preserves height without adding visible characters
    if (!line.trim()) return "<br>";

    // Extract [[links]] → placeholders before marked touches them
    const linkRaws: string[] = [];
    const withPH = line.replace(/\[\[[^\]]+\]\]/g, (m) => {
        const i = linkRaws.push(m) - 1;
        return `LNKPH${i}END`;
    });

    // Helper: restore links + apply KaTeX to an inline HTML string
    function finalize(html: string): string {
        html = html.replace(/\$([^$\n]+?)\$/g, (_, m) => renderKatex(m, false));
        html = html.replace(/LNKPH(\d+)END/g, (_, i) =>
            linkToHtml(linkRaws[Number(i)], notesList)
        );
        return html;
    }

    // ── Block-level detections ─────────────────────────────────────────────

    // Heading: # … ###### …
    const hMatch = withPH.match(/^(#{1,6}) (.*)/);
    if (hMatch) {
        const lvl = hMatch[1].length;
        const inner = finalize(marked.parseInline(hMatch[2]) as string);
        return `<h${lvl} class="md-h${lvl}">${inner}</h${lvl}>`;
    }

    // Horizontal rule
    if (/^(---+|\*\*\*+|___+)$/.test(withPH.trim())) {
        return `<hr class="md-hr">`;
    }

    // Blockquote: > …
    const bqMatch = withPH.match(/^> (.*)/);
    if (bqMatch) {
        const inner = finalize(marked.parseInline(bqMatch[1]) as string);
        return `<span class="md-bq">${inner}</span>`;
    }

    // Unordered list item: - / * / +
    const ulMatch = withPH.match(/^([*\-+]) (.*)/);
    if (ulMatch) {
        const inner = finalize(marked.parseInline(ulMatch[2]) as string);
        return `<span class="md-li"><span class="md-li-dot">•</span><span class="md-li-text">${inner}</span></span>`;
    }

    // Ordered list item: 1. / 2. …
    const olMatch = withPH.match(/^(\d+)\. (.*)/);
    if (olMatch) {
        const inner = finalize(marked.parseInline(olMatch[2]) as string);
        return `<span class="md-li"><span class="md-li-dot">${olMatch[1]}.</span><span class="md-li-text">${inner}</span></span>`;
    }

    // Code fence start/end  (show raw — fences are handled by full-block render)
    if (/^```/.test(withPH)) return escapeHtml(line);

    // ── Plain inline text ──────────────────────────────────────────────────
    const html = finalize(marked.parseInline(withPH) as string);
    return html;
}
