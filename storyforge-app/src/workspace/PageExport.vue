<template>
  <div class="max-w-[1000px] mx-auto">
    <Card class="mb-4 p-6">
      <h2 class="font-display text-[22px] font-semibold mb-2">大綱組裝與導出</h2>
      <p class="text-secondary-foreground m-0">將圖譜設定、角色卡與時間線事件組裝為結構化的大綱文檔。</p>

      <div class="mt-4 flex gap-2">
        <Button @click="assembleOutline" :disabled="assembling">
          {{ assembling ? '組裝中...' : '自動生成三幕劇大綱' }}
        </Button>
        <Button variant="outline" @click="exportPDF" :disabled="!assembledContent">
          導出為 PDF
        </Button>
      </div>
    </Card>

    <!-- 預覽畫布 (A4 比例) -->
    <Card v-if="assembledContent" class="bg-white text-black p-[40mm_30mm] min-h-[297mm] shadow-md">
      <div class="font-['Noto_Serif_SC',serif] leading-[1.8]" ref="documentRef">
        <h1 class="text-center text-[28px] font-bold mb-2">{{ projectData?.name || '未命名項目' }} - 故事大綱</h1>
        <div class="text-center text-xs text-gray-500 mb-10">生成時間：{{ new Date().toLocaleDateString() }}</div>

        <div class="doc-content" v-html="renderMd(assembledContent)"></div>
      </div>
    </Card>

    <Card v-else-if="assembling" class="text-center py-10">
      <div class="pulse-ring mx-auto mb-3"></div>
      <p class="text-muted-foreground">正在梳理時間線事件並生成結構化文檔...</p>
    </Card>
  </div>
</template>

<script setup>
import { ref } from 'vue';
import { useProjectStore } from '../store/projectStore';
import { storeToRefs } from 'pinia';
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'

const store = useProjectStore();
const { projectData, profiles, timeline } = storeToRefs(store);

const assembling = ref(false);
const assembledContent = ref('');
const documentRef = ref(null);

const renderMd = (text) => {
  if (!text) return '';
  // Simple markdown renderer for preview
  return text
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .split('\n').map(line => {
      if (line.startsWith('## ')) return `<h3>${line.slice(3)}</h3>`;
      if (line.startsWith('### ')) return `<h4>${line.slice(4)}</h4>`;
      if (line.startsWith('- ')) return `<li>${line.slice(2)}</li>`;
      if (!line.trim()) return '';
      return `<p>${line}</p>`;
    }).filter(l => l).join('');
};

const assembleOutline = async () => {
  assembling.value = true;

  // Assemble outline from real store data
  try {
    let content = `## 故事核心設定\n\n`;
    content += `**項目名稱：** ${projectData.value?.name || '無'}\n`;
    content += `**創作需求：** ${projectData.value?.simulation_requirement || '無'}\n\n`;

    if (profiles.value.length) {
      content += `## 關鍵角色檔案\n\n`;
      profiles.value.forEach(p => {
        content += `### ${p.name} (${p.role_in_story || p.archetype || '角型'})\n`;
        content += `- **核心動機：** ${p.core_desire || '未知'}\n`;
        content += `- **主要恐懼：** ${p.core_fear || '未知'}\n`;
        content += `- **性格特徵：** ${(p.traits || []).join(', ')}\n\n`;
      });
    }

    if (timeline.value && timeline.value.id) {
      content += `## 敘事推演時間線\n\n`;
      content += `**當前進度：** 第 ${timeline.value.current_round} / ${timeline.value.total_rounds} 輪\n\n`;

      // If we have detailed rounds (currently in timeline object but we could fetch more)
      if (timeline.value.rounds && timeline.value.rounds.length) {
        timeline.value.rounds.forEach(r => {
          content += `### 第 ${r.round_num} 章：${r.scene_config?.title || '新進展'}\n`;
          content += `${r.narrative_summary || '敘事正在展開...'}\n\n`;
        });
      } else {
        content += `*模擬已初始化，包含初步大綱框架。*\n\n`;
      }
    } else {
      content += `\n*提示：尚未開始敘事模擬，目前僅包含靜態角色設定。*\n`;
    }

    assembledContent.value = content;
  } catch (err) {
    console.error('Outline assembly failed:', err);
  } finally {
    assembling.value = false;
  }
};

const exportPDF = () => {
  // 利用瀏覽器列印功能導出 PDF (簡單方案)
  window.print();
};
</script>

<style scoped>
/* A4 doc content deep styles — cannot be fully inlined */
.doc-content :deep(h2) { font-size: 22px; margin: 30px 0 15px; border-bottom: 1px solid #eee; padding-bottom: 8px;}
.doc-content :deep(h3) { font-size: 18px; margin: 20px 0 10px; }
.doc-content :deep(p) { font-size: 15px; margin-bottom: 16px; text-indent: 2em; }

/* Pulse animation */
.pulse-ring {
  width: 28px; height: 28px;
  border-radius: 50%;
  border: 1px solid var(--border);
  animation: ripple 2s infinite;
}
@keyframes ripple {
  0% { transform: scale(0.8); opacity: 1; }
  100% { transform: scale(2.2); opacity: 0; }
}

/* Print styles */
@media print {
  body * { visibility: hidden; }
  .export-canvas, .export-canvas * { visibility: visible; }
}
</style>
