import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

import LoginPage from '../pages/LoginPage.vue'
import ProjectsPage from '../pages/ProjectsPage.vue'
import ProjectDetailPage from '../pages/ProjectDetailPage.vue'
import RunDetailPage from '../pages/RunDetailPage.vue'

const routes = [
  { path: '/', redirect: '/projects' },
  { path: '/login', component: LoginPage, meta: { public: true } },
  { path: '/projects', component: ProjectsPage },
  { path: '/projects/:projectId', component: ProjectDetailPage, props: true },
  {
    path: '/projects/:projectId/runs/:runId',
    component: RunDetailPage,
    props: true,
  },
]

export const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  await auth.whenReady()

  if (to.meta.public) {
    if (auth.isAuthed && to.path === '/login') return '/projects'
    return true
  }

  if (!auth.isAuthed) return '/login'
  return true
})

