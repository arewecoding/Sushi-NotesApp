<script lang="ts">
    import { onMount } from "svelte";
    import { listen } from "@tauri-apps/api/event";

    interface Props {
        onReady: () => void;
    }
    let { onReady }: Props = $props();

    const CRASH_TIMEOUT_MS = 15_000;
    const READY_FADE_DELAY_MS = 600;

    let stages = $state([
        { key: "python_env", label: "Python environment", done: false },
        { key: "vault_scan", label: "Vault index", done: false },
        { key: "rag_init", label: "Knowledge engine", done: false },
        { key: "rag_wiring", label: "Search pipeline", done: false },
    ]);

    let currentMessage = $state("Starting up...");
    let isReady = $state(false);
    let isCrashed = $state(false);

    function handleProgress(event: { payload: unknown }) {
        const { stage, message, done } = event.payload as {
            stage: string;
            message: string;
            done: boolean;
        };

        currentMessage = message;

        const s = stages.find((s) => s.key === stage);
        if (s) s.done = true;

        if (done) {
            isReady = true;
            setTimeout(onReady, READY_FADE_DELAY_MS);
        }
    }

    function handleLaunchAnyway() {
        isReady = true;
        onReady();
    }

    onMount(() => {
        // Remove the inline pre-splash that rendered before SvelteKit hydrated
        document.getElementById("pre-splash")?.remove();

        const hasTauriRuntime = !!(window as any).__TAURI_INTERNALS__;
        if (!hasTauriRuntime) {
            onReady();
            return;
        }

        const unlisten = listen("startup_progress", handleProgress);

        const crashTimeout = setTimeout(() => {
            if (!isReady) {
                isCrashed = true;
                currentMessage = "Something went wrong during startup.";
            }
        }, CRASH_TIMEOUT_MS);

        return () => {
            unlisten.then((fn) => fn());
            clearTimeout(crashTimeout);
        };
    });
</script>

<div class="splash-overlay" class:fade-out={isReady}>
    <div class="splash-content">
        <div class="gif-container">
            <img
                src="/loading_animation.gif"
                alt="Loading"
                class="splash-gif"
            />
        </div>
        <h1 class="app-name">Sushi</h1>
        <p class="app-tagline">Preparing your workspace…</p>

        <div class="stage-list">
            {#each stages as stage}
                <div class="stage-row" class:done={stage.done}>
                    <span class="stage-indicator">
                        {#if stage.done}✓{:else}○{/if}
                    </span>
                    <span class="stage-label">{stage.label}</span>
                </div>
            {/each}
        </div>

        <p class="current-message">{currentMessage}</p>

        {#if isCrashed}
            <button class="launch-anyway-btn" onclick={handleLaunchAnyway}>
                Launch anyway
            </button>
        {/if}
    </div>
</div>

<style>
    .splash-overlay {
        position: fixed;
        inset: 0;
        z-index: 9999;
        display: flex;
        align-items: center;
        justify-content: center;
        background: #171717;
        animation: fadeIn 0.2s ease-out;
        transition: opacity 0.4s ease;
    }

    .splash-overlay.fade-out {
        opacity: 0;
        pointer-events: none;
    }

    .splash-content {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 0.75rem;
    }

    .gif-container {
        animation: float 2s ease-in-out infinite;
    }

    .splash-gif {
        width: 300px;
        height: 300px;
        object-fit: contain;
        /* Feather/fade the edges to hide green screen lines */
        mask-image: radial-gradient(
            ellipse 80% 80% at center,
            black 50%,
            transparent 100%
        );
        -webkit-mask-image: radial-gradient(
            ellipse 80% 80% at center,
            black 50%,
            transparent 100%
        );
    }

    .app-name {
        font-size: 2rem;
        font-weight: 700;
        color: #f5f5f5;
        letter-spacing: 0.1em;
        margin: 0;
    }

    .app-tagline {
        font-size: 0.75rem;
        color: #737373;
        margin: 0;
        letter-spacing: 0.04em;
    }

    .stage-list {
        display: flex;
        flex-direction: column;
        gap: 0.35rem;
        margin-top: 0.5rem;
    }

    .stage-row {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        opacity: 0.35;
        transition: opacity 0.3s ease;
        font-size: 0.8rem;
        color: #d4d4d4;
    }

    .stage-row.done {
        opacity: 1;
    }

    .stage-indicator {
        font-size: 0.7rem;
        width: 1rem;
        text-align: center;
        color: #737373;
    }

    .stage-row.done .stage-indicator {
        color: #4ade80;
    }

    .stage-label {
        font-family: monospace;
        letter-spacing: 0.02em;
    }

    .current-message {
        font-size: 0.75rem;
        color: #737373;
        margin: 0.5rem 0 0 0;
        letter-spacing: 0.03em;
        transition: opacity 0.3s ease;
        min-height: 1.2em;
    }

    .launch-anyway-btn {
        margin-top: 1rem;
        padding: 0.5rem 1.5rem;
        background: #333;
        color: #f5f5f5;
        border: 1px solid #555;
        border-radius: 6px;
        cursor: pointer;
        font-size: 0.8rem;
        letter-spacing: 0.03em;
        transition: background 0.2s ease;
    }

    .launch-anyway-btn:hover {
        background: #444;
    }

    @keyframes float {
        0%,
        100% {
            transform: translateY(0px);
        }
        50% {
            transform: translateY(-8px);
        }
    }

    @keyframes fadeIn {
        from {
            opacity: 0;
        }
        to {
            opacity: 1;
        }
    }
</style>
