<template>
  <v-row class="mb-4" align="center">
    <v-col>
      <h1 class="text-h5">Project: {{ projectName || projectId }}</h1>
      <div v-if="projectName && projectName !== projectId" class="text-caption text-medium-emphasis">
        {{ projectId }}
      </div>
    </v-col>
    <v-col cols="12" md="3">
      <v-btn block variant="tonal" to="/projects">Back</v-btn>
    </v-col>
  </v-row>

  <v-alert v-if="error" type="error" class="mb-4">{{ error }}</v-alert>

  <v-row>
    <v-col cols="12" md="6">
      <v-card>
        <v-card-title>Datasets</v-card-title>
        <v-card-text>
          <v-file-input
            v-model="fileModel"
            label="Upload CSV"
            accept=".csv,text/csv"
            prepend-icon=""
            hide-details
          />

          <v-btn class="mt-3" color="primary" :loading="uploading" :disabled="!selectedFile" @click="upload">
            Upload
          </v-btn>

          <v-divider class="my-4" />

          <v-list density="compact">
            <v-list-item v-for="d in datasets" :key="d.id" :title="d.name || d.id" :subtitle="d.gcs_path">
              <template #prepend>
                <div class="text-caption text-medium-emphasis" style="min-width: 72px">{{ d.id.slice(0, 8) }}</div>
              </template>
              <template #append>
                <v-btn
                  size="small"
                  variant="text"
                  color="error"
                  @click.prevent="removeDataset(d.id)"
                  :loading="deletingDatasetId === d.id"
                >
                  Delete
                </v-btn>
              </template>
            </v-list-item>
            <v-list-item v-if="!loadingDatasets && datasets.length === 0" title="No datasets yet" />
          </v-list>
        </v-card-text>
      </v-card>
    </v-col>

    <v-col cols="12" md="6">
      <v-card>
        <v-card-title>Runs</v-card-title>
        <v-card-text>
          <v-select
            v-model="selectedDatasetId"
            :items="datasets.map((d) => ({ title: d.name || d.id, value: d.id }))"
            label="Dataset"
            hide-details
          />
          <v-text-field v-model.number="minTopicSize" type="number" label="min_topic_size" hide-details class="mt-3" />
          <v-text-field v-model.number="nrTopics" type="number" label="nr_topics (optional)" hide-details class="mt-3" />

          <v-expansion-panels class="mt-4" variant="accordion">
            <v-expansion-panel>
              <v-expansion-panel-title>Advanced run settings</v-expansion-panel-title>
              <v-expansion-panel-text>
                <v-select
                  v-model="embeddingModel"
                  :items="embeddingModelItems"
                  label="Embedding model (SentenceTransformer)"
                  item-title="title"
                  item-value="value"
                  hide-details
                  density="compact"
                />

                <v-textarea
                  v-model="zeroshotTopics"
                  label="Zero-shot topics (one per line or comma-separated)"
                  auto-grow
                  rows="3"
                  class="mt-3"
                  hide-details
                  density="compact"
                />
                <v-text-field
                  v-model.number="zeroshotMinSimilarity"
                  type="number"
                  label="zeroshot_min_similarity"
                  class="mt-3"
                  hide-details
                  density="compact"
                />

                <v-switch
                  v-model="includeTextInArtifacts"
                  label="Include text snippets in artifacts (bigger payload, nicer UI)"
                  class="mt-3"
                  inset
                />
                <v-text-field
                  v-model.number="textSnippetMaxChars"
                  type="number"
                  label="Text snippet max chars"
                  hide-details
                  density="compact"
                  :disabled="!includeTextInArtifacts"
                />

                <v-switch
                  v-model="autoLabelTopics"
                  label="Auto-label topics with local LLM (requires transformers/torch)"
                  class="mt-3"
                  inset
                />

                <v-select
                  v-model="topicLabelModel"
                  :items="topicLabelModelItems"
                  label="Topic label model"
                  item-title="title"
                  item-value="value"
                  hide-details
                  density="compact"
                  class="mt-2"
                  :disabled="!autoLabelTopics"
                />

                <v-text-field
                  v-if="topicLabelModel === 'CUSTOM'"
                  v-model="topicLabelModelCustom"
                  label="Custom topic label model id"
                  hide-details
                  density="compact"
                  class="mt-2"
                  :disabled="!autoLabelTopics"
                />

                <div class="text-caption text-medium-emphasis mt-1">
                  Tip: <b>google/flan-t5-small</b> is a good lightweight default. Larger models may not fit in small Cloud Run instances.
                </div>

                <v-divider class="my-4" />
                <div class="text-subtitle-2">UMAP plotting params (for the scatter plot)</div>
                <v-row class="mt-1" dense>
                  <v-col cols="12" md="6">
                    <v-text-field
                      v-model.number="umapNNeighbors"
                      type="number"
                      label="umap_n_neighbors"
                      hide-details
                      density="compact"
                    />
                  </v-col>
                  <v-col cols="12" md="6">
                    <v-text-field
                      v-model.number="umapMinDist"
                      type="number"
                      label="umap_min_dist"
                      hide-details
                      density="compact"
                    />
                  </v-col>
                </v-row>

                <div class="text-caption text-medium-emphasis mt-2">
                  Tip: zero-shot topics can be typed naturally (no brackets). Example:<br />
                  Billing<br />
                  Login issues<br />
                  Feature requests
                </div>
              </v-expansion-panel-text>
            </v-expansion-panel>
          </v-expansion-panels>

          <v-btn class="mt-4" color="primary" :disabled="!selectedDatasetId" :loading="creatingRun" @click="createNewRun">
            Create run
          </v-btn>

          <v-divider class="my-4" />

          <v-list density="compact">
            <v-list-item
              v-for="r in runs"
              :key="r.id"
              :title="`${r.id} — ${r.status}`"
              :subtitle="`dataset: ${r.dataset_id}`"
              :to="`/projects/${projectId}/runs/${r.id}`"
            >
              <template #append>
                <v-btn
                  size="small"
                  variant="text"
                  color="error"
                  @click.prevent="removeRun(r.id)"
                  :loading="deletingRunId === r.id"
                >
                  Delete
                </v-btn>
              </template>
            </v-list-item>
            <v-list-item v-if="!loadingRuns && runs.length === 0" title="No runs yet" />
          </v-list>
        </v-card-text>
      </v-card>
    </v-col>
  </v-row>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { listDatasets, uploadDataset } from '../api/datasets'
import { listRuns, createRun } from '../api/runs'
import { deleteDataset, deleteRun } from '../api/adminDeletes'
import { getProject } from '../api/project'

const props = defineProps({
  projectId: { type: String, required: true },
})

const projectId = computed(() => props.projectId)

const error = ref(null)

const datasets = ref([])
const runs = ref([])

const loadingDatasets = ref(false)
const loadingRuns = ref(false)

const fileModel = ref(null)
const uploading = ref(false)

const selectedDatasetId = ref(null)
const creatingRun = ref(false)

const minTopicSize = ref(10)
const nrTopics = ref(null)

const deletingDatasetId = ref(null)
const deletingRunId = ref(null)

const projectName = ref('')

const selectedFile = computed(() => {
  const val = fileModel.value
  if (!val) return null
  if (Array.isArray(val)) return val[0] || null
  return val
})

const embeddingModelItems = [
  { title: 'MiniLM (fast, recommended) — all-MiniLM-L6-v2', value: 'all-MiniLM-L6-v2' },
  { title: 'MiniLM (paraphrase) — paraphrase-MiniLM-L6-v2', value: 'paraphrase-MiniLM-L6-v2' },
  { title: 'MPNet base (heavier) — all-mpnet-base-v2', value: 'all-mpnet-base-v2' },
  { title: 'Qwen3 Embedding 0.6B (heavy) — Qwen/Qwen3-Embedding-0.6B', value: 'Qwen/Qwen3-Embedding-0.6B' },
]

const embeddingModel = ref('all-MiniLM-L6-v2')
const zeroshotTopics = ref('')
const zeroshotMinSimilarity = ref(0.3)

const includeTextInArtifacts = ref(false)
const textSnippetMaxChars = ref(220)

const autoLabelTopics = ref(false)
const topicLabelModel = ref('google/flan-t5-small')
const topicLabelModelCustom = ref('')

const topicLabelModelItems = [
  { title: 'FLAN-T5 Small (recommended) — google/flan-t5-small', value: 'google/flan-t5-small' },
  { title: 'FLAN-T5 Base (heavier) — google/flan-t5-base', value: 'google/flan-t5-base' },
  { title: 'Custom…', value: 'CUSTOM' },
]

const umapNNeighbors = ref(15)
const umapMinDist = ref(0.0)

async function refreshDatasets() {
  loadingDatasets.value = true
  try {
    datasets.value = await listDatasets(projectId.value)
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || String(e)
  } finally {
    loadingDatasets.value = false
  }
}

async function refreshRuns() {
  loadingRuns.value = true
  try {
    runs.value = await listRuns(projectId.value)
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || String(e)
  } finally {
    loadingRuns.value = false
  }
}

async function upload() {
  if (!selectedFile.value) return
  uploading.value = true
  error.value = null
  try {
    await uploadDataset(projectId.value, selectedFile.value)
    fileModel.value = null
    await refreshDatasets()
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || String(e)
  } finally {
    uploading.value = false
  }
}

async function createNewRun() {
  creatingRun.value = true
  error.value = null
  try {
    const params = {
      min_topic_size: minTopicSize.value,
      embedding_model: embeddingModel.value,
      zeroshot_min_similarity: zeroshotMinSimilarity.value,
      umap_n_neighbors: umapNNeighbors.value,
      umap_min_dist: umapMinDist.value,
    }

    if (nrTopics.value) params.nr_topics = nrTopics.value

    if (zeroshotTopics.value && zeroshotTopics.value.trim()) {
      params.zeroshot_topics = zeroshotTopics.value
    }

    if (includeTextInArtifacts.value) {
      params.include_text_in_artifacts = true
      params.text_snippet_max_chars = textSnippetMaxChars.value
    }

    if (autoLabelTopics.value) {
      params.auto_label_topics = true
      params.topic_label_model = topicLabelModel.value === 'CUSTOM' ? topicLabelModelCustom.value : topicLabelModel.value
    }

    await createRun(projectId.value, selectedDatasetId.value, params)
    await refreshRuns()
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || String(e)
  } finally {
    creatingRun.value = false
  }
}

async function removeDataset(datasetId) {
  const ok = confirm('Delete this dataset? This will delete the uploaded file from storage.')
  if (!ok) return

  deletingDatasetId.value = datasetId
  error.value = null
  try {
    await deleteDataset(projectId.value, datasetId)
    // If the deleted dataset was selected, clear selection.
    if (selectedDatasetId.value === datasetId) selectedDatasetId.value = null
    await refreshDatasets()
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || String(e)
  } finally {
    deletingDatasetId.value = null
  }
}

async function removeRun(runId) {
  const ok = confirm('Delete this run?')
  if (!ok) return

  deletingRunId.value = runId
  error.value = null
  try {
    await deleteRun(projectId.value, runId)
    await refreshRuns()
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || String(e)
  } finally {
    deletingRunId.value = null
  }
}

async function refreshProject() {
  try {
    const p = await getProject(projectId.value)
    projectName.value = p?.name || ''
  } catch (e) {
    // non-fatal; fall back to id
    projectName.value = ''
  }
}

onMounted(async () => {
  await Promise.all([refreshProject(), refreshDatasets(), refreshRuns()])
})
</script>
