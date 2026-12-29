import { createRouter, createWebHistory } from 'vue-router'
// Lazy-loaded components via dynamic imports below

const routes = [
  {
    path: '/',
    name: 'Home',
    component: () => import('../views/Home.vue')
  },
  {
    path: '/canvas/:projectId',
    name: 'CanvasWorkspace',
    component: () => import('../views/CanvasWorkspace.vue'),
    props: true
  },
  {
    path: '/project/:projectId',
    name: 'Workspace',
    component: () => import('../views/Workspace.vue'),
    props: true,
    children: [
      {
        path: '',
        name: 'data-source-index',
        component: () => import('../workspace/PageDataSource.vue')
      },
      { path: 'data-source', name: 'data-source', component: () => import('../workspace/PageDataSource.vue') },
      { path: 'upload', redirect: to => `/project/${to.params.projectId}/data-source` },
      { path: 'ontology', redirect: to => `/project/${to.params.projectId}/data-source` },
      { path: 'graph', name: 'graph', component: () => import('../workspace/PageGraph.vue') },
      { path: 'characters', name: 'characters', component: () => import('../workspace/PageCharacters.vue') },
      { path: 'simulation', name: 'simulation', component: () => import('../workspace/PageSimulation.vue') },
      { path: 'audit', name: 'audit', component: () => import('../workspace/PageAudit.vue') },
      { path: 'export', name: 'export', component: () => import('../workspace/PageExport.vue') },
      { path: 'interaction', name: 'interaction', component: () => import('../workspace/PageInteraction.vue') },
      { path: 'versions', name: 'versions', component: () => import('../workspace/PageVersions.vue') },
      { path: 'cockpit', name: 'cockpit', component: () => import('../workspace/PageCockpit.vue') },
      { path: 'emotion', name: 'emotion', component: () => import('../workspace/PageEmotion.vue') },
      { path: 'research', name: 'research', component: () => import('../workspace/PageResearch.vue') },
      { path: 'vault', name: 'vault', component: () => import('../workspace/PageVault.vue') },
      { path: 'foreshadowing', name: 'foreshadowing', component: () => import('../workspace/PageForeshadowing.vue') },
      { path: 'chapters', name: 'chapters', component: () => import('../workspace/PageChapters.vue') },
      { path: 'drafting', name: 'drafting', component: () => import('../workspace/PageDrafting.vue') },
      { path: 'prism', name: 'prism', component: () => import('../workspace/PagePrism.vue') },
      { path: 'wiki-graph', name: 'wiki-graph', component: () => import('../workspace/PageWikiGraph.vue') },
    ]
  },
  // Legacy route — redirect to workspace
  {
    path: '/process/:projectId',
    redirect: to => `/project/${to.params.projectId}/data-source`
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

export default router
