<script lang="ts">
  import { createEventDispatcher, onDestroy, onMount } from 'svelte';
  import { Bold, Eraser, Grid3X3, Highlighter, Italic, Moon, MousePointer2, Move, PaintBucket, Pen, Redo2, Sun, TextCursor, Type, Undo2 } from 'lucide-svelte';
  import type { BackgroundConfig, Tool } from './types';
  import { DEFAULTS } from './config';

  type CanvasSurface = 'dark' | 'light' | 'transparent';
  export let tool: Tool = 'pen';
  export let color: string = DEFAULTS.COLOR;
  export let size: number = DEFAULTS.STROKE_SIZE;
  export let opacity: number = 1;
  export let canUndo = false;
  export let canRedo = false;
  export let selectedColor: string | null = null;
  export let activeTextStyle: any = { fontFamily: DEFAULTS.FONT_FAMILY, fontSize: DEFAULTS.FONT_SIZE, fontWeight: DEFAULTS.FONT_WEIGHT, fontStyle: DEFAULTS.FONT_STYLE, color: DEFAULTS.COLOR };
  export let bgConfig: BackgroundConfig;
  export let surface: CanvasSurface = 'dark';
  export let disableBackgrounds = false;
  export let enableSurfaceModes = false;
  export let enableToolSettings = false;

  type DrawTool = 'pen' | 'highlighter' | 'marker';
  type ToolSetting = { thinning: number; opacity: number; streamline: number };
  const dispatch = createEventDispatcher<{
    action: string;
    toolsettings: { tool: DrawTool; thinning: number; streamline_factor: number };
  }>();
  const drawTools: { id: Tool; icon: any; label: string }[] = [
    { id: 'pen', icon: Pen, label: 'Pen' },
    { id: 'highlighter', icon: Highlighter, label: 'Highlighter' },
    { id: 'marker', icon: PaintBucket, label: 'Marker' },
  ];
  const navigationTools: { id: Tool; icon: any; label: string }[] = [
    { id: 'cursor', icon: Move, label: 'Pan' },
    { id: 'select', icon: MousePointer2, label: 'Select' },
  ];
  const textTools: { id: Tool; icon: any; label: string }[] = [
    { id: 'text', icon: Type, label: 'Text' },
    { id: 'text_select', icon: TextCursor, label: 'Text select' },
    { id: 'text_highlight', icon: Highlighter, label: 'Text highlight' },
  ];
  const colors = ['#f5f5f4', '#fbbf24', '#f87171', '#60a5fa', '#4ade80', '#c084fc', '#6b7280', '#111827'];
  const strokeSizes = [2, 4, 6, 8, 12];
  let toolSettings: Record<DrawTool, ToolSetting> = {
    pen: { thinning: 70, opacity: 100, streamline: 30 },
    highlighter: { thinning: 10, opacity: 50, streamline: 50 },
    marker: { thinning: 40, opacity: 75, streamline: 20 },
  };
  const bgPatterns: { id: BackgroundConfig['type']; label: string }[] = [
    { id: 'none', label: 'Blank' }, { id: 'dots', label: 'Dots' }, { id: 'grid', label: 'Grid' }, { id: 'lines', label: 'Lines' }, { id: 'ruled', label: 'Ruled' },
  ];

  let root: HTMLElement;
  let openMenu: 'none' | 'settings' | 'background' = 'none';
  let settingsLeft = 10;
  let holdTimer: ReturnType<typeof setTimeout> | null = null;
  let heldTool: Tool | null = null;
  let hexInput: string = color;

  $: displayColor = selectedColor && selectedColor !== 'mixed' ? selectedColor : color;
  $: if (/^#[0-9a-fA-F]{6}$/.test(color)) hexInput = color;
  $: isDrawingTool = ['pen', 'highlighter', 'marker', 'eraser'].includes(tool);

  onMount(() => {
    const closeOnOutsidePointer = (event: PointerEvent) => {
      if (openMenu !== 'none' && root && !root.contains(event.target as Node)) openMenu = 'none';
    };
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') openMenu = 'none'; };
    document.addEventListener('pointerdown', closeOnOutsidePointer);
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('pointerdown', closeOnOutsidePointer);
      document.removeEventListener('keydown', closeOnEscape);
    };
  });
  onDestroy(cancelHold);

  function cancelHold() {
    if (holdTimer) clearTimeout(holdTimer);
    holdTimer = null;
    heldTool = null;
  }
  function chooseTool(nextTool: Tool) {
    tool = nextTool;
    if (nextTool === 'pen' || nextTool === 'highlighter' || nextTool === 'marker') {
      opacity = toolSettings[nextTool].opacity / 100;
    }
    openMenu = 'none';
  }
  function startToolPress(nextTool: Tool, event: PointerEvent) {
    if (!enableToolSettings) return;
    if (!drawTools.some((item) => item.id === nextTool)) return;
    cancelHold();
    heldTool = nextTool;
    const rect = (event.currentTarget as HTMLElement).getBoundingClientRect();
    holdTimer = setTimeout(() => {
      tool = nextTool;
      opacity = toolSettings[nextTool as DrawTool].opacity / 100;
      settingsLeft = Math.max(10, Math.min(window.innerWidth - 230, rect.left - 92));
      openMenu = 'settings';
      holdTimer = null;
    }, 480);
  }
  function finishToolPress(nextTool: Tool) {
    if (holdTimer && heldTool === nextTool) { cancelHold(); chooseTool(nextTool); }
  }
  function onPresetClick(nextColor: string) {
    if (selectedColor !== null) dispatch('action', `color:commit:${nextColor}`);
    else color = nextColor;
    hexInput = nextColor;
  }
  function commitHex() {
    if (!/^#[0-9a-fA-F]{6}$/.test(hexInput)) { hexInput = color; return; }
    onPresetClick(hexInput);
  }
  function setBackgroundPattern(type: BackgroundConfig['type']) { bgConfig = { ...bgConfig, type }; openMenu = 'none'; }
  function setSurface(nextSurface: CanvasSurface) { surface = nextSurface; openMenu = 'none'; }
  function updateToolSetting(key: keyof ToolSetting, value: number) {
    if (tool !== 'pen' && tool !== 'highlighter' && tool !== 'marker') return;
    toolSettings = { ...toolSettings, [tool]: { ...toolSettings[tool], [key]: value } };
    if (key === 'opacity') opacity = value / 100;
    dispatch('toolsettings', {
      tool,
      thinning: toolSettings[tool].thinning / 100,
      streamline_factor: toolSettings[tool].streamline / 100,
    });
  }
</script>

<div class="canvas-toolbar" bind:this={root} data-canvas-toolbar>
  <div class="toolbar-scroll">
    <div class="tool-cluster" aria-label="Drawing tools">
      {#each drawTools as item}
        <button class:active={tool === item.id} class="tool-btn draw-tool" title={enableToolSettings ? `${item.label} - hold for settings` : item.label} aria-label={item.label} onclick={() => !enableToolSettings && chooseTool(item.id)} onpointerdown={(event) => startToolPress(item.id, event)} onpointerup={() => finishToolPress(item.id)} onpointercancel={cancelHold} onpointerleave={cancelHold}>
          <svelte:component this={item.icon} size={14} strokeWidth={tool === item.id ? 2.1 : 1.75} />{#if enableToolSettings}<span class="settings-dot"></span>{/if}
        </button>
      {/each}
    </div>
    <div class="divider"></div>
    <div class="tool-cluster"><button class:active={tool === 'eraser'} class="tool-btn" title="Eraser" aria-label="Eraser" onclick={() => chooseTool('eraser')}><Eraser size={14} strokeWidth={tool === 'eraser' ? 2.1 : 1.75} /></button></div>
    <div class="divider"></div>
    <div class="tool-cluster" aria-label="Selection tools">
      {#each navigationTools as item}<button class:active={tool === item.id} class="tool-btn" title={item.label} aria-label={item.label} onclick={() => chooseTool(item.id)}><svelte:component this={item.icon} size={14} strokeWidth={tool === item.id ? 2.1 : 1.75} /></button>{/each}
    </div>
    <div class="divider"></div>
    <div class="tool-cluster" aria-label="Text tools">
      {#each textTools as item}<button class:active={tool === item.id} class="tool-btn" title={item.label} aria-label={item.label} onclick={() => chooseTool(item.id)}><svelte:component this={item.icon} size={14} strokeWidth={tool === item.id ? 2.1 : 1.75} /></button>{/each}
    </div>
    <div class="divider"></div>
    <div class="tool-cluster" aria-label="History">
      <button class="tool-btn" disabled={!canUndo} title="Undo" aria-label="Undo" onclick={() => dispatch('action', 'undo')}><Undo2 size={14} /></button>
      <button class="tool-btn" disabled={!canRedo} title="Redo" aria-label="Redo" onclick={() => dispatch('action', 'redo')}><Redo2 size={14} /></button>
    </div>
    <div class="toolbar-spacer"></div>
    <div class="color-strip" aria-label="Stroke color">
      {#each colors as swatch}<button class:active={displayColor === swatch} class="color-swatch" style={`--swatch-color:${swatch}`} title={swatch} aria-label={`Use ${swatch}`} onclick={() => onPresetClick(swatch)}></button>{/each}
      <label class="hex-chip" title="Stroke color"><span class="hex-preview" style={`--swatch-color:${displayColor}`}></span><input bind:value={hexInput} onblur={commitHex} onkeydown={(event) => event.key === 'Enter' && commitHex()} aria-label="Stroke color hex" spellcheck="false" /></label>
    </div>
    {#if isDrawingTool}
      <div class="size-strip" aria-label="Stroke size">
        {#each strokeSizes as strokeSize}<button class:active={size === strokeSize} class="size-dot" title={`${strokeSize}px`} aria-label={`${strokeSize} pixel stroke`} onclick={() => (size = strokeSize)}><span style={`width:${Math.max(3, strokeSize)}px;height:${Math.max(3, strokeSize)}px;background:${displayColor}`}></span></button>{/each}
      </div>
    {:else if tool === 'text'}
      <div class="text-controls">
        <select bind:value={activeTextStyle.fontFamily} title="Font family" aria-label="Font family"><option value="system-ui">System</option><option value="serif">Serif</option><option value="monospace">Monospace</option></select>
        <button class:active={activeTextStyle.fontWeight === 700} class="tool-btn compact" title="Bold" onclick={() => dispatch('action', `textstyle:{"font_weight":${activeTextStyle.fontWeight === 700 ? 400 : 700}}`)}><Bold size={13} /></button>
        <button class:active={activeTextStyle.fontStyle === 'italic'} class="tool-btn compact" title="Italic" onclick={() => dispatch('action', `textstyle:{"font_style":"${activeTextStyle.fontStyle === 'italic' ? 'normal' : 'italic'}"}`)}><Italic size={13} /></button>
      </div>
    {/if}
    {#if !disableBackgrounds}
      <div class="divider"></div>
      <div class="tool-cluster"><button class:active={openMenu === 'background' || (!enableSurfaceModes && bgConfig.type !== 'none')} class="tool-btn" title="Canvas background" aria-label="Canvas background" onclick={() => (openMenu = openMenu === 'background' ? 'none' : 'background')}>{#if !enableSurfaceModes}<Grid3X3 size={14} />{:else if surface === 'light'}<Sun size={14} />{:else if surface === 'dark'}<Moon size={14} />{:else}<Grid3X3 size={14} />{/if}</button></div>
    {/if}
  </div>

  {#if openMenu === 'settings'}
    <div class="popover settings-popover" style={`left:${settingsLeft}px`} data-canvas-tool-settings>
      <div class="popover-title">{tool} settings</div>
      {#if tool === 'pen' || tool === 'highlighter' || tool === 'marker'}
        <label class="range-row"><span>Thinning</span><output>{toolSettings[tool].thinning}%</output><input type="range" min="0" max="100" value={toolSettings[tool].thinning} oninput={(event) => updateToolSetting('thinning', Number(event.currentTarget.value))} /></label>
        <label class="range-row"><span>Opacity</span><output>{toolSettings[tool].opacity}%</output><input type="range" min="10" max="100" value={toolSettings[tool].opacity} oninput={(event) => updateToolSetting('opacity', Number(event.currentTarget.value))} /></label>
        <label class="range-row"><span>Streamline</span><output>{toolSettings[tool].streamline}%</output><input type="range" min="0" max="100" value={toolSettings[tool].streamline} oninput={(event) => updateToolSetting('streamline', Number(event.currentTarget.value))} /></label>
      {/if}
    </div>
  {/if}
  {#if openMenu === 'background'}
    <div class="popover background-popover" data-canvas-background-menu>
      <div class="popover-title">Canvas background</div>
      {#if enableSurfaceModes}
        {#each [{ id: 'dark', label: 'Dark', icon: Moon }, { id: 'light', label: 'Light', icon: Sun }, { id: 'transparent', label: 'Transparent', icon: Grid3X3 }] as option}
          <button class:active={surface === option.id} class="menu-row" onclick={() => setSurface(option.id as CanvasSurface)}><svelte:component this={option.icon} size={14} /><span>{option.label}</span>{#if surface === option.id}<i></i>{/if}</button>
        {/each}
        <div class="menu-rule"></div><div class="popover-title pattern-title">Pattern</div>
      {/if}
      {#each bgPatterns as pattern}<button class:active={bgConfig.type === pattern.id} class="menu-row" onclick={() => setBackgroundPattern(pattern.id)}><Grid3X3 size={14} /><span>{pattern.label}</span>{#if bgConfig.type === pattern.id}<i></i>{/if}</button>{/each}
      {#if bgConfig.type !== 'none'}<label class="range-row menu-range"><span>Spacing</span><output>{bgConfig.spacing}px</output><input type="range" min="10" max="100" bind:value={bgConfig.spacing} /></label>{/if}
    </div>
  {/if}
</div>

<style>
  .canvas-toolbar { position: relative; height: 44px; min-height: 44px; border-bottom: 1px solid var(--sushi-border); background: var(--sushi-panel); z-index: 100; }
  .toolbar-scroll { height: 100%; display: flex; align-items: center; gap: 2px; padding: 0 10px; overflow-x: auto; overflow-y: hidden; scrollbar-width: none; }
  .toolbar-scroll::-webkit-scrollbar { display: none; }
  .tool-cluster, .color-strip, .size-strip, .text-controls { display: flex; align-items: center; flex-shrink: 0; }
  .tool-cluster { gap: 1px; }.toolbar-spacer { flex: 1 1 12px; min-width: 8px; }.divider { width: 1px; height: 18px; margin: 0 5px; background: rgba(255,255,255,0.08); flex-shrink: 0; }
  button, input, select { font: inherit; }
  .tool-btn { position: relative; width: 30px; height: 30px; padding: 0; display: grid; place-items: center; border: 0; border-radius: 6px; color: #71717a; background: transparent; cursor: pointer; flex-shrink: 0; transition: background 120ms ease, color 120ms ease; }
  .tool-btn:hover:not(:disabled) { color: #a1a1aa; background: rgba(255,255,255,0.06); }.tool-btn.active { color: var(--sushi-accent); background: rgba(249,115,22,0.16); }.tool-btn:disabled { color: #3a3a40; cursor: default; opacity: 0.38; }.tool-btn.compact { width: 24px; height: 24px; border-radius: 4px; }
  .settings-dot { position: absolute; right: 3px; bottom: 3px; width: 3px; height: 3px; border-radius: 50%; background: rgba(255,255,255,0.2); }.draw-tool.active .settings-dot { background: var(--sushi-accent); }
  .color-strip { gap: 3px; }.color-swatch { width: 14px; height: 14px; padding: 0; border: 1.5px solid rgba(255,255,255,0.13); border-radius: 50%; background: var(--swatch-color); cursor: pointer; transition: transform 110ms ease, border-color 110ms ease; }.color-swatch:hover { transform: scale(1.15); }.color-swatch.active { width: 17px; height: 17px; border: 2px solid rgba(255,255,255,0.75); }
  .hex-chip { height: 24px; margin-left: 3px; padding: 0 7px; display: flex; align-items: center; gap: 5px; border: 1px solid rgba(255,255,255,0.1); border-radius: 10px; background: #1a1a1d; }.hex-preview { width: 8px; height: 8px; border: 1px solid rgba(255,255,255,0.12); border-radius: 50%; background: var(--swatch-color); }.hex-chip input { width: 54px; padding: 0; border: 0; outline: 0; color: #a1a1aa; background: transparent; font-size: 10.5px; }
  .size-strip { gap: 1px; margin-left: 4px; }.size-dot { width: 20px; height: 24px; padding: 0; display: grid; place-items: center; border: 0; border-radius: 5px; background: transparent; cursor: pointer; opacity: 0.42; }.size-dot:hover { background: rgba(255,255,255,0.05); opacity: 0.8; }.size-dot.active { background: rgba(255,255,255,0.06); opacity: 1; box-shadow: inset 0 0 0 1px rgba(255,255,255,0.12); }.size-dot span { display: block; max-width: 12px; max-height: 12px; border-radius: 50%; }
  .text-controls { gap: 3px; }.text-controls select { height: 24px; border: 1px solid rgba(255,255,255,0.1); border-radius: 4px; outline: 0; color: #a1a1aa; background: #1a1a1d; font-size: 11px; }
  .popover { position: fixed; top: 90px; z-index: 14000; border: 1px solid rgba(255,255,255,0.1); border-radius: 8px; background: #1c1c1f; box-shadow: 0 16px 48px rgba(0,0,0,0.65); color: #a1a1aa; }.settings-popover { width: 220px; padding: 13px 15px 10px; }.background-popover { right: 10px; width: 190px; padding: 8px 0; }
  .popover-title { padding: 0 0 9px; color: #52525b; font-size: 10px; text-transform: uppercase; letter-spacing: 0.08em; }.background-popover .popover-title { padding: 4px 12px 8px; }.range-row { display: grid; grid-template-columns: 1fr auto; align-items: center; gap: 6px; margin-bottom: 10px; color: #71717a; font-size: 11px; }.range-row output { color: var(--sushi-accent); }.range-row input { grid-column: 1 / -1; width: 100%; accent-color: var(--sushi-accent); }
  .menu-row { width: 100%; min-height: 30px; padding: 0 12px; display: grid; grid-template-columns: 18px 1fr 8px; align-items: center; gap: 7px; border: 0; color: #a1a1aa; background: transparent; cursor: pointer; text-align: left; font-size: 12px; }.menu-row:hover { background: rgba(255,255,255,0.05); color: #d4d4d8; }.menu-row.active { color: var(--sushi-accent); }.menu-row i { width: 5px; height: 5px; border-radius: 50%; background: var(--sushi-accent); }.menu-rule { height: 1px; margin: 5px 12px; background: rgba(255,255,255,0.07); }.pattern-title { padding-top: 6px !important; }.menu-range { margin: 7px 12px 2px; }
  @media (max-width: 900px) { .toolbar-spacer { flex: 0 0 4px; } }
</style>
