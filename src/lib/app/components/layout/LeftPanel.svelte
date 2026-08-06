<script lang="ts">
  /**
   * LeftPanel.svelte
   * ================
   * File explorer sidebar: header with New Note/Folder/Search buttons,
   * the FileTreeNode tree, right-click context menu, resizable width,
   * and mouse-based file drag-and-drop handling.
   */
  import { Plus, FolderPlus, Search, PanelLeftClose } from "lucide-svelte";
  import {
    leftPanelWidth,
    isLeftPanelOpen,
    isSearchOpen,
    isMobileMode,
  } from "$lib/app/state/layoutStore";
  import { fade, fly } from 'svelte/transition';
  import { createAndOpenNote } from "$lib/features/notes/notesStore";
  import { refreshTree, selectedDirPath } from "$lib/features/file-tree/fileTreeStore";
  import {
    moveItem,
    moveNoteById,
    createDirectoryIn,
  } from "$lib/ipc/clients/apiClient";
  import { addToast } from "$lib/shared/state/toastStore";
  import { canvasInvoke } from "$lib/ipc/clients/canvasApi";
  import {
    dragItem,
    dragPosition,
    dragOverDir,
    updateDragPosition,
    endDrag,
  } from "$lib/features/file-tree/dragStore";
  import FileTreeNode from "$lib/features/file-tree/FileTreeNode.svelte";
  import ContextMenu from "$lib/shared/components/ContextMenu.svelte";
  import { listen } from "@tauri-apps/api/event";
  import { onMount } from "svelte";

  let { browserHarness = false } = $props<{ browserHarness?: boolean }>();

  // Right-click context menu state
  let panelContextMenu = $state<{ x: number; y: number } | null>(null);

  function handlePanelContextMenu(e: MouseEvent) {
    e.preventDefault();
    panelContextMenu = { x: e.clientX, y: e.clientY };
  }

  let isDragging = false;

  function startDrag() {
    isDragging = true;
    document.body.style.cursor = "col-resize";
    document.body.style.userSelect = "none";
  }

  function stopDrag() {
    isDragging = false;
    document.body.style.cursor = "";
    document.body.style.userSelect = "";
  }

  function handleDrag(event: MouseEvent) {
    if (isDragging) {
      const newWidth = Math.max(208, Math.min(420, event.clientX - 48));
      $leftPanelWidth = newWidth;
    }
    // Always call — handles both pending (threshold check) and active drag
    updateDragPosition(event);
  }

  function handleNewNote() {
    createAndOpenNote("Untitled Note", $selectedDirPath);
  }

  async function handleNewCanvas() {
    const dir = $selectedDirPath ?? "";
    try {
      await canvasInvoke("create_canvas_file_cmd", {
        title: "Untitled Canvas",
        directory: dir,
      });
    } catch (error) {
      console.error("Failed to create canvas:", error);
      addToast("error", "Failed to create canvas");
    }
  }

  async function handleNewFolder() {
    const folderName = prompt("Folder name:");
    if (!folderName || !folderName.trim()) return;

    const parentPath = $selectedDirPath ?? "";
    try {
      const result = await createDirectoryIn(parentPath, folderName.trim());
      if (result.success) {
        refreshTree();
        addToast("success", `Created folder "${folderName.trim()}"`);
      } else {
        addToast("error", result.message || "Failed to create folder");
      }
    } catch (error) {
      console.error("Failed to create folder:", error);
      addToast("error", "Failed to create folder");
    }
  }

  // Mouse-based drag-and-drop: handle drop on mouseup
  async function handleMouseUp() {
    // ALWAYS read state then clear — must clear hold timer even for quick clicks
    const item = $dragItem;
    const targetDir = $dragOverDir;
    endDrag(); // clears timer, cursor, and all drag state

    if (!item) return; // Quick click — no drag was active

    if (!targetDir) return; // Dropped outside any directory

    // Resolve the actual path for the target directory
    const destDir = targetDir === "__root__" ? "" : targetDir;

    try {
      let result;
      if (item.type === "note") {
        result = await moveNoteById(item.id, destDir);
      } else {
        if (item.id === destDir) return;
        result = await moveItem(item.id, destDir);
      }

      if (result.success) {
        refreshTree();
        addToast("success", "Moved successfully");
      } else {
        addToast("error", result.message || "Move failed");
      }
    } catch (error) {
      console.error("Drop failed:", error);
      addToast("error", "Move failed");
    }
  }

  // Listen for tree-changed events from backend
  onMount(() => {
    if (browserHarness) return;

    const unlisten = listen<{
      changed_path: string;
      event_type: string;
    }>("tree-changed", (event) => {
      console.log("Tree changed event received:", event.payload);
      refreshTree();
    });

    return () => {
      unlisten.then((fn) => fn());
    };
  });
</script>

<svelte:window
  onmousemove={handleDrag}
  onmouseup={(e) => {
    stopDrag();
    handleMouseUp();
  }}
/>

{#if $isLeftPanelOpen}
  {#if $isMobileMode}
    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div class="fixed inset-y-0 right-0 left-12 bg-black/40 z-40" onclick={() => $isLeftPanelOpen = false} transition:fade={{ duration: 200 }}></div>
  {/if}
  <div
    data-ui="left-panel"
    class="left-panel h-screen border-r flex flex-col flex-shrink-0 {$isMobileMode ? 'fixed left-12 top-0 z-[60] shadow-2xl' : 'relative z-[60]'}"
    style="width: {$leftPanelWidth}px; background: var(--sushi-panel); border-color: var(--sushi-border);"
    transition:fly={{ x: -200, duration: 250, opacity: 1 }}
  >
    <!-- Drag Handle -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
    <div
      class="absolute top-0 right-0 w-1 h-full cursor-col-resize transition-colors z-50"
      style="background: transparent;"
      onmousedown={startDrag}
      role="separator"
      aria-orientation="vertical"
      tabindex="0"
    ></div>

    <!-- Header -->
    <div
      class="h-11 px-3 flex items-center justify-between relative"
    >
      <span class="text-[10.5px] font-semibold uppercase tracking-[0.08em] select-none" style="color: var(--sushi-muted);">Vault</span>

      <div class="flex gap-1">
        <button
          class="panel-icon-btn"
          title="New Note{$selectedDirPath ? ' (in selected folder)' : ''}"
          onclick={handleNewNote}
        >
          <Plus size={13} />
        </button>
        <button
          class="panel-icon-btn"
          title="New Folder{$selectedDirPath ? ' (in selected folder)' : ''}"
          onclick={handleNewFolder}
        >
          <FolderPlus size={13} />
        </button>
        <button
          class="panel-icon-btn"
          title="Close sidebar"
          onclick={() => ($isLeftPanelOpen = false)}
        >
          <PanelLeftClose size={13} />
        </button>
      </div>
    </div>

    <div class="px-2.5 pb-2">
      <button class="search-trigger" onclick={() => ($isSearchOpen = true)}>
        <Search size={11} />
        <span>Search notes...</span>
      </button>
    </div>

    <div class="mx-2.5 h-px flex-shrink-0" style="background: var(--sushi-border);"></div>

    <!-- File Tree -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div
      class="flex-grow overflow-y-auto px-2 py-1.5"
      oncontextmenu={handlePanelContextMenu}
    >
      <FileTreeNode
        path={null}
        name="Vault"
        isRoot={true}
        {browserHarness}
      />
    </div>

    <div class="border-t px-2 py-1.5" style="border-color: var(--sushi-border);">
      <button class="new-note-footer" onclick={handleNewNote}>
        <Plus size={12} />
        <span>New note</span>
      </button>
    </div>
  </div>
{/if}

<!-- Panel right-click context menu -->
{#if panelContextMenu}
  <ContextMenu
    x={panelContextMenu.x}
    y={panelContextMenu.y}
    items={[
      {
        label: "New Note",
        icon: "📄",
        action: () => handleNewNote(),
      },
      {
        label: "New Canvas",
        icon: "🎨",
        action: () => handleNewCanvas(),
      },
      {
        label: "New Folder",
        icon: "📁",
        action: () => handleNewFolder(),
      },
    ]}
    onclose={() => (panelContextMenu = null)}
  />
{/if}

<!-- Drag overlay (follows cursor while dragging) -->
{#if $dragItem}
  <div
    class="fixed pointer-events-none z-[9999] px-3 py-1.5 rounded-md text-xs font-medium shadow-lg"
    style="left: {$dragPosition.x + 12}px; top: {$dragPosition.y -
      8}px; background: rgba(249,115,22,0.9); color: white;"
  >
    {$dragItem.name}
  </div>
{/if}

<style>
  .left-panel {
    font-family: var(--sushi-font-ui);
  }

  .panel-icon-btn {
    width: 26px;
    height: 26px;
    border-radius: 6px;
    border: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    color: var(--sushi-muted);
    background: transparent;
    cursor: pointer;
    transition: background 120ms ease, color 120ms ease;
  }

  .panel-icon-btn:hover {
    background: var(--sushi-surface-strong);
    color: #71717a;
  }

  .search-trigger,
  .new-note-footer {
    width: 100%;
    border: 0;
    border-radius: 6px;
    display: flex;
    align-items: center;
    gap: 7px;
    color: var(--sushi-muted);
    background: rgba(255, 255, 255, 0.04);
    cursor: pointer;
    transition: background 150ms ease, color 150ms ease, border-color 150ms ease;
  }

  .search-trigger {
    height: 28px;
    padding: 0 9px;
    border: 1px solid rgba(255, 255, 255, 0.05);
    font-size: 12px;
  }

  .new-note-footer {
    height: 28px;
    padding: 0 9px;
    background: transparent;
    font-size: 12px;
    font-weight: 450;
  }

  .search-trigger:hover,
  .new-note-footer:hover {
    background: var(--sushi-surface-strong);
    color: #a1a1aa;
  }
</style>
