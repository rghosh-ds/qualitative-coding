<template>
  <v-app-bar title="Qualitative Coder" color="surface" density="comfortable" flat>
    <template #append>
      <div v-if="auth.isAuthed" class="d-flex align-center ga-3">
        <div class="text-caption text-medium-emphasis">{{ auth.user?.email }}</div>
        <v-btn variant="tonal" color="primary" @click="logout">Sign out</v-btn>
      </div>
      <v-btn v-else variant="tonal" color="primary" to="/login">Login</v-btn>
    </template>
  </v-app-bar>
</template>

<script setup>
import { useAuthStore } from '../stores/auth'
import { useRouter } from 'vue-router'

const auth = useAuthStore()
const router = useRouter()

async function logout() {
  await auth.signOut()
  router.push('/login')
}
</script>
