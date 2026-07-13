<script setup lang="ts">
import { ref, watch, onMounted } from "vue";
import { wsClient } from "../core/websocket";

const emit = defineEmits<{
  (e: "close"): void;
}>();

// Settings state
const llmProvider = ref("openai");
const llmModel = ref("gpt-4o-mini");
const llmBaseUrl = ref("");
const ttsProvider = ref("edge_tts");
const ttsVoice = ref("en-US-AvaNeural");
const persona = ref("default");
const temperature = ref(0.8);

// Available options
const personas = ref<{ name: string; display_name: string }[]>([]);
const ttsVoices = ref<{ id: string; name: string }[]>([]);

// llama.cpp connection check
const llmHealth = ref<"idle" | "checking" | "ok" | "fail">("idle");
const DEFAULT_LOCAL_BASE_URL = "http://localhost:8080/v1";

const llmModels = [
  "gpt-4o-mini",
  "gpt-4o",
  "gpt-4-turbo",
  "gpt-3.5-turbo",
  "local-model",
];

onMounted(async () => {
  // Fetch current config
  try {
    const configRes = await fetch("http://localhost:8000/api/config");
    if (configRes.ok) {
      const config = await configRes.json();
      llmProvider.value = config.llm.provider;
      llmModel.value = config.llm.model;
      llmBaseUrl.value = config.llm.base_url || "";
      ttsProvider.value = config.tts.provider;
      ttsVoice.value = config.tts.voice;
      persona.value = config.persona.name;
      temperature.value = config.llm.temperature;
    }
  } catch (e) {
    console.warn("Could not fetch config:", e);
  }

  // Fetch personas
  try {
    const personaRes = await fetch("http://localhost:8000/api/personas");
    if (personaRes.ok) {
      personas.value = await personaRes.json();
    }
  } catch (e) {
    console.warn("Could not fetch personas:", e);
  }

  // Fetch TTS voices for the current provider
  await fetchVoices(ttsProvider.value);
});

async function fetchVoices(provider: string) {
  try {
    const voicesRes = await fetch(
      `http://localhost:8000/api/tts/voices?provider=${encodeURIComponent(provider)}`
    );
    if (voicesRes.ok) {
      ttsVoices.value = await voicesRes.json();
    }
  } catch (e) {
    console.warn("Could not fetch voices:", e);
  }
}

// When the provider changes, load that provider's voices and default the
// selection to its first voice so Apply never sends a foreign voice id.
watch(ttsProvider, async (provider) => {
  await fetchVoices(provider);
  if (ttsVoices.value.length && !ttsVoices.value.some((v) => v.id === ttsVoice.value)) {
    ttsVoice.value = ttsVoices.value[0].id;
  }
});

async function checkLlmHealth() {
  llmHealth.value = "checking";
  const target = llmBaseUrl.value || DEFAULT_LOCAL_BASE_URL;
  try {
    const res = await fetch(
      `http://localhost:8000/api/llm/health?base_url=${encodeURIComponent(target)}`
    );
    const data = await res.json();
    llmHealth.value = data.reachable ? "ok" : "fail";
  } catch (e) {
    console.warn("LLM health check failed:", e);
    llmHealth.value = "fail";
  }
}

function applySettings() {
  const config: Record<string, any> = {
    llm_provider: llmProvider.value,
    llm_model: llmModel.value,
    llm_base_url: llmBaseUrl.value || null,
    tts_provider: ttsProvider.value,
    tts_voice: ttsVoice.value,
    persona: persona.value,
    temperature: temperature.value,
  };

  wsClient.sendConfigUpdate(config);
  emit("close");
}

function resetSettings() {
  llmProvider.value = "openai";
  llmModel.value = "gpt-4o-mini";
  llmBaseUrl.value = "";
  ttsProvider.value = "edge_tts";
  ttsVoice.value = "en-US-AvaNeural";
  persona.value = "default";
  temperature.value = 0.8;
}
</script>

<template>
  <!-- data-no-drag: clicks inside the settings panel must not move the window -->
  <div class="settings-panel" data-no-drag>
    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px;">
      <h3>Settings</h3>
      <button class="toggle-settings" @click="emit('close')" style="position: static; width: 28px; height: 28px; font-size: 14px;">✕</button>
    </div>

    <!-- LLM Provider -->
    <div class="setting-group">
      <label>LLM Provider</label>
      <select v-model="llmProvider">
        <option value="openai">OpenAI (Cloud)</option>
        <option value="llamacpp">llama.cpp (Local)</option>
      </select>
    </div>

    <!-- LLM Model -->
    <div class="setting-group">
      <label>Model</label>
      <select v-model="llmModel">
        <option v-for="model in llmModels" :key="model" :value="model">{{ model }}</option>
      </select>
    </div>

    <!-- Base URL (for local models) -->
    <div class="setting-group" v-if="llmProvider === 'llamacpp'">
      <label>API Base URL</label>
      <input
        v-model="llmBaseUrl"
        type="text"
        placeholder="http://localhost:8080/v1"
      />
      <div style="display: flex; align-items: center; gap: 8px; margin-top: 6px;">
        <button
          class="send-button"
          style="width: auto; padding: 4px 10px; font-size: 12px;"
          :disabled="llmHealth === 'checking'"
          @click="checkLlmHealth"
        >
          {{ llmHealth === "checking" ? "Checking…" : "Test connection" }}
        </button>
        <span v-if="llmHealth === 'ok'" style="color: #34d399; font-size: 12px;">● Reachable</span>
        <span v-else-if="llmHealth === 'fail'" style="color: #f87171; font-size: 12px;">● Not reachable</span>
      </div>
    </div>

    <!-- Temperature -->
    <div class="setting-group">
      <label>Temperature: {{ temperature.toFixed(1) }}</label>
      <input
        v-model.number="temperature"
        type="range"
        min="0"
        max="2"
        step="0.1"
        style="width: 100%;"
      />
    </div>

    <!-- TTS Provider -->
    <div class="setting-group">
      <label>TTS Provider</label>
      <select v-model="ttsProvider">
        <option value="edge_tts">Edge TTS (Free)</option>
        <option value="elevenlabs">ElevenLabs</option>
        <option value="piper">Piper (Local)</option>
      </select>
    </div>

    <!-- TTS Voice -->
    <div class="setting-group">
      <label>Voice</label>
      <select v-model="ttsVoice">
        <option v-for="voice in ttsVoices" :key="voice.id" :value="voice.id">
          {{ voice.name }}
        </option>
      </select>
    </div>

    <!-- Persona -->
    <div class="setting-group">
      <label>Persona</label>
      <select v-model="persona">
        <option v-for="p in personas" :key="p.name" :value="p.name">
          {{ p.display_name }}
        </option>
      </select>
    </div>

    <!-- Action buttons -->
    <div style="display: flex; gap: 8px; margin-top: 20px;">
      <button class="send-button" style="flex: 1;" @click="applySettings">
        Apply
      </button>
      <button class="send-button" style="flex: 1; background: #4b5563;" @click="resetSettings">
        Reset
      </button>
    </div>
  </div>
</template>
