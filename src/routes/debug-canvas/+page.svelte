<script lang="ts">
  import { onMount } from 'svelte';
  import CanvasBlock from '$lib/features/editor/components/CanvasBlock.svelte';
  import { activeNoteId } from '$lib/features/notes/notesStore';

  onMount(() => {
    activeNoteId.set('mock-note');
    // Mock the tauri IPC to avoid unhandled rejections crashing the SvelteKit app in pure browser
    if (!window.__TAURI__) {
      window.__TAURI__ = {
        core: {
          invoke: async (cmd, args) => {
            console.log(`[MOCKED TAURI] invoke ${cmd}`, args);
            // return dummy ok responses
            return { status: 'ok', data: {} };
          }
        }
      };
      
      // Mock plugin pytauri api
      window.pytauri = {
        invoke: async (cmd, args) => {
            console.log(`[MOCKED PYTAURI] invoke ${cmd}`, args);
            return { status: 'ok', data: {} };
        }
      };
    }
  });

  const mockData = {
    page_size: { preset: 'Standard', width: 612.4, height: 320 }
  };
</script>

<div class="debug-wrapper" style="padding: 100px; max-width: 800px; margin: 0 auto; background: #222; min-height: 100vh;">
  <h1 style="color: white; font-family: Inter; margin-bottom: 2rem;">Debug Canvas Block</h1>
  <p style="color: #999; margin-bottom: 2rem; font-family: Inter;">This is the exact CanvasBlock.svelte component rendered in an isolated browser environment.</p>
  
  <CanvasBlock 
    blockId="debug-block" 
    noteId="mock-note" 
    initialData={mockData}
    onchange={() => {}} 
  />
</div>
