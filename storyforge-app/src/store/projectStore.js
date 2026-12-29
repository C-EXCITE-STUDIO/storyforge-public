import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { getProject, getFactions, getEvents } from '../api/project'
import { getGraphData } from '../api/graph'
import { getStorylines } from '../api/simulation'

export const useProjectStore = defineStore('project', () => {
  // State
  const projectId = ref(null)
  const projectData = ref(null)
  const graphData = ref(null)
  const graphLoading = ref(false)
  const factions = ref([])
  const events = ref([])
  
  // Persistence for simulation and audit
  const profiles = ref([])
  const timeline = ref([])
  const auditReport = ref(null)
  const currentSimulationId = ref(null)
  const activeStorylineId = ref(null)
  const simulationStatus = ref('idle') // 'idle' | 'running' | 'completed' | 'error'
  const versions = ref([])
  
  // Toast notifications
  const toasts = ref([])

  // Computed phase based on project state
  const currentPhase = computed(() => {
    if (!projectData.value) return 0
    if (auditReport.value) return 4
    if (timeline.value.length > 0) return 3
    if (projectData.value.graph_id) return 2
    if (projectData.value.ontology) return 1
    return 0
  })

  // Actions
  function setProjectId(id) {
    projectId.value = id
  }

  function updateProjectData(data) {
    if (!projectData.value) projectData.value = {}
    projectData.value = { ...projectData.value, ...data }
  }

  async function loadProject(id) {
    projectId.value = id
    if (!id || id === 'new') {
      const saved = sessionStorage.getItem('storyforge_new_project')
      if (saved) {
        let data
        try {
          data = JSON.parse(saved)
        } catch (e) {
          console.warn('Failed to parse saved project data:', e)
          data = {}
        }
        projectData.value = {
          name: data.name || '未命名項目',
          desc: data.desc || '',
          requirement: data.requirement || '',
          nodes: 0,
          chars: 0,
          version: 1,
          ontology: null,
          graph_id: null
        }
      } else {
        projectData.value = {
          name: '新項目',
          desc: '',
          ontology: null,
          analysisSummary: '',
          graphId: null,
          status: 'created',
          profiles: [],
          timeline: null,
          auditReport: null,
          versions: [],
          isLoaded: false
        }
      }
      // Reset associated data for new project
      profiles.value = []
      timeline.value = []
      auditReport.value = null
      currentSimulationId.value = null
      simulationStatus.value = 'idle'
      return
    }

    try {
      const res = await getProject(id)
      if (res.success && res.data) {
        const data = res.data
        projectData.value = data
        // Synced from project data if backend provides it
        profiles.value = data.profiles || []
        timeline.value = data.timeline || []
        auditReport.value = data.audit_report || null
        
        // Update state fields
        projectData.value.ontology = data.ontology
        projectData.value.analysisSummary = data.analysis_summary
        projectData.value.graphId = data.graph_id
        projectData.value.status = data.status
        projectData.value.profiles = data.profiles || []
        projectData.value.timeline = data.timeline || null
        projectData.value.auditReport = data.audit_report || null
        versions.value = data.versions || []
        projectData.value.isLoaded = true
        
        if (data.graph_id) {
          await loadGraph(data.graph_id, id)
        } else if (data.nodes > 0 || data.vault_path) {
          // Vault-only project: graph_id may not exist but DB has nodes
          await loadGraph(`sfgraph_${id}`, id)
        }
        // Load factions and events
        await Promise.allSettled([
          loadFactions(id),
          loadEvents(id)
        ])
      }
    } catch (e) {
      console.warn('Failed to load project:', e)
    }
  }

  async function loadGraph(graphId, pId) {
    graphLoading.value = true
    try {
      const gRes = await getGraphData(graphId, pId || projectId.value)
      if (gRes.success) {
        graphData.value = gRes.data
      }
    } catch (e) {
      console.warn('Failed to refresh graph:', e)
    } finally {
      graphLoading.value = false
    }
  }

  async function refreshGraph() {
    if (projectData.value?.graph_id) {
      await loadGraph(projectData.value.graph_id, projectId.value)
    }
  }

  async function loadFactions(pId) {
    if (!pId) return
    try {
      const res = await getFactions(pId)
      if (res.success) {
        factions.value = res.data || []
      }
    } catch (e) {
      console.warn('Failed to load factions:', e)
    }
  }

  async function loadEvents(pId) {
    if (!pId) return
    try {
      const res = await getEvents(pId)
      if (res.success) {
        events.value = res.data || []
      }
    } catch (e) {
      console.warn('Failed to load events:', e)
    }
  }

  function setProfiles(p) { profiles.value = p }
  function setTimeline(t) { timeline.value = t }
  function setAuditReport(r) { auditReport.value = r }
  function setSimulationStatus(s) { simulationStatus.value = s }
  function setSimulationId(id) { currentSimulationId.value = id }

  function ignoreAuditIssue(issue) {
    if (!auditReport.value) return
    // Check key categories
    const categories = ['logic_gaps', 'emotion_breaks', 'unresolved_clues']
    categories.forEach(cat => {
      if (auditReport.value[cat]) {
        const idx = auditReport.value[cat].indexOf(issue)
        if (idx > -1) auditReport.value[cat].splice(idx, 1)
      }
    })
  }

  function addToast(msg, type = 'info', duration = 3000) {
    const id = Date.now() + Math.random()
    toasts.value.push({ id, msg, type })
    setTimeout(() => {
      removeToast(id)
    }, duration)
  }

  function removeToast(id) {
    toasts.value = toasts.value.filter(t => t.id !== id)
  }

  const timelines = ref([])

  async function loadTimelines(id) {
    const sId = id || currentSimulationId.value
    if (!sId) return
    try {
      const res = await getStorylines(sId)
      if (res.success) {
        timelines.value = res.data
        if (timelines.value.length > 0 && !activeStorylineId.value) {
          activeStorylineId.value = timelines.value[0].id
        }
      }
    } catch (e) {
      console.warn('Failed to load timelines:', e)
    }
  }

  return {
    // State
    projectId,
    projectData,
    graphData,
    graphLoading,
    currentPhase,
    profiles,
    timeline,
    auditReport,
    factions,
    events,
    currentSimulationId,
    activeStorylineId,
    simulationStatus,
    versions,
    toasts,
    timelines,
    // Actions
    setProjectId,
    updateProjectData,
    loadProject,
    loadGraph,
    refreshGraph,
    loadFactions,
    loadEvents,
    setProfiles,
    setTimeline,
    setAuditReport,
    setSimulationStatus,
    setSimulationId,
    ignoreAuditIssue,
    addToast,
    removeToast,
    loadTimelines
  }
})
