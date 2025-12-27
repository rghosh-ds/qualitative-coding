import { api } from './client'

export async function listProjects() {
  const { data } = await api.get('/projects')
  return data
}

export async function createProject(name) {
  const { data } = await api.post('/projects', { name })
  return data
}

