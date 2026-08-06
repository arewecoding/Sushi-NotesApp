<script lang="ts">
    import { X } from "lucide-svelte";

    let {
        open = false,
        title = "Confirm",
        message = "Are you sure?",
        confirmLabel = "Delete",
        cancelLabel = "Cancel",
        localStorageKey = "",
        onconfirm = () => {},
        oncancel = () => {},
    } = $props();

    let dontShowAgain = $state(false);

    function handleConfirm() {
        if (dontShowAgain && localStorageKey) {
            localStorage.setItem(localStorageKey, "true");
        }
        onconfirm();
    }

    function handleCancel() {
        dontShowAgain = false;
        oncancel();
    }

    function handleKeydown(event: KeyboardEvent) {
        if (!open) return;
        if (event.key === "Escape") handleCancel();
        if (event.key === "Enter") handleConfirm();
    }
</script>

<svelte:window onkeydown={handleKeydown} />

{#if open}
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div
        class="confirm-overlay"
        onmousedown={(e) => {
            if (e.target === e.currentTarget) handleCancel();
        }}
        role="dialog"
        aria-modal="true"
        tabindex="-1"
    >
        <div class="confirm-dialog">
            <div class="confirm-header">
                <h3>{title}</h3>
                <button
                    class="close-button"
                    onclick={handleCancel}
                    aria-label="Close confirmation"
                >
                    <X size={14} />
                </button>
            </div>

            <div class="confirm-body">
                <p>{message}</p>

                {#if localStorageKey}
                    <label class="dont-ask">
                        <input
                            type="checkbox"
                            bind:checked={dontShowAgain}
                        />
                        <span>Don't ask me again</span>
                    </label>
                {/if}
            </div>

            <div class="confirm-footer">
                <button
                    class="action-button cancel-button"
                    onclick={handleCancel}
                >
                    {cancelLabel}
                </button>
                <button
                    class="action-button confirm-button"
                    onclick={handleConfirm}
                >
                    {confirmLabel}
                </button>
            </div>
        </div>
    </div>
{/if}

<style>
    .confirm-overlay {
        position: fixed;
        inset: 0;
        z-index: 9000;
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 16px;
        background: rgba(0, 0, 0, 0.6);
    }

    .confirm-dialog {
        width: min(380px, 100%);
        overflow: hidden;
        border: 1px solid #404040;
        border-radius: 12px;
        background: #262626;
        animation: dialog-in 0.15s ease-out;
    }

    .confirm-header,
    .confirm-footer {
        display: flex;
        align-items: center;
        padding: 12px 20px;
    }

    .confirm-header {
        justify-content: space-between;
        min-height: 52px;
        border-bottom: 1px solid #404040;
    }

    .confirm-header h3 {
        margin: 0;
        color: #f5f5f5;
        font-size: 14px;
        font-weight: 700;
        line-height: 20px;
    }

    .close-button {
        display: grid;
        width: 24px;
        height: 24px;
        place-items: center;
        padding: 0;
        border: 0;
        border-radius: 4px;
        background: transparent;
        color: #737373;
        cursor: pointer;
    }

    .close-button:hover {
        background: #333;
        color: #a3a3a3;
    }

    .confirm-body {
        padding: 24px 20px;
    }

    .confirm-body p {
        margin: 0;
        color: #d4d4d4;
        font-size: 13px;
        line-height: 19px;
    }

    .dont-ask {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-top: 24px;
        color: #737373;
        font-size: 11px;
        cursor: pointer;
    }

    .dont-ask input {
        width: 14px;
        height: 14px;
        margin: 0;
        accent-color: #f97316;
    }

    .confirm-footer {
        justify-content: flex-end;
        gap: 8px;
        border-top: 1px solid #404040;
    }

    .action-button {
        height: 30px;
        padding: 0 20px;
        border-radius: 8px;
        font: inherit;
        font-size: 12px;
        font-weight: 700;
        cursor: pointer;
    }

    .cancel-button {
        border: 1px solid #404040;
        background: #262626;
        color: #d4d4d4;
    }

    .cancel-button:hover {
        background: #333;
    }

    .confirm-button {
        border: 1px solid #ef4444;
        background: #ef4444;
        color: white;
    }

    .confirm-button:hover {
        border-color: #dc2626;
        background: #dc2626;
    }

    @keyframes dialog-in {
        from {
            opacity: 0;
            transform: scale(0.95) translateY(8px);
        }
        to {
            opacity: 1;
            transform: scale(1) translateY(0);
        }
    }

</style>
