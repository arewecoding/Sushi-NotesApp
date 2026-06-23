<script lang="ts">
  import NavRail from "$lib/components/layout/NavRail.svelte";
  import LeftPanel from "$lib/components/layout/LeftPanel.svelte";
  import RightPanel from "$lib/components/layout/RightPanel.svelte";
  import SearchModal from "$lib/components/search/SearchModal.svelte";
  import SettingsModal from "$lib/components/settings/SettingsModal.svelte";
  import Toast from "$lib/components/Toast.svelte";
  import SplashScreen from "$lib/components/SplashScreen.svelte";
  import CanvasView from "$lib/components/layout/CanvasView.svelte";
  import { setupNoteEventListeners } from "$lib/stores/notesStore";
  import { activeMainTab, viewportWidth } from "$lib/stores/layoutStore";
  import { initGlobalErrorHandler } from "$lib/canvas/errorForwarding";
  import { getCurrentWindow } from "@tauri-apps/api/window";
  import { invoke } from "@tauri-apps/api/core";
  import { allFlushesComplete } from "$lib/stores/flushRegistry";
  import { onMount } from "svelte";
  import { initDiagnosticsPiping } from "$lib/client/diagnostics";
  import { initFeatureFlags } from "$lib/stores/featureFlagStore";
  import { page } from "$app/stores";
  import "../app.css";

  // Bootstrap custom diagnostics
  initDiagnosticsPiping();

  let { children } = $props();

  let isDebugPage = $derived($page.url.pathname === '/debug-canvas');

  let appReady = $state(false);
  let innerW = $state(1024);
  $effect(() => { viewportWidth.set(innerW); });

  onMount(() => {
    if (!window.__TAURI__) {
      appReady = true;
    }

    const cleanupNoteListeners = setupNoteEventListeners();
    initGlobalErrorHandler();
    initFeatureFlags();

    // ── Flush canvas blocks on app close ──────────────────────────────────
    const unlistenClose = getCurrentWindow().onCloseRequested(async (event) => {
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
    });

    return () => {
      cleanupNoteListeners();
      unlistenClose.then((fn) => fn());
    };
  });
</script>

<!-- Loading screen — handles its own lifecycle and event listening -->
{#if !appReady && !isDebugPage}
  <SplashScreen onReady={() => appReady = true} />
{/if}

<svelte:window bind:innerWidth={innerW} />

<!-- App shell renders immediately (behind splash) for instant transition -->
<div style:visibility={appReady ? "visible" : "hidden"}>
  <main class="flex h-screen bg-neutral-900 text-neutral-100 overflow-hidden">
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
</div>


