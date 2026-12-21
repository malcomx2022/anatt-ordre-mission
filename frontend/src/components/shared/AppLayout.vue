<script setup lang="ts">
import AppSidebar from './AppSidebar.vue'
import AppTopBar from './AppTopBar.vue'

defineProps<{
  title: string
  subtitle?: string
}>()
</script>

<template>
  <div class="min-h-screen bg-gray-50">
    <!-- Barre tricolore fixe en haut de page (vert · or · rouge) -->
    <div class="fixed top-0 left-0 right-0 h-1 flex z-[60]" aria-hidden="true">
      <div class="flex-1 bg-benin-green"></div>
      <div class="flex-1 bg-gold-400"></div>
      <div class="flex-1 bg-benin-red"></div>
    </div>

    <AppSidebar />
    <!-- Sous `lg` le menu est un tiroir : le contenu prend toute la largeur. -->
    <main class="lg:ml-64 pt-1 min-h-screen min-w-0">
      <AppTopBar :title="title" :subtitle="subtitle">
        <template #actions>
          <slot name="header-actions" />
        </template>
      </AppTopBar>
      <div class="p-4 sm:p-6">
        <slot />
      </div>
    </main>
  </div>
</template>
