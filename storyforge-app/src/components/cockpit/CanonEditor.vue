<!-- frontend/src/components/cockpit/CanonEditor.vue -->
<template>
  <div class="flex flex-col h-full">
    <textarea
      v-model="outlineText"
      class="flex-1 bg-[#1a1a1a] text-[#eee] border border-[#444] p-4 resize-none rounded"
      placeholder="Write your story outline here..."
    ></textarea>
    <div class="mt-2.5 flex gap-2.5">
      <Button @click="commitChanges" :disabled="loading">Commit & Validate</Button>
      <Button variant="ghost" @click="triggerSandbox">💡 Sandbox 推演</Button>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue';
import { Button } from '@/components/ui/button';

const emit = defineEmits(['commit', 'sandbox']);
const props = defineProps({ loading: Boolean });
const outlineText = ref('');

const commitChanges = () => {
  if (outlineText.value.trim()) {
    emit('commit', outlineText.value);
  }
};

const triggerSandbox = () => {
  emit('sandbox', outlineText.value);
};
</script>
