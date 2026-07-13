/**
 * Microphone capture for voice input.
 *
 * Records from the default input device via MediaRecorder and returns the
 * recorded audio as a Blob (typically WebM/Opus in Chromium/WebView2). The blob
 * is POSTed to the backend's /api/transcribe endpoint, which decodes it with
 * ffmpeg and runs Whisper. Requires microphone permission (the OS/webview
 * prompts on first use).
 */
export class MicRecorder {
  private mediaRecorder: MediaRecorder | null = null;
  private chunks: Blob[] = [];
  private stream: MediaStream | null = null;

  get recording(): boolean {
    return this.mediaRecorder?.state === "recording";
  }

  /** Request the mic and start recording. Throws if permission is denied. */
  async start(): Promise<void> {
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    this.chunks = [];
    this.mediaRecorder = new MediaRecorder(this.stream);
    this.mediaRecorder.ondataavailable = (e) => {
      if (e.data.size > 0) this.chunks.push(e.data);
    };
    this.mediaRecorder.start();
  }

  /** Stop recording and resolve with the recorded audio blob. */
  async stop(): Promise<Blob> {
    return new Promise((resolve) => {
      const mr = this.mediaRecorder;
      if (!mr) {
        resolve(new Blob());
        return;
      }
      mr.onstop = () => {
        const blob = new Blob(this.chunks, { type: mr.mimeType || "audio/webm" });
        this.cleanup();
        resolve(blob);
      };
      mr.stop();
    });
  }

  private cleanup(): void {
    this.stream?.getTracks().forEach((t) => t.stop());
    this.stream = null;
    this.mediaRecorder = null;
  }
}
