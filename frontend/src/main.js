import { createApp } from 'vue'
import { createPinia } from 'pinia'

import '@fontsource/inter/index.css'
import './styles/main.css'

import '@mdi/font/css/materialdesignicons.css'

import App from './App.vue'
import { router } from './router'
import { vuetify } from './vuetify'

// Init auth listener before mounting so router guards can rely on it.
import { useAuthStore } from './stores/auth'

const app = createApp(App)
app.use(createPinia())
app.use(vuetify)
app.use(router)

const auth = useAuthStore()
auth.init()

app.mount('#app')
