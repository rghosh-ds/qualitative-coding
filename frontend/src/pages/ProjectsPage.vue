<template>
  <v-row class="mb-4" align="center">
    <v-col>
      <h1 class="text-h5">Projects</h1>
      <div class="text-body-2 text-medium-emphasis">Max 3 projects per user (enforced by API).</div>
    </v-col>
    <v-col cols="12" md="5">
      <v-text-field v-model="name" label="New project name" hide-details />
    </v-col>
    <v-col cols="12" md="2">
      <v-btn block color="primary" @click="create" :loading="creating" :disabled="!name">Create</v-btn>
    </v-col>
  </v-row>

  <v-alert v-if="error" type="error" class="mb-4">{{ error }}</v-alert>

  <v-expansion-panels class="mb-4" variant="accordion">
    <v-expansion-panel>
      <v-expansion-panel-title>Connection Test</v-expansion-panel-title>
      <v-expansion-panel-text>
        <div class="text-body-2 text-medium-emphasis">
          Use these to verify: API reachable (health) and Firebase Bearer token auth (me).
        </div>

        <div class="d-flex ga-3 mt-3 flex-wrap">
          <v-btn variant="tonal" @click="testHealth" :loading="testingHealth">
            Test /health
          </v-btn>
          <v-btn variant="tonal" @click="testMe" :loading="testingMe">
            Test /me
          </v-btn>
        </div>

        <v-alert v-if="testError" type="error" class="mt-3">{{ testError }}</v-alert>

        <div v-if="testResult" class="mt-3">
          <div class="text-caption text-medium-emphasis">Result</div>
          <pre style="white-space: pre-wrap">{{ JSON.stringify(testResult, null, 2) }}</pre>
        </div>
      </v-expansion-panel-text>
    </v-expansion-panel>
  </v-expansion-panels>

  <v-card>
    <v-list>
      <v-list-item
        v-for="p in projects"
        :key="p.id"
        :title="p.name"
        :subtitle="p.id"
        :to="`/projects/${p.id}`"
      >
        <template #append>
          <v-btn
            size="small"
            variant="text"
            color="error"
            @click.prevent="removeProject(p.id)"
            :loading="deletingProjectId === p.id"
          >
            Delete
          </v-btn>
        </template>
      </v-list-item>
      <v-list-item v-if="!loading && projects.length === 0" title="No projects yet" />
    </v-list>
  </v-card>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { listProjects, createProject } from '../api/projects'
import { api } from '../api/client'
import { deleteProject } from '../api/adminDeletes'

const projects = ref([])
const loading = ref(false)
const creating = ref(false)
const error = ref(null)
const name = ref('')

const testingHealth = ref(false)
const testingMe = ref(false)
const testError = ref(null)
const testResult = ref(null)
const deletingProjectId = ref(null)

async function refresh() {
  loading.value = true
  error.value = null
  try {
    projects.value = await listProjects()
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || String(e)
  } finally {
    loading.value = false
  }
}

async function create() {
  creating.value = true
  error.value = null
  try {
    await createProject(name.value)
    name.value = ''
    await refresh()
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || String(e)
  } finally {
    creating.value = false
  }
}

async function testHealth() {
  testingHealth.value = true
  testError.value = null
  testResult.value = null
  try {
    const { data } = await api.get('/health')
    testResult.value = data
  } catch (e) {
    testError.value = e?.response?.data?.detail || e?.message || String(e)
  } finally {
    testingHealth.value = false
  }
}

async function testMe() {
  testingMe.value = true
  testError.value = null
  testResult.value = null
  try {
    const { data } = await api.get('/me')
    testResult.value = data
  } catch (e) {
    testError.value = e?.response?.data?.detail || e?.message || String(e)
  } finally {
    testingMe.value = false
  }
}

async function removeProject(projectId) {
  const ok = confirm('Delete this project? This will also delete its datasets and runs.')
  if (!ok) return

  deletingProjectId.value = projectId
  error.value = null
  try {
    await deleteProject(projectId)
    await refresh()
  } catch (e) {
    error.value = e?.response?.data?.detail || e?.message || String(e)
  } finally {
    deletingProjectId.value = null
  }
}

onMounted(refresh)
</script>
