<script setup lang="ts">
import { ref, nextTick, onMounted, onUnmounted, watch } from "vue";
import { wsClient } from "../core/websocket";
import { audioManager } from "../core/audio";
import { MicRecorder } from "../core/mic";

interface Message {
  role: "user" | "assistant" | "system";
  content: string;
}

/**
 * Emotion-tag rendering.
 *
 * The model replies with inline tags like "[giggles]" instead of emoji (see
 * backend/app/core/emotion_tags.py). In the chat display those tags are
 * rendered as subtle styled chips rather than raw bracket text. Parsing
 * splits the message into text/tag segments (no v-html — content stays
 * plain text, so there is no injection risk).
 */
interface Segment {
  type: "text" | "tag";
  value: string;
}

// Mirrors EMOTION_TAG_RE on the backend: 1-3 lowercase words in brackets.
const EMOTION_TAG_RE = /\[([a-z]+(?:[ -][a-z]+){0,2})\]/g;

function segmentMessage(content: string): Segment[] {
  const segments: Segment[] = [];
  let last = 0;
  for (const match of content.matchAll(EMOTION_TAG_RE)) {
    const idx = match.index ?? 0;
    if (idx > last) segments.push({ type: "text", value: content.slice(last, idx) });
    segments.push({ type: "tag", value: match[1] });
    last = idx + match[0].length;
  }
  if (last < content.length) segments.push({ type: "text", value: content.slice(last) });
  return segments;
}

const props = defineProps<{
  connected: boolean;
}>();

const messages = ref<Message[]>([]);
const inputText = ref("");
const isGenerating = ref(false);
const messagesContainer = ref<HTMLDivElement | null>(null);
const currentAssistantMessage = ref("");
const audioChunks = ref<string[]>([]);

// Voice input (mic → /api/transcribe → chat)
const micRecorder = new MicRecorder();
const isRecording = ref(false);
const isTranscribing = ref(false);

onMounted(() => {
  // Handle greeting/status messages
  wsClient.on("status", (msg) => {
    if (msg.data?.message) {
      messages.value.push({ role: "system", content: msg.data.message });
      scrollToBottom();
    }
  });

  // Handle streaming text chunks
  wsClient.on("text_chunk", (msg) => {
    currentAssistantMessage.value += msg.data;
    // Update the last assistant message in place
    const lastMsg = messages.value[messages.value.length - 1];
    if (lastMsg && lastMsg.role === "assistant") {
      lastMsg.content = currentAssistantMessage.value;
    } else {
      messages.value.push({ role: "assistant", content: currentAssistantMessage.value });
    }
    scrollToBottom();
  });

  // Handle text completion
  wsClient.on("text_done", (msg) => {
    currentAssistantMessage.value = "";
  });

  // Handle audio chunks
  wsClient.on("audio_chunk", (msg) => {
    audioChunks.value.push(msg.data);
  });

  // Handle audio completion - play all accumulated audio
  wsClient.on("audio_done", async () => {
    isGenerating.value = false;
    if (audioChunks.value.length > 0) {
      await audioManager.initialize();
      audioManager.playAccumulatedAudio(audioChunks.value);
      audioChunks.value = [];
    }
  });

  // Handle errors
  wsClient.on("error", (msg) => {
    messages.value.push({ role: "system", content: `Error: ${msg.data}` });
    isGenerating.value = false;
    scrollToBottom();
  });
});

function sendMessage() {
  const text = inputText.value.trim();
  if (!text || !props.connected || isGenerating.value) return;

  // Add user message
  messages.value.push({ role: "user", content: text });
  inputText.value = "";
  isGenerating.value = true;
  audioChunks.value = [];

  // Send via WebSocket
  wsClient.sendChat(text);
  scrollToBottom();
}

async function toggleMic() {
  if (!props.connected || isGenerating.value || isTranscribing.value) return;

  // Currently recording → stop, transcribe, and send the transcript as a chat.
  if (isRecording.value) {
    isRecording.value = false;
    isTranscribing.value = true;
    try {
      const blob = await micRecorder.stop();
      const res = await fetch("http://localhost:8000/api/transcribe", {
        method: "POST",
        headers: { "Content-Type": blob.type || "audio/webm" },
        body: blob,
      });
      if (res.ok) {
        const text = ((await res.json()).text || "").trim();
        if (text) {
          inputText.value = text;
          sendMessage();
        }
      }
    } catch (e) {
      console.error("Transcription failed:", e);
    } finally {
      isTranscribing.value = false;
    }
    return;
  }

  // Not recording → request the mic and start.
  try {
    await micRecorder.start();
    isRecording.value = true;
  } catch (e) {
    console.error("Microphone access failed:", e);
    messages.value.push({
      role: "system",
      content: "Microphone unavailable or permission denied.",
    });
    scrollToBottom();
  }
}

function handleKeydown(event: KeyboardEvent) {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    sendMessage();
  }
}

function scrollToBottom() {
  nextTick(() => {
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight;
    }
  });
}

function clearChat() {
  messages.value = [];
  // Also clear on backend
  fetch("http://localhost:8000/api/chat/clear", { method: "POST" }).catch(() => {});
}
</script>

<template>
  <!-- data-no-drag: clicks inside the chat panel must not move the window -->
  <div class="chat-panel" data-no-drag>
    <!-- Messages area -->
    <div ref="messagesContainer" class="chat-messages">
      <div
        v-for="(msg, index) in messages"
        :key="index"
        :class="['message', msg.role]"
      >
        <!-- Assistant messages: render [emotion] tags as subtle chips -->
        <template v-if="msg.role === 'assistant'">
          <template v-for="(seg, i) in segmentMessage(msg.content)" :key="i">
            <span v-if="seg.type === 'tag'" class="emotion-chip">{{ seg.value }}</span>
            <template v-else>{{ seg.value }}</template>
          </template>
        </template>
        <template v-else>{{ msg.content }}</template>
      </div>
      <div v-if="isGenerating && !currentAssistantMessage" class="message system">
        Thinking...
      </div>
    </div>

    <!-- Input area -->
    <div class="chat-input-container">
      <input
        v-model="inputText"
        class="chat-input"
        :placeholder="connected ? 'Type a message...' : 'Connecting...'"
        :disabled="!connected || isGenerating"
        @keydown="handleKeydown"
      />
      <button
        class="send-button"
        :style="isRecording ? 'background: #dc2626;' : ''"
        :disabled="!connected || isGenerating || isTranscribing"
        :title="isRecording ? 'Stop and send' : 'Record voice'"
        @click="toggleMic"
      >
        {{ isRecording ? "⏹" : isTranscribing ? "…" : "🎤" }}
      </button>
      <button
        class="send-button"
        :disabled="!connected || isGenerating || !inputText.trim()"
        @click="sendMessage"
      >
        Send
      </button>
    </div>
  </div>
</template>
