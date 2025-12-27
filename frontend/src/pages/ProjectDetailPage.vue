<template>
  <v-row class="mb-4" align="center">
    <v-col>
      <h1 class="text-h5">Project: {{ projectId }}</h1>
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
            <v-list-item v-for="d in datasets" :key="d.id" :title="d.id" :subtitle="d.gcs_path" />
            <v-list-item v-if="!loadingDatasets && datasets.length === 0" title="No datasets yet" />
          </v-list>
        </v-card-text>
      </v-card>
    </v-col>

    <v-col cols="12" md="6">
      <v-card>
        <v-card-title>Runs</v-card-title>
        <v-card-text>
          <v-select v-model="selectedDatasetId" :items="datasets.map((d) => d.id)" label="Dataset" hide-details />
          <v-text-field v-model.number="minTopicSize" type="number" label="min_topic_size" hide-details class="mt-3" />
          <v-text-field v-model.number="nrTopics" type="number" label="nr_topics (optional)" hide-details class="mt-3" />

          <v-btn class="mt-3" color="primary" :disabled="!selectedDatasetId" :loading="creatingRun" @click="createNewRun">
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
            />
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

const selectedFile = computed(() => {
  const val = fileModel.value
  if (!val) return null
  if (Array.isArray(val)) return val[0] || null
  return val
})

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
    }
    if (nrTopics.value) params.nr_topics = nrTopics.value

    await createRun(projectId.value, selectedDatasetId.value, params)
    await refreshRuns()
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || String(e)
  } finally {
    creatingRun.value = false
  }
}

onMounted(async () => {
  await Promise.all([refreshDatasets(), refreshRuns()])
})
</script>
