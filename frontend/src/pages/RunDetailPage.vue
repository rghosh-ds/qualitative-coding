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
      <div class="d-flex flex-wrap ga-6">
        <div><b>dataset_id:</b> {{ run.dataset_id }}</div>
        <div><b>status:</b> {{ run.status }}</div>
      </div>

      <v-expansion-panels class="mt-4" variant="accordion">
        <v-expansion-panel>
          <v-expansion-panel-title>Params</v-expansion-panel-title>
          <v-expansion-panel-text>
            <pre style="white-space: pre-wrap; margin: 0">{{ JSON.stringify(run.params, null, 2) }}</pre>
          </v-expansion-panel-text>
        </v-expansion-panel>
      </v-expansion-panels>

      <v-alert v-if="run.status === 'failed'" type="error" class="mt-4">
        <div>{{ run.error || 'Run failed' }}</div>
        <div v-if="run.error_hint" class="text-caption mt-2">{{ run.error_hint }}</div>
        <div v-if="run.error_code" class="text-caption text-medium-emphasis">code: {{ run.error_code }}</div>

        <v-btn
          v-if="canRetryWithMiniLM"
          class="mt-3"
          color="primary"
          variant="tonal"
          :loading="retrying"
          @click="retryWithMiniLM"
        >
          Retry with MiniLM (all-MiniLM-L6-v2)
        </v-btn>
      </v-alert>

      <template v-if="run.status === 'completed'">
        <v-divider class="my-6" />

        <div class="d-flex align-center justify-space-between flex-wrap ga-3">
          <h3 class="text-h6">Artifacts</h3>
          <div class="text-caption text-medium-emphasis">
            schema: {{ run.artifacts?.schema_version || 1 }}
            <span v-if="run.artifacts?.note"> — {{ run.artifacts.note }}</span>
          </div>
        </div>

        <v-alert v-if="run.artifacts?.note" type="info" class="mt-3">
          {{ run.artifacts.note }}
        </v-alert>

        <v-row class="mt-4" align="stretch">
          <v-col cols="12" md="6">
            <v-card variant="tonal">
              <v-card-title class="text-subtitle-1">Topic summary</v-card-title>
              <v-card-text>
                <v-text-field
                  v-model="topicSearch"
                  label="Search topics"
                  density="compact"
                  prepend-inner-icon="mdi-magnify"
                  hide-details
                />

                <v-data-table
                  class="mt-3"
                  :items="topicRows"
                  :headers="topicHeaders"
                  :search="topicSearch"
                  density="compact"
                  hover
                  @click:row="onTopicRowClick"
                />

                <div class="text-caption text-medium-emphasis mt-2">
                  Tip: click a topic row to filter the document table.
                </div>
              </v-card-text>
            </v-card>
          </v-col>

          <v-col cols="12" md="6">
            <v-card variant="tonal">
              <v-card-title class="text-subtitle-1 d-flex align-center justify-space-between">
                <span>Cluster view</span>
                <v-btn size="small" variant="tonal" @click="openPlotModal">
                  Expand
                </v-btn>
              </v-card-title>
              <v-card-text>
                <RunTopicScatter :rows="filteredDocRows" :points="run.artifacts?.doc_points" :height="420" />
                <div class="text-caption text-medium-emphasis mt-2">
                  <template v-if="run.artifacts?.doc_points">True UMAP projection of embeddings (colored by topic).</template>
                  <template v-else>UMAP points not available for this run (older run or too few docs). Showing a fallback view.</template>
                </div>
              </v-card-text>
            </v-card>
          </v-col>
        </v-row>

        <v-card class="mt-6" variant="tonal">
          <v-card-title class="text-subtitle-1">Representative docs</v-card-title>
          <v-card-text>
            <div v-if="representativeTopicItems.length === 0" class="text-body-2 text-medium-emphasis">
              No representative docs available for this run.
            </div>
            <v-expansion-panels v-else variant="accordion">
              <v-expansion-panel v-for="t in representativeTopicItems" :key="t.value">
                <v-expansion-panel-title>
                  {{ t.title }}
                </v-expansion-panel-title>
                <v-expansion-panel-text>
                  <v-list density="compact">
                    <v-list-item v-for="(txt, idx) in t.docs" :key="idx">
                      <v-list-item-title style="white-space: pre-wrap">{{ txt }}</v-list-item-title>
                    </v-list-item>
                  </v-list>
                </v-expansion-panel-text>
              </v-expansion-panel>
            </v-expansion-panels>
          </v-card-text>
        </v-card>

        <v-card class="mt-6" variant="tonal">
          <v-card-title class="text-subtitle-1 d-flex align-center justify-space-between flex-wrap ga-3">
            <span>Documents</span>
            <div class="d-flex align-center ga-3 flex-wrap">
              <v-select
                v-model="topicFilter"
                :items="topicFilterItems"
                label="Topic"
                density="compact"
                hide-details
                style="min-width: 220px"
              />
              <v-text-field
                v-model="docSearch"
                label="Search documents"
                density="compact"
                prepend-inner-icon="mdi-magnify"
                hide-details
                style="min-width: 260px"
              />
            </div>
          </v-card-title>

          <v-card-text>
            <div style="max-height: 520px; overflow: auto">
              <v-data-table
                :headers="docHeaders"
                :items="filteredDocRows"
                :search="docSearch"
                density="compact"
                hover
                items-per-page="50"
              />
            </div>
          </v-card-text>
        </v-card>

        <!-- Fullscreen-ish modal for enlarged plot -->
        <v-dialog v-model="plotDialog" transition="dialog-bottom-transition" max-width="1200">
          <v-card>
            <v-card-title class="d-flex align-center justify-space-between">
              <div class="text-subtitle-1">Cluster view</div>
              <v-btn icon="mdi-close" variant="text" @click="plotDialog = false" />
            </v-card-title>
            <v-divider />
            <v-card-text>
              <RunTopicScatter :rows="filteredDocRows" :points="run.artifacts?.doc_points" :height="780" />
              <div class="text-caption text-medium-emphasis mt-2">
                <template v-if="run.artifacts?.doc_points">True UMAP projection of embeddings (colored by topic).</template>
                <template v-else>UMAP points not available for this run (older run or too few docs). Showing a fallback view.</template>
              </div>
            </v-card-text>
          </v-card>
        </v-dialog>
      </template>
    </v-card-text>
  </v-card>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { getRun, retryRun } from '../api/runs'
import RunTopicScatter from '../components/RunTopicScatter.vue'

const props = defineProps({
  projectId: { type: String, required: true },
  runId: { type: String, required: true },
})

const projectId = computed(() => props.projectId)
const runId = computed(() => props.runId)

const run = ref(null)
const error = ref(null)
let timer = null

const topicFilter = ref('ALL')
const docSearch = ref('')
const topicSearch = ref('')

const docRows = computed(() => {
  const rows = run.value?.artifacts?.document_table
  return Array.isArray(rows) ? rows : []
})

const topicRows = computed(() => {
  const rows = run.value?.artifacts?.topic_info
  return Array.isArray(rows) ? rows : []
})

const topicFilterItems = computed(() => {
  const base = [{ title: 'All topics', value: 'ALL' }]
  const seen = new Set()

  for (const row of docRows.value) {
    const t = Number(row.topic)
    if (!Number.isFinite(t)) continue
    if (seen.has(t)) continue
    seen.add(t)
  }

  const topics = [...seen]
    .sort((a, b) => a - b)
    .map((t) => {
      const name = docRows.value.find((r) => Number(r.topic) === t)?.topic_name
      return { title: `${t}${name ? ` — ${name}` : ''}`, value: String(t) }
    })

  return base.concat(topics)
})

const filteredDocRows = computed(() => {
  const rows = docRows.value
  if (topicFilter.value === 'ALL') return rows
  const t = Number(topicFilter.value)
  return rows.filter((r) => Number(r.topic) === t)
})

const topicHeaders = computed(() => {
  const first = topicRows.value[0]
  if (!first) {
    return [
      { title: 'Topic', key: 'Topic' },
      { title: 'Name', key: 'topic_name' },
      { title: 'Count', key: 'Count' },
    ]
  }

  const keys = Object.keys(first)
  const preferred = ['Topic', 'topic_name', 'CustomName', 'Name', 'Count']
  const chosen = preferred.filter((k) => keys.includes(k))
  const rest = keys.filter((k) => !chosen.includes(k)).slice(0, 4)

  return [...chosen, ...rest].map((k) => ({ title: k, key: k }))
})

const docHeaders = computed(() => {
  const hasText = docRows.value.some((r) => r.text)
  const base = [
    { title: 'Doc', key: 'doc_index', width: 80 },
    { title: 'Topic', key: 'topic' },
    { title: 'Topic name', key: 'topic_name' },
    { title: 'Prob', key: 'probability' },
  ]
  if (hasText) base.push({ title: 'Text', key: 'text' })
  return base
})

function onTopicRowClick(_evt, row) {
  const topicId = row?.item?.Topic
  if (topicId === undefined || topicId === null) return
  topicFilter.value = String(topicId)
}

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

const retrying = ref(false)

const canRetryWithMiniLM = computed(() => {
  return run.value?.status === 'failed' && run.value?.error_code === 'EMBEDDING_MODEL_LOAD_FAILED'
})

async function retryWithMiniLM() {
  retrying.value = true
  error.value = null
  try {
    await retryRun(projectId.value, runId.value, { embedding_model: 'all-MiniLM-L6-v2' })
    await fetchRun()

    // restart polling
    if (timer) clearInterval(timer)
    timer = setInterval(async () => {
      await fetchRun()
      if (run.value?.status && isTerminal(run.value.status)) {
        clearInterval(timer)
        timer = null
      }
    }, 3000)
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || String(e)
  } finally {
    retrying.value = false
  }
}

const plotDialog = ref(false)
function openPlotModal() {
  plotDialog.value = true
}

const representativeTopicItems = computed(() => {
  const map = run.value?.artifacts?.topic_representative_docs
  if (!map || typeof map !== 'object') return []

  const items = []
  const keys = Object.keys(map)
    .map((k) => Number(k))
    .filter((n) => Number.isFinite(n))
    .sort((a, b) => a - b)

  for (const tid of keys) {
    const docs = Array.isArray(map[String(tid)]) ? map[String(tid)] : []
    const name = docRows.value.find((r) => Number(r.topic) === tid)?.topic_name
    items.push({
      value: String(tid),
      title: `${tid}${name ? ` — ${name}` : ''} (${docs.length})`,
      docs,
    })
  }

  return items
})
</script>

