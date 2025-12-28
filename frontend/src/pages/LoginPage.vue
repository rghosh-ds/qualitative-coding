<template>
  <v-card class="mx-auto" max-width="520">
    <v-card-title>Sign in</v-card-title>
    <v-card-text>
      <p class="text-body-2 text-medium-emphasis">
        Sign in with Google. Your browser will obtain a Firebase ID token, which is sent to the API as a Bearer token.
      </p>
      <v-alert v-if="auth.error" type="error" class="mt-4">{{ auth.error }}</v-alert>
    </v-card-text>
    <v-card-actions>
      <v-spacer />
       <GoogleSignInButton @click="login" :loading="loading" />
    </v-card-actions>
  </v-card>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import GoogleSignInButton from '../components/GoogleSignInButton.vue'

const auth = useAuthStore()
const router = useRouter()
const loading = ref(false)

async function login() {
  loading.value = true
  try {
    await auth.signInWithGoogle()
    router.push('/projects')
  } catch (e) {
    auth.error = e?.message || String(e)
  } finally {
    loading.value = false
  }
}
</script>
