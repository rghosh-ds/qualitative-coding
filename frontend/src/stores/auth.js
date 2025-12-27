import { defineStore } from 'pinia'
import { onAuthStateChanged, signInWithPopup, signOut as fbSignOut } from 'firebase/auth'
import { auth, googleProvider } from '../auth/firebase'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    ready: false,
    user: null,
    idToken: null,
    error: null,
  }),
  getters: {
    isAuthed: (s) => !!s.user,
  },
  actions: {
    init() {
      if (this._unsub) return
      this._readyPromise = new Promise((resolve) => {
        this._resolveReady = resolve
      })

      this._unsub = onAuthStateChanged(auth, async (user) => {
        this.user = user
        this.error = null

        if (user) {
          this.idToken = await user.getIdToken()
        } else {
          this.idToken = null
        }

        if (!this.ready) {
          this.ready = true
          this._resolveReady?.()
        }
      })
    },

    async whenReady() {
      if (this.ready) return
      this.init()
      await (this._readyPromise || Promise.resolve())
    },

    async signInWithGoogle() {
      this.error = null
      const result = await signInWithPopup(auth, googleProvider)
      this.user = result.user
      this.idToken = await result.user.getIdToken()
    },

    async refreshToken(force = false) {
      if (!this.user) return null
      this.idToken = await this.user.getIdToken(force)
      return this.idToken
    },

    async signOut() {
      await fbSignOut(auth)
      this.user = null
      this.idToken = null
    },
  },
})

