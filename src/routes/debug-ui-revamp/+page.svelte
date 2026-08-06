<script lang="ts">
    import { onMount } from "svelte";
    import NavRail from "$lib/app/components/layout/NavRail.svelte";
    import LeftPanel from "$lib/app/components/layout/LeftPanel.svelte";
    import MainArea from "$lib/app/components/layout/MainArea.svelte";
    import RightPanel from "$lib/app/components/layout/RightPanel.svelte";
    import CanvasView from "$lib/app/components/layout/CanvasView.svelte";
    import {
        activeNoteContent,
        activeNoteId,
        isLoadingNote,
        isSavingNote,
        noteContentVersion,
        notesList,
    } from "$lib/features/notes/notesStore";
    import { currentView } from "$lib/app/state/viewStore";
    import {
        activeMainTab,
        isLeftPanelOpen,
        isRightPanelOpen,
        leftPanelWidth,
        rightPanelTab,
        rightPanelWidth,
    } from "$lib/app/state/layoutStore";
    import { chatHistory, isAgentLoading } from "$lib/features/chat/agentStore";
    import { uiRevampNoteContent, uiRevampNotes } from "$lib/app/debug/uiRevampFixture";

    onMount(() => {
        currentView.set({ type: "note", noteId: uiRevampNoteContent.noteId });
        activeMainTab.set(new URLSearchParams(window.location.search).get("view") === "canvas" ? "canvas" : "notes");
        isLeftPanelOpen.set(true);
        isRightPanelOpen.set(true);
        leftPanelWidth.set(232);
        rightPanelWidth.set(260);
        rightPanelTab.set("chat");
        notesList.set(uiRevampNotes);
        activeNoteId.set(uiRevampNoteContent.noteId);
        activeNoteContent.set(structuredClone(uiRevampNoteContent));
        noteContentVersion.update((version) => version + 1);
        isLoadingNote.set(false);
        isSavingNote.set(false);
        isAgentLoading.set(false);
        chatHistory.set([
            {
                id: "debug-assistant-1",
                role: "assistant",
                content:
                    "Hi! Ask me anything about your notes. I can help reason through the material in your vault.",
                timestamp: Date.now(),
                metadata: { status: "ok", assistantName: "sushi" },
            },
            {
                id: "debug-user-1",
                role: "user",
                content: "Summarize the UI revamp plan.",
                timestamp: Date.now(),
            },
            {
                id: "debug-assistant-2",
                role: "assistant",
                content:
                    "The plan moves from editor shell and typography through artifact blocks, toolbar chrome, and panel polish.",
                timestamp: Date.now(),
                metadata: {
                    status: "ok",
                    assistantName: "sushi",
                    model: "debug fixture",
                },
            },
        ]);
    });
</script>

<svelte:head>
    <title>Sushi UI v0.2 Harness</title>
</svelte:head>

<div class="debug-ui-shell">
    <NavRail />
    {#if $activeMainTab === "canvas"}
        <CanvasView browserHarness={true} />
    {:else}
        <LeftPanel browserHarness={true} />
        <MainArea browserHarness={true} />
        <RightPanel />
    {/if}
</div>

<style>
    .debug-ui-shell {
        width: 100vw;
        height: 100vh;
        display: flex;
        overflow: hidden;
        background: var(--sushi-bg);
        color: var(--sushi-text-strong);
    }
</style>
