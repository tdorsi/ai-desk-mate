/**
 * WebSocket client for communicating with the AI Desk Mate backend.
 * Handles connection management, message routing, and reconnection.
 */

export type WSMessageType =
  | "chat"
  | "config_update"
  | "interrupt"
  | "text_chunk"
  | "text_done"
  | "audio_chunk"
  | "audio_done"
  | "emotion"
  | "error"
  | "status";

export interface WSMessage {
  type: WSMessageType;
  data: any;
  metadata?: Record<string, any>;
}

export type MessageHandler = (message: WSMessage) => void;

export class WebSocketClient {
  private ws: WebSocket | null = null;
  private url: string;
  private handlers: Map<WSMessageType, MessageHandler[]> = new Map();
  private reconnectAttempts = 0;
  // Keep retrying indefinitely — a desktop companion should always recover
  // when the backend starts late or restarts, rather than giving up.
  private maxReconnectAttempts = Infinity;
  private reconnectDelay = 1000;
  // Cap the backoff so we keep retrying at a steady cadence instead of
  // drifting to very long waits.
  private maxReconnectDelay = 5000;
  private reconnectTimer: number | null = null;
  private isConnecting = false;
  private shouldReconnect = true;

  constructor(url: string = "ws://localhost:8000/ws") {
    this.url = url;
  }

  /**
   * Connect to the WebSocket server.
   */
  connect(): Promise<void> {
    return new Promise((resolve, reject) => {
      if (this.ws?.readyState === WebSocket.OPEN) {
        resolve();
        return;
      }

      if (this.isConnecting) {
        resolve();
        return;
      }

      this.isConnecting = true;
      this.shouldReconnect = true;

      // We're actively attempting — cancel any pending retry and reflect
      // "connecting" in the UI.
      if (this.reconnectTimer !== null) {
        clearTimeout(this.reconnectTimer);
        this.reconnectTimer = null;
      }
      this.emit("status", { type: "status", data: { connected: false, connecting: true } });

      try {
        this.ws = new WebSocket(this.url);

        this.ws.onopen = () => {
          console.log("[WS] Connected to backend");
          this.isConnecting = false;
          this.reconnectAttempts = 0;
          if (this.reconnectTimer !== null) {
            clearTimeout(this.reconnectTimer);
            this.reconnectTimer = null;
          }
          this.emit("status", { type: "status", data: { connected: true, connecting: false } });
          resolve();
        };

        this.ws.onmessage = (event) => {
          try {
            const message: WSMessage = JSON.parse(event.data);
            this.emit(message.type, message);
          } catch (e) {
            console.error("[WS] Failed to parse message:", e);
          }
        };

        this.ws.onclose = (event) => {
          console.log("[WS] Connection closed:", event.code);
          this.isConnecting = false;
          if (this.shouldReconnect) {
            // scheduleReconnect emits a "connecting" status, keeping the UI in
            // the retrying state instead of flapping to "disconnected".
            this.scheduleReconnect();
          } else {
            this.emit("status", { type: "status", data: { connected: false, connecting: false } });
          }
        };

        this.ws.onerror = (error) => {
          console.error("[WS] Error:", error);
          this.isConnecting = false;
          // Some webviews fire "error" without a following "close" when the
          // initial connection fails (e.g. backend not up yet). Schedule a
          // retry here too — scheduleReconnect is idempotent, so a later
          // "close" won't double it.
          if (this.shouldReconnect) {
            this.scheduleReconnect();
          }
          reject(error);
        };
      } catch (e) {
        this.isConnecting = false;
        reject(e);
      }
    });
  }

  /**
   * Disconnect from the WebSocket server.
   */
  disconnect(): void {
    this.shouldReconnect = false;
    if (this.reconnectTimer !== null) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
    this.emit("status", { type: "status", data: { connected: false, connecting: false } });
  }

  /**
   * Send a chat message to the backend.
   */
  sendChat(message: string): void {
    this.send({ type: "chat", data: message });
  }

  /**
   * Send a configuration update to the backend.
   */
  sendConfigUpdate(config: Record<string, any>): void {
    this.send({ type: "config_update", data: config });
  }

  /**
   * Send an interrupt signal to stop current generation.
   */
  sendInterrupt(): void {
    this.send({ type: "interrupt", data: null });
  }

  /**
   * Register a handler for a specific message type.
   */
  on(type: WSMessageType, handler: MessageHandler): void {
    if (!this.handlers.has(type)) {
      this.handlers.set(type, []);
    }
    this.handlers.get(type)!.push(handler);
  }

  /**
   * Remove a handler for a specific message type.
   */
  off(type: WSMessageType, handler: MessageHandler): void {
    const handlers = this.handlers.get(type);
    if (handlers) {
      const index = handlers.indexOf(handler);
      if (index !== -1) {
        handlers.splice(index, 1);
      }
    }
  }

  /**
   * Check if the WebSocket is connected.
   */
  get isConnected(): boolean {
    return this.ws?.readyState === WebSocket.OPEN;
  }

  private send(message: WSMessage): void {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(message));
    } else {
      console.warn("[WS] Cannot send - not connected");
    }
  }

  private emit(type: WSMessageType, message: WSMessage): void {
    const handlers = this.handlers.get(type);
    if (handlers) {
      handlers.forEach((handler) => handler(message));
    }
  }

  private scheduleReconnect(): void {
    if (!this.shouldReconnect) return;
    // Idempotent: if a retry is already pending, don't schedule another
    // (onerror and onclose can both fire for a single failed attempt).
    if (this.reconnectTimer !== null) return;

    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.error("[WS] Max reconnection attempts reached");
      this.emit("status", { type: "status", data: { connected: false, connecting: false } });
      return;
    }

    this.reconnectAttempts++;
    const delay = Math.min(
      this.reconnectDelay * Math.pow(1.5, this.reconnectAttempts - 1),
      this.maxReconnectDelay
    );
    console.log(`[WS] Reconnecting in ${Math.round(delay)}ms (attempt ${this.reconnectAttempts})`);
    this.emit("status", { type: "status", data: { connected: false, connecting: true } });

    this.reconnectTimer = window.setTimeout(() => {
      this.reconnectTimer = null;
      if (this.shouldReconnect) {
        this.connect().catch(() => {});
      }
    }, delay);
  }
}

// Singleton instance
export const wsClient = new WebSocketClient();
