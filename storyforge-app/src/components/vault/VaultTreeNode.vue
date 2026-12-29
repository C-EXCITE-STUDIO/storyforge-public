<template>
  <div>
    <div
      class="flex items-center gap-1.5 py-[3px] px-2 cursor-pointer rounded m-px mx-1 select-none whitespace-nowrap overflow-hidden"
      :class="isSelected ? 'bg-accent/12' : 'hover:bg-black/[0.04]'"
      :style="{ paddingLeft: depth * 16 + 8 + 'px' }"
      @click="handleClick"
      @contextmenu.prevent="showContextMenu"
    >
      <span v-if="node.type === 'directory'" class="flex items-center w-[10px] shrink-0" @click.stop="toggle">
        <svg :class="!expanded ? '-rotate-90' : ''" class="transition-transform duration-150" width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="6 9 12 15 18 9"/></svg>
      </span>
      <span v-else class="w-[10px] shrink-0"></span>
      <component :is="iconComponent" class="shrink-0" :class="isSelected ? 'text-accent' : 'text-muted-foreground'" :size="14" />
      <span class="flex-1 overflow-hidden text-ellipsis text-foreground text-[13px]">{{ node.name }}</span>
      <span v-if="node.category && node.category !== 'other'" class="text-[10px] text-muted-foreground bg-surface-alt px-1.5 py-px rounded-lg shrink-0">{{ node.category }}</span>
    </div>
    <div v-if="node.type === 'directory' && expanded">
      <VaultTreeNode
        v-for="child in node.children"
        :key="child.path"
        :node="child"
        :selected-path="selectedPath"
        :depth="depth + 1"
        @select="$emit('select', $event)"
        @create="$emit('create', $event)"
        @rename="$emit('rename', $event)"
        @delete="$emit('delete', $event)"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, markRaw } from 'vue'
import {
  User, MapPin, Shield, Zap, ScrollText, Package, Link, BookOpen,
  FileText, Folder, Clock, FlaskConical, FolderSearch
} from 'lucide-vue-next'

const props = defineProps({
  node: { type: Object, required: true },
  selectedPath: { type: String, default: '' },
  depth: { type: Number, default: 0 },
})

const emit = defineEmits(['select', 'create', 'rename', 'delete'])

const expanded = ref(props.depth === 0)

const isSelected = computed(() => props.selectedPath === props.node.path)

const CATEGORY_ICONS = {
  character: markRaw(User),
  location: markRaw(MapPin),
  faction: markRaw(Shield),
  event: markRaw(Zap),
  world_law: markRaw(ScrollText),
  story_prop: markRaw(Package),
  item: markRaw(Package),
  relationship: markRaw(Link),
  timeline: markRaw(Clock),
  chapter: markRaw(BookOpen),
  outline: markRaw(FileText),
  research: markRaw(FlaskConical),
}

const iconComponent = computed(() => {
  if (props.node.type === 'directory') {
    return CATEGORY_ICONS[props.node.category] || markRaw(Folder)
  }
  return CATEGORY_ICONS[props.node.category] || markRaw(FileText)
})

function toggle() {
  expanded.value = !expanded.value
}

function handleClick() {
  if (props.node.type === 'directory') {
    expanded.value = !expanded.value
  } else {
    emit('select', props.node)
  }
}

function showContextMenu(e) {
  // TODO: implement context menu for create/rename/delete
  // For now, emit create with the parent directory path
  if (props.node.type === 'directory') {
    emit('create', props.node)
  }
}
</script>
