<!-- frontend/src/workspace/PageCockpit.vue -->
<template>
  <div class="flex flex-col h-full p-4 gap-4 bg-background text-foreground overflow-hidden">
    <div class="flex flex-[2] gap-4 min-h-0">
      <div class="flex flex-col bg-surface border border-border rounded-md p-4 overflow-auto shadow-sm flex-1">
        <h2 class="mt-0 text-[0.85rem] font-mono uppercase tracking-[0.05em] text-muted-foreground border-b border-border pb-2 mb-4">Timeline & Sandbox</h2>
        <TimelineManager :sessionId="currentSessionId" />
      </div>
      <div class="flex flex-col bg-surface border border-border rounded-md p-4 overflow-auto shadow-sm flex-[2]">
        <h2 class="mt-0 text-[0.85rem] font-mono uppercase tracking-[0.05em] text-muted-foreground border-b border-border pb-2 mb-4">Canon Editor</h2>
        <CanonEditor
          @commit="handleCommit"
          @sandbox="handleSandbox"
          :loading="isValidating"
        />
      </div>
      <div class="flex flex-col bg-surface border border-border rounded-md p-4 overflow-auto shadow-sm flex-1">
        <h2 class="mt-0 text-[0.85rem] font-mono uppercase tracking-[0.05em] text-muted-foreground border-b border-border pb-2 mb-4">Compiler Terminal</h2>
        <CompilerTerminal :logs="validationLogs" :loading="isValidating" />
      </div>
    </div>
    <div class="flex-1 flex min-h-0">
      <div class="flex flex-col bg-surface border border-border rounded-md p-4 overflow-auto shadow-sm flex-1">
        <h2 class="mt-0 text-[0.85rem] font-mono uppercase tracking-[0.05em] text-muted-foreground border-b border-border pb-2 mb-4">Infinite Canvas (Causal Graph)</h2>
        <InfiniteCanvas :sessionId="currentSessionId" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue';
import { useProjectStore } from '../store/projectStore';
import { commitCanon } from '../api/cockpit';
import CanonEditor from '../components/cockpit/CanonEditor.vue';
import CompilerTerminal from '../components/cockpit/CompilerTerminal.vue';
import InfiniteCanvas from '../components/cockpit/InfiniteCanvas.vue';
import TimelineManager from '../components/cockpit/TimelineManager.vue';

const projectStore = useProjectStore();
const isValidating = ref(false);
const validationLogs = ref([]);

const currentSessionId = computed(() => projectStore.currentSimulationId || projectStore.timeline?.id);

// Configuration for validation
const defaultWorldLaws = [
  { name: "No Magic", content: "Physics only" }
];
const defaultCharacters = [
  { name: "Ye Wenjie", core_desire: "Find Truth" }
];

const worldLaws = computed(() => projectStore.projectData?.world_laws || defaultWorldLaws);
const characters = computed(() => projectStore.projectData?.characters || defaultCharacters);

const handleCommit = async (text) => {
  isValidating.value = true;
  validationLogs.value = [];
  try {
    const res = await commitCanon({
      storyline_id: projectStore.projectId || 'canon_1',
      outline_text: text,
      world_laws: worldLaws.value,
      characters: characters.value
    });

    const data = res.data || res;
    if (data.errors) {
      validationLogs.value = data.errors.map(err => ({
        type: err.error_type || 'ERROR',
        message: err.message,
        suggestion: err.suggestion
      }));
    } else if (data.success) {
      validationLogs.value = [{ type: 'SUCCESS', message: 'Canon validated successfully!' }];
    }
  } catch (e) {
    validationLogs.value = [{ type: 'ERROR', message: `Connection to compiler failed: ${e.message}` }];
  } finally {
    isValidating.value = false;
  }
};

const handleSandbox = async (text) => {
  if (!text) return;
  isValidating.value = true;
  validationLogs.value = [{ type: 'INFO', message: '啟動沙盒校驗...' }];
  try {
    const res = await triggerSandbox({
      text: text,
      world_laws: worldLaws.value,
      characters: characters.value
    });

    const data = res.data || res;
    if (data.success) {
      validationLogs.value = [
        { type: 'SUCCESS', message: `校驗點：${data.data.analysis}` },
        ...data.data.suggestions.map(s => ({ type: 'INFO', message: `演化建議：${s}` }))
      ];
    } else {
      validationLogs.value = [{ type: 'ERROR', message: data.error || '沙盒校驗失敗' }];
    }
  } catch (e) {
    validationLogs.value = [{ type: 'ERROR', message: `沙盒連通失敗: ${e.message}` }];
  } finally {
    isValidating.value = false;
  }
};
</script>
