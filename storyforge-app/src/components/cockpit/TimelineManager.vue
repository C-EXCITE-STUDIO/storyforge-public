<!-- frontend/src/components/cockpit/TimelineManager.vue -->
<template>
  <div class="flex flex-col h-full">
    <ul class="list-none p-0 m-0 flex-1">
      <li
        v-for="timeline in projectStore.timelines"
        :key="timeline.id"
        class="px-3 py-2 mb-1 cursor-pointer rounded flex items-center gap-2.5 transition-colors duration-200"
        :class="{
          'bg-neutral-700 hover:bg-neutral-600': timeline.id !== projectStore.activeStorylineId,
          'bg-neutral-600 border-l-[3px] border-l-green-500': timeline.id === projectStore.activeStorylineId
        }"
        @click="selectTimeline(timeline.id)"
      >
        <span
          class="w-2 h-2 rounded-full"
          :class="timeline.id === projectStore.activeStorylineId ? 'bg-green-500 shadow-[0_0_5px_#4CAF50]' : 'bg-neutral-500'"
        ></span>
        <div class="flex-1 flex flex-col">
          <span class="text-[13px] font-medium">{{ timeline.title }}</span>
          <span class="text-[10px] text-muted-foreground">R{{ timeline.current_round }}</span>
        </div>
        <button
          v-if="timeline.id === projectStore.activeStorylineId"
          @click.stop="handleStep(timeline.id)"
          class="bg-accent border-none rounded-full w-6 h-6 text-black cursor-pointer flex items-center justify-center text-[10px] transition-transform duration-200 hover:scale-110"
        >▶</button>
      </li>
    </ul>
    <div v-if="loading" class="text-center py-2.5 text-xs text-muted-foreground">加載中...</div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue';
import { getStorylines, stepSpecificStoryline } from '../../api/simulation';
import { useProjectStore } from '../../store/projectStore';

const props = defineProps({
  sessionId: String
});

const projectStore = useProjectStore();
const activeBranchId = computed({
  get: () => projectStore.activeStorylineId,
  set: (val) => projectStore.activeStorylineId = val
});
const storylineNodes = computed(() => projectStore.timelines || []);
const loading = ref(false);

const loadTimelines = () => {
  if (props.sessionId) {
    projectStore.loadTimelines(props.sessionId);
  }
};

const selectTimeline = (id) => {
  projectStore.activeStorylineId = id;
};

const handleStep = async (id) => {
  projectStore.addToast('正在演算該分支...', 'info');
  try {
    const res = await stepSpecificStoryline({ storyline_id: id });
    if (res.success) {
      projectStore.addToast('演算已完成', 'success');
      await projectStore.loadTimelines(props.sessionId);
      // 通過動由 store 驅動 UI 刷新
    }
  } catch (err) {
    projectStore.addToast('演算失敗', 'error');
  }
};

onMounted(loadTimelines);
watch(() => props.sessionId, loadTimelines);
</script>
