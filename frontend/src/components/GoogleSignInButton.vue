<template>
  <v-btn
    class="google-btn"
    variant="outlined"
    color="white"
    :loading="loading"
    :disabled="disabled"
    @click="$emit('click')"
  >
    <template #prepend>
      <div class="g-icon" aria-hidden="true">
        <svg width="18" height="18" viewBox="0 0 48 48" xmlns="http://www.w3.org/2000/svg">
          <path
            fill="#EA4335"
            d="M24 9.5c3.54 0 6.72 1.22 9.23 3.62l6.9-6.9C35.96 2.3 30.34 0 24 0 14.64 0 6.55 5.38 2.66 13.22l8.03 6.24C12.62 13.44 17.86 9.5 24 9.5z"
          />
          <path
            fill="#4285F4"
            d="M46.14 24.5c0-1.57-.14-3.08-.4-4.5H24v9h12.4c-.54 2.9-2.14 5.36-4.54 7.02l7.02 5.44C42.94 37.78 46.14 31.62 46.14 24.5z"
          />
          <path
            fill="#FBBC05"
            d="M10.69 28.46c-.48-1.43-.75-2.95-.75-4.46s.27-3.03.75-4.46l-8.03-6.24C.93 16.8 0 20.3 0 24s.93 7.2 2.66 10.7l8.03-6.24z"
          />
          <path
            fill="#34A853"
            d="M24 48c6.34 0 11.66-2.1 15.55-5.72l-7.02-5.44c-1.95 1.31-4.45 2.08-8.53 2.08-6.14 0-11.38-3.94-13.31-9.96l-8.03 6.24C6.55 42.62 14.64 48 24 48z"
          />
          <path fill="none" d="M0 0h48v48H0z" />
        </svg>
      </div>
    </template>

    <span class="label">Sign in with Google</span>
  </v-btn>
</template>

<script setup>
defineProps({
  loading: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false },
})

defineEmits(['click'])
</script>

<style scoped>
.google-btn {
  text-transform: none;
  letter-spacing: normal;
  font-weight: 500;
  border-color: rgba(255, 255, 255, 0.16);
  background: rgba(15, 23, 42, 0.35);
  backdrop-filter: blur(8px);
}

.google-btn:hover {
  border-color: rgba(255, 255, 255, 0.28);
}

.g-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.9);
}

.label {
  padding-left: 4px;
}
</style>

