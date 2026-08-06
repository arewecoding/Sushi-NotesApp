<script lang="ts">
  import NavRail from "$lib/app/components/layout/NavRail.svelte";
  import LeftPanel from "$lib/app/components/layout/LeftPanel.svelte";
  import RightPanel from "$lib/app/components/layout/RightPanel.svelte";
  import SearchModal from "$lib/features/search/SearchModal.svelte";
  import SettingsModal from "$lib/features/settings/SettingsModal.svelte";
  import Toast from "$lib/shared/components/Toast.svelte";
  import SplashScreen from "$lib/app/components/SplashScreen.svelte";
  import CanvasView from "$lib/app/components/layout/CanvasView.svelte";
  import { setupNoteEventListeners } from "$lib/features/notes/notesStore";
  import { activeMainTab, viewportWidth } from "$lib/app/state/layoutStore";
  import { initGlobalErrorHandler } from "$lib/canvas/errorForwarding";
  import { getCurrentWindow } from "@tauri-apps/api/window";
  import { invoke } from "@tauri-apps/api/core";
  import { allFlushesComplete } from "$lib/app/state/flushRegistry";
  import { onMount } from "svelte";
  import { initDiagnosticsPiping } from "$lib/ipc/clients/diagnostics";
  import { initFeatureFlags } from "$lib/app/state/featureFlagStore";
  import { page } from "$app/stores";
  import "@fontsource/atkinson-hyperlegible-mono/latin-400.css";
  import "@fontsource/atkinson-hyperlegible-mono/latin-400-italic.css";
  import "@fontsource/atkinson-hyperlegible-mono/latin-700.css";
  import "@fontsource/atkinson-hyperlegible-mono/latin-700-italic.css";
  import "../app.css";

  // Bootstrap custom diagnostics
  initDiagnosticsPiping();

  let { children } = $props();

  let appReady = $state(false);
  let innerW = $state(1024);
  $effect(() => { viewportWidth.set(innerW); });

  onMount(() => {
    document.getElementById("pre-splash")?.remove();

    const hasTauriRuntime = !!(window as any).__TAURI_INTERNALS__;
    if (!hasTauriRuntime) {
      appReady = true;
    }

    const cleanupNoteListeners = hasTauriRuntime ? setupNoteEventListeners() : () => {};
    initGlobalErrorHandler();
    if (hasTauriRuntime) {
      initFeatureFlags();
    }

    // ── Flush canvas blocks on app close ──────────────────────────────────
    const unlistenClose = hasTauriRuntime
      ? getCurrentWindow().onCloseRequested(async (event) => {
          event.preventDefault();
          window.dispatchEvent(new CustomEvent("sushi:beforeclose"));
          await Promise.race([
            new Promise((resolve) => setTimeout(resolve, 800)),
            allFlushesComplete()
          ]);
          try {
            await getCurrentWindow().destroy();
          } catch (e) {
            await invoke("exit_app_cmd");
          }
        })
      : Promise.resolve(() => {});

    return () => {
      cleanupNoteListeners();
      unlistenClose.then((fn) => fn());
    };
  });
</script>

<!-- Loading screen — handles its own lifecycle and event listening -->
{#if !appReady && !$page.url.pathname.startsWith('/debug-')}
  <SplashScreen onReady={() => appReady = true} />
{/if}

<svelte:window bind:innerWidth={innerW} />

<!-- App shell renders immediately (behind splash) for instant transition -->
<div style:visibility={appReady || $page.url.pathname.startsWith('/debug-') ? "visible" : "hidden"}>
  {#if $page.url.pathname.startsWith('/debug-')}
    {@render children()}
  {:else}
    <main class="flex h-screen overflow-hidden" style="background: var(--sushi-bg); color: var(--sushi-text-strong);">
      <NavRail />
      {#if $activeMainTab === 'notes'}
        <LeftPanel />
        {@render children()}
        <RightPanel />
      {:else if $activeMainTab === 'canvas'}
        <CanvasView />
      {/if}
      <SearchModal />
      <SettingsModal />
      <Toast />
    </main>
  {/if}
</div>


