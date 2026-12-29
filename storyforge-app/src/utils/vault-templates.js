const TEMPLATES = {
  character: `---
type: character
name: ""
aliases: []
age: ""
gender: ""
occupation: ""
tags: []
---

# 角色名稱

## 外貌描寫

## 性格特徵

## 背景故事

## 核心衝突
`,
  location: `---
type: location
name: ""
atmosphere: ""
tags: []
---

# 地點名稱

## 環境描寫

## 歷史背景

## 敘事功能
`,
  faction: `---
type: faction
name: ""
structure: ""
territory: ""
tags: []
---

# 勢力名稱

## 組織架構

## 核心成員

## 目標與動機
`,
  event: `---
type: event
name: ""
participants: []
trigger: ""
tags: []
---

# 事件名稱

## 事件經過

## 影響與後果
`,
  world_law: `---
type: world_law
name: ""
category: ""
scope: ""
tags: []
---

# 法則名稱

## 規則描述

## 敘事影響
`,
  story_prop: `---
type: story_prop
name: ""
origin: ""
plant_payoff_chapter: ""
tags: []
---

# 道具名稱

## 外觀描述

## 來歷

## 敘事功能
`,
  relationship: `---
type: relationship
name: ""
characters: []
relationship_type: ""
tags: []
---

# 關係描述

## 權力平衡

## 發展歷史
`,
  timeline: `---
type: timeline
name: ""
tags: []
---

# 時間線名稱

## 事件序列
`,
  chapter: `---
type: chapter
chapter_num: ""
title: ""
status: draft
tags: []
---

# 章節標題

`,
  outline: `---
type: outline
name: ""
tags: []
---

# 大綱標題

`,
  default: `---
tags: []
---

# 標題

`,
}

export function getTemplate(category) {
  return TEMPLATES[category] || TEMPLATES.default
}

export function inferCategoryFromPath(path) {
  const parts = path.split('/')
  for (const part of parts) {
    const cat = DIRECTORY_MAP[part]
    if (cat) return cat
  }
  return null
}

const DIRECTORY_MAP = {
  '01_Character': 'character',
  '02_Location': 'location',
  '03_Faction': 'faction',
  '04_Event': 'event',
  '05_WorldLaw': 'world_law',
  '06_StoryProp': 'story_prop',
  '07_Relationship': 'relationship',
  '08_Timeline': 'timeline',
  '08_Chapter': 'chapter',
}
