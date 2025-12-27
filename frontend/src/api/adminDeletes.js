import { api } from './client'

export async function deleteProject(projectId) {
  const { data } = await api.delete(`/projects/${projectId}`)
  return data
}

export async function deleteDataset(projectId, datasetId) {
  const { data } = await api.delete(`/projects/${projectId}/datasets/${datasetId}`)
  return data
}

export async function deleteRun(projectId, runId) {
  const { data } = await api.delete(`/projects/${projectId}/runs/${runId}`)
  return data
}

