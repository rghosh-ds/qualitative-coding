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

          <v-switch
            v-model="autoDefaults"
            class="mt-3"
            inset
            label="Auto defaults (recommended)"
            density="compact"
          />
          <div class="text-caption text-medium-emphasis" style="margin-top: -6px">
            When enabled, we auto-pick sensible values based on dataset size (fewer, cleaner topics).
          </div>

          <v-text-field
            v-model.number="minTopicSize"
            type="number"
            label="min_topic_size"
            hide-details
            class="mt-3"
            :disabled="autoDefaults"
          />
          <v-text-field
            v-model.number="nrTopics"
            type="number"
            label="nr_topics (optional)"
            hide-details
            class="mt-3"
            :disabled="autoDefaults"
          />

          <v-expansion-panels class="mt-4" variant="accordion">
            <v-expansion-panel>
              <v-expansion-panel-title>Advanced run settings</v-expansion-panel-title>
              <v-expansion-panel-text>
                <!-- Core settings -->
                <div class="d-flex align-center justify-space-between flex-wrap ga-3">
                  <div class="text-subtitle-2">Core</div>
                  <v-btn size="small" variant="text" @click="resetCoreDefaults">Reset</v-btn>
                </div>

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

                <!-- UMAP section -->
                <div class="d-flex align-center justify-space-between flex-wrap ga-3">
                  <div class="text-subtitle-2">UMAP (dimensionality reduction)</div>
                  <div class="d-flex align-center ga-2">
                    <v-switch v-model="enableUmap" label="Enabled" inset hide-details :disabled="autoDefaults" />
                    <v-btn size="small" variant="text" @click="resetUmapDefaults" :disabled="!enableUmap || autoDefaults">Reset</v-btn>
                  </div>
                </div>

                <div v-if="autoDefaults" class="text-caption text-medium-emphasis mt-2">
                  UMAP parameters are auto-tuned based on dataset size.
                </div>

                <div v-else-if="enableUmap" class="mt-2">
                  <v-row dense>
                    <v-col cols="12" md="4">
                      <v-text-field v-model.number="umapNComponents" type="number" label="n_components" hide-details density="compact" />
                    </v-col>
                    <v-col cols="12" md="4">
                      <v-text-field v-model.number="umapNNeighbors" type="number" label="n_neighbors" hide-details density="compact" />
                    </v-col>
                    <v-col cols="12" md="4">
                      <v-text-field v-model.number="umapMinDist" type="number" label="min_dist" hide-details density="compact" />
                    </v-col>
                  </v-row>

                  <v-row dense class="mt-1">
                    <v-col cols="12" md="6">
                      <v-select v-model="umapMetric" :items="umapMetricItems" label="metric" hide-details density="compact" />
                    </v-col>
                    <v-col cols="12" md="6">
                      <v-text-field v-model.number="umapRandomState" type="number" label="random_state" hide-details density="compact" />
                    </v-col>
                  </v-row>

                  <div class="text-caption text-medium-emphasis mt-1">
                    Used for BERTopic clustering and for the scatter plot (true UMAP projection of embeddings).
                  </div>
                </div>
                <div v-else class="text-caption text-medium-emphasis mt-2">
                  UMAP disabled. BERTopic will fall back to a non-UMAP pipeline (may be slower / lower-quality on some datasets).
                </div>

                <v-divider class="my-4" />

                <!-- HDBSCAN section -->
                <div class="d-flex align-center justify-space-between flex-wrap ga-3">
                  <div class="text-subtitle-2">HDBSCAN (clustering)</div>
                  <div class="d-flex align-center ga-2">
                    <v-switch v-model="enableHdbscan" label="Enabled" inset hide-details />
                    <v-btn size="small" variant="text" @click="resetHdbscanDefaults" :disabled="!enableHdbscan">Reset</v-btn>
                  </div>
                </div>

                <div v-if="enableHdbscan" class="mt-2">
                  <v-row dense>
                    <v-col cols="12" md="6">
                      <v-text-field v-model.number="hdbscanMinClusterSize" type="number" label="min_cluster_size" hide-details density="compact" />
                    </v-col>
                    <v-col cols="12" md="6">
                      <v-text-field v-model.number="hdbscanMinSamples" type="number" label="min_samples (optional)" hide-details density="compact" />
                    </v-col>
                  </v-row>

                  <v-row dense class="mt-1">
                    <v-col cols="12" md="6">
                      <v-select v-model="hdbscanMetric" :items="hdbscanMetricItems" label="metric" hide-details density="compact" />
                    </v-col>
                    <v-col cols="12" md="6">
                      <v-select v-model="hdbscanClusterSelectionMethod" :items="hdbscanClusterSelectionMethodItems" label="cluster_selection_method" hide-details density="compact" />
                    </v-col>
                  </v-row>

                  <v-switch v-model="hdbscanPredictionData" label="prediction_data (recommended)" class="mt-2" inset />

                  <div class="text-caption text-medium-emphasis mt-1">
                    Tip: leaving <b>min_samples</b> empty usually works best. Increasing it makes clustering stricter (more noise).
                  </div>
                </div>
                <div v-else class="text-caption text-medium-emphasis mt-2">
                  Custom HDBSCAN disabled. BERTopic will use its built-in defaults.
                </div>

                <v-divider class="my-4" />

                <div class="text-caption text-medium-emphasis">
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

// Use a single computed for the route param everywhere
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

const enableUmap = ref(true)
const enableHdbscan = ref(true)

const umapNComponents = ref(5)
const umapNNeighbors = ref(15)
const umapMinDist = ref(0.0)
const umapMetric = ref('cosine')
const umapRandomState = ref(42)
const umapMetricItems = ['cosine', 'euclidean', 'manhattan']

const hdbscanMinClusterSize = ref(5)
const hdbscanMinSamples = ref(null)
const hdbscanMetric = ref('euclidean')
const hdbscanClusterSelectionMethod = ref('eom')
const hdbscanPredictionData = ref(true)
const hdbscanMetricItems = ['euclidean', 'manhattan', 'cosine']
const hdbscanClusterSelectionMethodItems = ['eom', 'leaf']

const autoDefaults = ref(true)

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

function resetCoreDefaults() {
  embeddingModel.value = 'all-MiniLM-L6-v2'
  zeroshotTopics.value = ''
  zeroshotMinSimilarity.value = 0.3
  includeTextInArtifacts.value = false
  textSnippetMaxChars.value = 220
  autoLabelTopics.value = false
  topicLabelModel.value = 'google/flan-t5-small'
  topicLabelModelCustom.value = ''
}

function resetUmapDefaults() {
  enableUmap.value = true
  umapNComponents.value = 5
  umapNNeighbors.value = 15
  umapMinDist.value = 0.0
  umapMetric.value = 'cosine'
  umapRandomState.value = 42
}

function resetHdbscanDefaults() {
  enableHdbscan.value = true
  hdbscanMinClusterSize.value = 5
  hdbscanMinSamples.value = null
  hdbscanMetric.value = 'euclidean'
  hdbscanClusterSelectionMethod.value = 'eom'
  hdbscanPredictionData.value = true
}

async function createNewRun() {
  error.value = null
  creatingRun.value = true
  try {
    const params = {
      // If autoDefaults is on, backend heuristics decide these
      min_topic_size: autoDefaults.value ? null : minTopicSize.value,
      nr_topics: autoDefaults.value ? null : (nrTopics.value || null),

      embedding_model: embeddingModel.value,
      zeroshot_topics: zeroshotTopics.value || null,
      zeroshot_min_similarity: zeroshotMinSimilarity.value,
      include_text_in_artifacts: includeTextInArtifacts.value,
      text_snippet_max_chars: textSnippetMaxChars.value,
      auto_label_topics: autoLabelTopics.value,
      topic_label_model:
        topicLabelModel.value === 'CUSTOM' ? topicLabelModelCustom.value : topicLabelModel.value,

      // explicit toggles (backend understands these)
      disable_umap: autoDefaults.value ? false : !enableUmap.value,
      disable_hdbscan: !enableHdbscan.value,
    }

    if (!autoDefaults.value && enableUmap.value) {
      params.umap = {
        n_components: umapNComponents.value,
        n_neighbors: umapNNeighbors.value,
        min_dist: umapMinDist.value,
        metric: umapMetric.value,
        random_state: umapRandomState.value,
      }

      // Legacy compatibility
      params.umap_n_neighbors = umapNNeighbors.value
      params.umap_min_dist = umapMinDist.value
      params.umap_metric = umapMetric.value
      params.umap_random_state = umapRandomState.value
    }

    if (enableHdbscan.value) {
      params.hdbscan = {
        min_cluster_size: hdbscanMinClusterSize.value,
        min_samples: hdbscanMinSamples.value === null || hdbscanMinSamples.value === '' ? null : hdbscanMinSamples.value,
        metric: hdbscanMetric.value,
        cluster_selection_method: hdbscanClusterSelectionMethod.value,
        prediction_data: hdbscanPredictionData.value,
      }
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
