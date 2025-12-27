import { api } from './client'

export async function listRuns(projectId) {
  const { data } = await api.get(`/projects/${projectId}/runs`)
  return data
}

export async function createRun(projectId, datasetId, params) {
  const { data } = await api.post(`/projects/${projectId}/runs`, {
    dataset_id: datasetId,
    params,
  })
  return data
}

export async function getRun(projectId, runId) {
  const { data } = await api.get(`/projects/${projectId}/runs/${runId}`)
  return data
}

