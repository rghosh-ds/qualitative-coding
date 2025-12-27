import { api } from './client'

export async function getProject(projectId) {
  const { data } = await api.get(`/projects/${projectId}`)
  return data
}

