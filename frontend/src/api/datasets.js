import { api } from './client'

export async function listDatasets(projectId) {
  const { data } = await api.get(`/projects/${projectId}/datasets`)
  return data
}

export async function uploadDataset(projectId, file) {
  const form = new FormData()
  form.append('file', file)
  const { data } = await api.post(`/projects/${projectId}/datasets`, form)
  return data
}

