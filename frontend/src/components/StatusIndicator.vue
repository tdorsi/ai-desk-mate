<script setup lang="ts">
defineProps<{
  status: "connected" | "disconnected" | "connecting";
}>();

const statusText: Record<string, string> = {
  connected: "Connected",
  disconnected: "Disconnected",
  connecting: "Connecting...",
};
</script>

<template>
  <div class="status-indicator">
    <span :class="['status-dot', status]"></span>
    <span>{{ statusText[status] }}</span>
  </div>
</template>
