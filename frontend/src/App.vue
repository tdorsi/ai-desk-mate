<script setup lang="ts">
import { ref, onMounted, onUnmounted } from "vue";
import AvatarView from "./components/AvatarView.vue";
import ChatPanel from "./components/ChatPanel.vue";
import SettingsPanel from "./components/SettingsPanel.vue";
import StatusIndicator from "./components/StatusIndicator.vue";
import { wsClient } from "./core/websocket";
import { audioManager } from "./core/audio";
import { installWindowDrag, isTauri } from "./core/windowDrag";
import { installAppExit } from "./core/appExit";
import { listen } from "@tauri-apps/api/event";

const showSettings = ref(false);
const isConnected = ref(false);
const connectionStatus = ref<"connected" | "disconnected" | "connecting">("disconnected");

// Cleanup functions for window drag and exit handling (Tauri desktop mode).
let uninstallDrag: (() => void) | null = null;
let uninstallExit: (() => void) | null = null;

onMounted(async () => {
  // Desktop overlay: click-drag anywhere on the avatar/background moves the
  // window; Ctrl+Q (Cmd+Q on macOS) and the tray menu quit cleanly.
  uninstallDrag = installWindowDrag();
  uninstallExit = installAppExit();

  // Tray "Settings" menu item asks us to open the settings panel.
  if (isTauri()) {
    listen("open-settings", () => {
      showSettings.value = true;
    }).catch(() => {});
  }

  // Set up connection status tracking
  wsClient.on("status", (msg) => {
    if (msg.data?.connected !== undefined) {
      isConnected.value = msg.data.connected;
      connectionStatus.value = msg.data.connected
        ? "connected"
        : msg.data.connecting
          ? "connecting"
          : "disconnected";
    }
  });

  // Connect to backend
  connectionStatus.value = "connecting";
  try {
    await wsClient.connect();
  } catch (e) {
    console.warn("Initial connection failed, will retry...");
  }
});

onUnmounted(() => {
  if (uninstallDrag) uninstallDrag();
  if (uninstallExit) uninstallExit();
  wsClient.disconnect();
  audioManager.dispose();
});

function toggleSettings() {
  showSettings.value = !showSettings.value;
}
</script>

<template>
  <div class="app-root">
    <!-- Avatar rendering canvas -->
    <AvatarView />

    <!-- Connection status -->
    <StatusIndicator :status="connectionStatus" />

    <!-- Settings toggle button -->
    <button class="toggle-settings" @click="toggleSettings" title="Settings">
      ⚙
    </button>

    <!-- Settings panel -->
    <SettingsPanel v-if="showSettings" @close="showSettings = false" />

    <!-- Chat panel -->
    <ChatPanel :connected="isConnected" />
  </div>
</template>

<style scoped>
.app-root {
  width: 100%;
  height: 100%;
  position: relative;
}
</style>
