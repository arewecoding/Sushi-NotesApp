<script lang="ts">
    import { onMount } from 'svelte';
    import { ChevronDown, Plus } from 'lucide-svelte';
    import Canvas from '$lib/canvas/Canvas.svelte';
    import CanvasToolbar from '$lib/canvas/CanvasToolbar.svelte';
    import type { BackgroundConfig, Tool } from '$lib/canvas/types';
    import { DEFAULTS } from '$lib/canvas/config';
    import { initFlags } from '$lib/canvas/stores';

    type CanvasSurface = 'dark' | 'light' | 'transparent';
    export let browserHarness = false;

    let tool: Tool = 'pen';
    let color = '#f5f5f4';
    let size = 4;
    let opacity = 1;
    let textFontSize = DEFAULTS.FONT_SIZE;
    let bgConfig: BackgroundConfig = { type: 'grid', color: 'rgba(255,255,255,0.05)', spacing: 40 };
    let surface: CanvasSurface = 'dark';
    let activeTextStyle = { fontFamily: DEFAULTS.FONT_FAMILY as string, fontSize: DEFAULTS.FONT_SIZE as number, fontWeight: DEFAULTS.FONT_WEIGHT as number, fontStyle: DEFAULTS.FONT_STYLE as string, color: '#f5f5f4' };
    let canUndo = browserHarness;
    let canRedo = false;
    let selectedColor: string | null = null;
    let canvasComponent: Canvas;
    let engineInstance: any = null;
    let mockCanvas: HTMLCanvasElement;
    let recentMenuOpen = false;
    let breadcrumbRoot: HTMLElement;
    let hasCanvasContent = browserHarness;

    const recentCanvases = browserHarness ? [
        { name: 'System Architecture Sketch', date: '2 hours ago' },
        { name: 'User Flow Draft', date: 'Yesterday' },
        { name: 'Meeting Notes Canvas', date: '3 days ago' },
        { name: 'Quick Wireframe', date: '5 days ago' },
    ] : [];

    $: canvasBackground = surface === 'dark' ? '#161618' : '#f5f4f0';
    $: transparentBackground = surface === 'transparent';
    $: if (browserHarness && mockCanvas) drawMockCanvas();
    $: if (engineInstance) engineInstance.setOpacity(opacity);

    onMount(() => {
        if (!browserHarness) initFlags();
        if (browserHarness) drawMockCanvas();
        const closeRecentMenu = (event: PointerEvent) => {
            if (recentMenuOpen && breadcrumbRoot && !breadcrumbRoot.contains(event.target as Node)) recentMenuOpen = false;
        };
        const closeOnEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') recentMenuOpen = false; };
        document.addEventListener('pointerdown', closeRecentMenu);
        document.addEventListener('keydown', closeOnEscape);
        return () => {
            document.removeEventListener('pointerdown', closeRecentMenu);
            document.removeEventListener('keydown', closeOnEscape);
        };
    });

    function onAction(event: CustomEvent<string>) {
        if (browserHarness) {
            if (event.detail === 'undo') { canUndo = false; canRedo = true; }
            if (event.detail === 'redo') { canUndo = true; canRedo = false; }
            return;
        }
        canvasComponent?.doAction(event.detail);
    }

    function handleEngineReady(engine: any) {
        engineInstance = engine;
        engineInstance.setOpacity(opacity);
    }

    function updateToolSettings(event: CustomEvent<{ tool: 'pen' | 'highlighter' | 'marker'; thinning: number; streamline_factor: number }>) {
        if (!engineInstance) return;
        const configs = JSON.parse(engineInstance.getToolConfigs());
        configs[event.detail.tool] = {
            ...configs[event.detail.tool],
            thinning: event.detail.thinning,
            streamline_factor: event.detail.streamline_factor,
        };
        engineInstance.setToolConfigs(JSON.stringify(configs));
    }

    function startNewCanvas() {
        recentMenuOpen = false;
        hasCanvasContent = false;
        if (!browserHarness && canvasComponent) {
            canvasComponent.clearCanvas();
        }
    }

    function drawMockCanvas() {
        if (!mockCanvas) return;
        const rect = mockCanvas.getBoundingClientRect();
        const dpr = window.devicePixelRatio || 1;
        const width = Math.max(1, Math.round(rect.width * dpr));
        const height = Math.max(1, Math.round(rect.height * dpr));
        if (mockCanvas.width !== width || mockCanvas.height !== height) {
            mockCanvas.width = width;
            mockCanvas.height = height;
        }
        const ctx = mockCanvas.getContext('2d');
        if (!ctx) return;
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, rect.width, rect.height);
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.strokeStyle = surface === 'light' ? '#27272a' : '#f5f5f4';
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(rect.width * 0.18, rect.height * 0.31);
        ctx.bezierCurveTo(rect.width * 0.31, rect.height * 0.18, rect.width * 0.37, rect.height * 0.45, rect.width * 0.5, rect.height * 0.29);
        ctx.bezierCurveTo(rect.width * 0.57, rect.height * 0.2, rect.width * 0.68, rect.height * 0.24, rect.width * 0.78, rect.height * 0.17);
        ctx.stroke();
        ctx.strokeStyle = '#f97316';
        ctx.lineWidth = 5;
        ctx.globalAlpha = 0.75;
        ctx.beginPath();
        ctx.moveTo(rect.width * 0.24, rect.height * 0.58);
        ctx.lineTo(rect.width * 0.42, rect.height * 0.48);
        ctx.lineTo(rect.width * 0.58, rect.height * 0.65);
        ctx.lineTo(rect.width * 0.76, rect.height * 0.49);
        ctx.stroke();
        ctx.globalAlpha = 1;
    }
</script>

<div class="canvas-view" data-canvas-view>
    <div class="canvas-breadcrumb-bar" bind:this={breadcrumbRoot}>
        <span>Vault</span><span class="breadcrumb-separator">/</span><span>Sketches</span><span class="breadcrumb-separator">/</span>
        <button class:active={recentMenuOpen} class="canvas-name" onclick={() => (recentMenuOpen = !recentMenuOpen)} aria-haspopup="menu" aria-expanded={recentMenuOpen}>
            <strong>Canvas sketches</strong><ChevronDown size={11} strokeWidth={2} />
        </button>
        {#if recentMenuOpen}
            <div class="recent-menu" role="menu" data-recent-canvases-menu>
                <div class="menu-label">Recent canvases</div>
                {#if recentCanvases.length}
                    {#each recentCanvases as canvas}
                        <button class="recent-row" role="menuitem" onclick={() => (recentMenuOpen = false)}><span>{canvas.name}</span><small>{canvas.date}</small></button>
                    {/each}
                {:else}
                    <div class="recent-empty">No recent canvases</div>
                {/if}
                <div class="menu-rule"></div>
                <button class="new-canvas" role="menuitem" onclick={startNewCanvas}><Plus size={13} /><span>New canvas</span></button>
            </div>
        {/if}
    </div>

    <CanvasToolbar bind:tool bind:color bind:size bind:opacity bind:bgConfig bind:surface bind:activeTextStyle enableSurfaceModes={true} enableToolSettings={true} {canUndo} {canRedo} {selectedColor} on:action={onAction} on:toolsettings={updateToolSettings} />

    <div class:transparent={surface === 'transparent'} class:light={surface === 'light'} class="canvas-area" style={`--canvas-color:${canvasBackground}`} role="application" aria-label="Canvas drawing surface" onpointerdown={() => (hasCanvasContent = true)}>
        {#if browserHarness}
            <div class:visible={bgConfig.type !== 'none'} class="mock-grid" style={`--grid-size:${bgConfig.spacing}px`}></div>
            {#if hasCanvasContent}<canvas class="mock-canvas" bind:this={mockCanvas}></canvas>{/if}
        {:else}
            <Canvas bind:this={canvasComponent} bind:tool bind:color bind:size bind:opacity bind:selectedColor bind:textFontSize bind:bgConfig bind:activeTextStyle {transparentBackground} {canvasBackground} onEngineReady={handleEngineReady} on:historychange={(event) => { canUndo = event.detail.canUndo; canRedo = event.detail.canRedo; }} />
        {/if}
        {#if !hasCanvasContent}
            <div class="empty-state">
                <div class="empty-card"><h2>Canvas notes</h2><p>Freehand ideas, tables, and quick diagrams live here.</p></div>
            </div>
        {/if}
    </div>
</div>

<style>
    .canvas-view { flex: 1; min-width: 0; width: 100%; height: 100%; display: flex; flex-direction: column; overflow: hidden; background: #0d0d0f; font-family: 'Atkinson Hyperlegible Mono', monospace; }
    .canvas-breadcrumb-bar { position: relative; height: 40px; padding: 0 16px; display: flex; align-items: center; gap: 5px; flex-shrink: 0; border-bottom: 1px solid var(--sushi-border); background: var(--sushi-panel); color: #52525b; font-size: 11.5px; }
    .breadcrumb-separator { color: #3a3a40; font-size: 12px; }
    .canvas-name { min-width: 0; padding: 2px 5px; display: flex; align-items: center; gap: 3px; border: 0; border-radius: 4px; color: #a1a1aa; background: transparent; cursor: pointer; }
    .canvas-name:hover { background: rgba(255,255,255,0.04); color: #d4d4d8; }.canvas-name.active { color: var(--sushi-accent); }.canvas-name strong { overflow: hidden; font-size: 11.5px; font-weight: 500; text-overflow: ellipsis; white-space: nowrap; }
    .recent-menu { position: absolute; top: 34px; left: 118px; z-index: 15000; width: 244px; padding: 8px 0; overflow: hidden; border: 1px solid rgba(255,255,255,0.1); border-radius: 8px; background: #1c1c1f; box-shadow: 0 16px 48px rgba(0,0,0,0.65); }
    .menu-label { padding: 5px 12px 8px; color: #52525b; font-size: 10px; text-transform: uppercase; letter-spacing: 0.08em; }.recent-row { width: 100%; padding: 7px 12px; display: flex; flex-direction: column; gap: 2px; border: 0; color: #d4d4d8; background: transparent; cursor: pointer; text-align: left; }.recent-row:hover { background: rgba(255,255,255,0.05); }.recent-row span { font-size: 12px; }.recent-row small, .recent-empty { color: #52525b; font-size: 10.5px; }.recent-empty { padding: 10px 12px 12px; }.menu-rule { height: 1px; margin: 5px 12px; background: rgba(255,255,255,0.07); }.new-canvas { width: 100%; padding: 7px 12px; display: flex; align-items: center; gap: 6px; border: 0; color: var(--sushi-accent); background: transparent; cursor: pointer; font-size: 12px; }.new-canvas:hover { background: rgba(249,115,22,0.07); }
    .canvas-area { position: relative; flex: 1; min-height: 0; overflow: hidden; background-color: var(--canvas-color); }.canvas-area.transparent { background-color: #0d0d0f; background-image: linear-gradient(45deg,#1c1c1f 25%,transparent 25%),linear-gradient(-45deg,#1c1c1f 25%,transparent 25%),linear-gradient(45deg,transparent 75%,#1c1c1f 75%),linear-gradient(-45deg,transparent 75%,#1c1c1f 75%); background-size: 16px 16px; background-position: 0 0,0 8px,8px -8px,-8px 0; }
    .mock-grid { position: absolute; inset: 0; opacity: 0; background-image: linear-gradient(rgba(255,255,255,0.045) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,0.045) 1px,transparent 1px); background-size: var(--grid-size) var(--grid-size); }.canvas-area.light .mock-grid { background-image: linear-gradient(rgba(0,0,0,0.07) 1px,transparent 1px),linear-gradient(90deg,rgba(0,0,0,0.07) 1px,transparent 1px); }.mock-grid.visible { opacity: 1; }.mock-canvas { position: absolute; inset: 0; width: 100%; height: 100%; }
    .empty-state { position: absolute; inset: 0; z-index: 5; display: grid; place-items: center; pointer-events: none; }.empty-card { max-width: 340px; padding: 28px 36px; border: 1px solid rgba(255,255,255,0.08); border-radius: 8px; background: rgba(22,22,24,0.93); }.canvas-area.light .empty-card { border-color: rgba(0,0,0,0.09); background: rgba(255,255,255,0.9); }.empty-card h2 { margin: 0 0 8px; color: #f5f5f5; font-size: 16px; line-height: 1.4; }.canvas-area.light .empty-card h2 { color: #111827; }.empty-card p { margin: 0; color: #71717a; font-size: 13px; line-height: 1.7; }.canvas-area.light .empty-card p { color: #6b7280; }
    @media (max-width: 520px) { .recent-menu { left: 12px; width: min(244px, calc(100vw - 72px)); } }
</style>
