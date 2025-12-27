<template>
  <v-row class="mb-4" align="center">
    <v-col>
      <h1 class="text-h5">Run: {{ runId }}</h1>
      <div class="text-body-2 text-medium-emphasis">Status: {{ run?.status || 'loading…' }}</div>
    </v-col>
    <v-col cols="12" md="3">
      <v-btn block variant="tonal" :to="`/projects/${projectId}`">Back</v-btn>
    </v-col>
  </v-row>

  <v-alert v-if="error" type="error" class="mb-4">{{ error }}</v-alert>

  <v-card v-if="run">
    <v-card-title>Details</v-card-title>
    <v-card-text>
      <div><b>dataset_id:</b> {{ run.dataset_id }}</div>
      <div><b>status:</b> {{ run.status }}</div>
      <div class="mt-2"><b>params:</b></div>
      <pre style="white-space: pre-wrap">{{ JSON.stringify(run.params, null, 2) }}</pre>

      <v-alert v-if="run.status === 'failed'" type="error" class="mt-4">
        {{ run.error || 'Run failed' }}
      </v-alert>

      <template v-if="run.status === 'completed'">
        <v-divider class="my-4" />
        <h3 class="text-h6">Artifacts</h3>

        <h4 class="text-subtitle-1 mt-3">topic_info</h4>
        <pre style="white-space: pre-wrap">{{ JSON.stringify(run.artifacts?.topic_info, null, 2) }}</pre>

        <h4 class="text-subtitle-1 mt-3">assignments</h4>
        <pre style="white-space: pre-wrap">{{ JSON.stringify(run.artifacts?.assignments, null, 2) }}</pre>
      </template>
    </v-card-text>
  </v-card>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { getRun } from '../api/runs'

const props = defineProps({
  projectId: { type: String, required: true },
  runId: { type: String, required: true },
})

const projectId = computed(() => props.projectId)
const runId = computed(() => props.runId)

const run = ref(null)
const error = ref(null)
let timer = null

async function fetchRun() {
  error.value = null
  try {
    run.value = await getRun(projectId.value, runId.value)
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || String(e)
  }
}

function isTerminal(status) {
  return status === 'completed' || status === 'failed'
}

onMounted(async () => {
  await fetchRun()
  timer = setInterval(async () => {
    await fetchRun()
    if (run.value?.status && isTerminal(run.value.status)) {
      clearInterval(timer)
      timer = null
    }
  }, 3000)
})

onBeforeUnmount(() => {
  if (timer) clearInterval(timer)
})
</script>
