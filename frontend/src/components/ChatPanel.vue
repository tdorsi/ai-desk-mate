<script setup lang="ts">
import { ref, nextTick, onMounted, onUnmounted, watch } from "vue";
import { wsClient } from "../core/websocket";
import { audioManager } from "../core/audio";

interface Message {
  role: "user" | "assistant" | "system";
  content: string;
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
        {{ msg.content }}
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
        :disabled="!connected || isGenerating || !inputText.trim()"
        @click="sendMessage"
      >
        Send
      </button>
    </div>
  </div>
</template>
