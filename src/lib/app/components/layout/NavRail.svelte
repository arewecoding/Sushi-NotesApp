<script lang="ts">
  /**
   * NavRail.svelte
   * ==============
   * Narrow left-edge navigation rail with icons for Notes, Daily Board,
   * Calendar, Graph View, and Settings. Currently only Notes is
   * functional; the others are placeholder buttons for future features.
   */
  import {
    FileText,
    Pencil,
    Calendar,
    Network,
    Settings,
    LayoutGrid,
  } from "lucide-svelte";
  import { activeMainTab, isLeftPanelOpen } from "$lib/app/state/layoutStore";
  import { openSettings } from "$lib/features/settings/settingsStore";

  function toggleExplorer() {
    $isLeftPanelOpen = !$isLeftPanelOpen;
  }
</script>

<div
  class="h-screen w-12 border-r flex flex-col items-center py-2.5"
  style="background: var(--sushi-panel); border-color: var(--sushi-border);"
>
  <!-- Logo / Home Button -->
  <div class="mb-4">
    <button
      class="w-[38px] h-[38px] rounded-[10px] flex items-center justify-center transition-colors duration-150 group cursor-pointer border-0"
      style="background: rgba(249, 115, 22, 0.12);"
      onclick={toggleExplorer}
      title="Toggle sidebar"
    >
      <img
        src="/logo2.png"
        alt="Sushi"
        class="w-7 h-7 object-contain group-hover:scale-105 transition-transform duration-150"
      />
    </button>
  </div>

  <!-- Nav Items -->
  <div class="flex flex-col gap-0.5 flex-1 items-center">
    <button
      class="nav-btn {$activeMainTab === 'notes' ? 'active' : ''}"
      title="Notes"
      onclick={() => { $activeMainTab = 'notes'; if (!$isLeftPanelOpen) $isLeftPanelOpen = true; }}
    >
      {#if $activeMainTab === 'notes'}<span class="active-bar"></span>{/if}
      <FileText size={15} />
    </button>
    
    <button
      class="nav-btn {$activeMainTab === 'canvas' ? 'active' : ''}"
      title="Canvas"
      onclick={() => ($activeMainTab = 'canvas')}
    >
      {#if $activeMainTab === 'canvas'}<span class="active-bar"></span>{/if}
      <Pencil size={15} />
    </button>

    <button class="nav-btn" title="Daily Board">
      <LayoutGrid size={15} />
    </button>

    <button class="nav-btn" title="Calendar">
      <Calendar size={15} />
    </button>

    <button class="nav-btn" title="Graph View">
      <Network size={15} />
    </button>
  </div>

  <button
    class="nav-btn"
    title="Settings"
    onclick={openSettings}
  >
    <Settings size={15} />
  </button>
</div>

<style>
  .nav-btn {
    position: relative;
    width: 34px;
    height: 34px;
    border: 0;
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
    color: var(--sushi-muted);
    background: transparent;
    cursor: pointer;
    transition: background 150ms ease, color 150ms ease;
  }

  .nav-btn:hover {
    background: rgba(255, 255, 255, 0.05);
    color: #71717a;
  }

  .nav-btn.active {
    color: var(--sushi-accent);
    background: var(--sushi-accent-soft);
  }

  .active-bar {
    position: absolute;
    left: 0;
    top: 9px;
    bottom: 9px;
    width: 2px;
    border-radius: 0 2px 2px 0;
    background: var(--sushi-accent);
  }
</style>
