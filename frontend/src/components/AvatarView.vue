<script setup lang="ts">
import { ref, onMounted, onUnmounted } from "vue";
import { live2dRenderer } from "../render/live2d";
import { audioManager } from "../core/audio";
import { wsClient } from "../core/websocket";

const canvasRef = ref<HTMLCanvasElement | null>(null);
const containerRef = ref<HTMLDivElement | null>(null);
let resizeObserver: ResizeObserver | null = null;

// The path to the Live2D model
// Users should place their model files in src/assets/live2d/
// For testing, we use a sample model path
const MODEL_PATH = "/live2d/hiyori/hiyori_free_t08.model3.json";

onMounted(async () => {
  if (!canvasRef.value || !containerRef.value) return;

  const rect = containerRef.value.getBoundingClientRect();

  try {
    await live2dRenderer.initialize({
      canvas: canvasRef.value,
      width: rect.width,
      height: rect.height,
      modelPath: MODEL_PATH,
    });

    // Connect lip sync: audio volume drives mouth parameter
    audioManager.setLipSyncCallback((volume: number) => {
      live2dRenderer.setMouthOpen(volume);
    });

    // Listen for emotion events from the backend
    wsClient.on("emotion", (msg) => {
      if (msg.data) {
        live2dRenderer.setExpression(msg.data);
      }
    });
  } catch (e) {
    console.error("Failed to initialize Live2D:", e);
  }

  // Handle window resize AND zone resize. The avatar now lives in the
  // top-2/3 .avatar-zone (trading-card layout), so its size can change
  // independently of the window; a ResizeObserver on the container covers
  // both cases.
  window.addEventListener("resize", handleResize);
  if (containerRef.value && "ResizeObserver" in window) {
    resizeObserver = new ResizeObserver(() => handleResize());
    resizeObserver.observe(containerRef.value);
  }
});

onUnmounted(() => {
  window.removeEventListener("resize", handleResize);
  if (resizeObserver) {
    resizeObserver.disconnect();
    resizeObserver = null;
  }
  live2dRenderer.dispose();
});

function handleResize() {
  if (!containerRef.value) return;
  const rect = containerRef.value.getBoundingClientRect();
  live2dRenderer.resize(rect.width, rect.height);
}
</script>

<template>
  <div ref="containerRef" class="avatar-container">
    <canvas ref="canvasRef"></canvas>
  </div>
</template>

<style scoped>
/* Fill the flex .avatar-zone parent completely.
   position: relative (not absolute) keeps this element in the flex flow
   so the zone's height is correctly reported to the ResizeObserver and
   to getBoundingClientRect() at init time. */
.avatar-container {
  position: relative;
  width: 100%;
  height: 100%;
}

canvas {
  width: 100%;
  height: 100%;
  display: block;
}
</style>
