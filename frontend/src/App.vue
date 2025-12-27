<template>
  <v-app>
    <NavBar />
    <v-main>
      <v-container class="py-8" style="max-width: 1100px">
        <router-view />
      </v-container>
    </v-main>
  </v-app>
</template>

<script setup>
import NavBar from './components/NavBar.vue'
</script>
