/**
 * Audio playback and RMS-based lip sync module.
 * 
 * Handles streaming audio playback from base64 chunks and provides
 * real-time volume (RMS) analysis for driving the avatar's mouth parameter.
 */

export type LipSyncCallback = (volume: number) => void;

export class AudioManager {
  private audioContext: AudioContext | null = null;
  private analyser: AnalyserNode | null = null;
  private gainNode: GainNode | null = null;
  private sourceNode: MediaElementAudioSourceNode | null = null;
  private audioElement: HTMLAudioElement | null = null;
  private animationFrame: number | null = null;
  private lipSyncCallback: LipSyncCallback | null = null;
  private audioQueue: string[] = [];
  private isPlaying = false;
  private dataArray: Uint8Array | null = null;

  constructor() {
    this.initAudioElement();
  }

  private initAudioElement(): void {
    this.audioElement = new Audio();
    this.audioElement.addEventListener("ended", () => {
      this.isPlaying = false;
      this.playNextInQueue();
    });
  }

  /**
   * Initialize the Web Audio API context and analyser.
   * Must be called after a user gesture (browser autoplay policy).
   */
  async initialize(): Promise<void> {
    if (this.audioContext) return;

    this.audioContext = new AudioContext();
    this.analyser = this.audioContext.createAnalyser();
    this.analyser.fftSize = 256;
    this.analyser.smoothingTimeConstant = 0.5;
    this.dataArray = new Uint8Array(this.analyser.frequencyBinCount);

    this.gainNode = this.audioContext.createGain();
    this.gainNode.connect(this.audioContext.destination);
    this.analyser.connect(this.gainNode);

    if (this.audioElement) {
      this.sourceNode = this.audioContext.createMediaElementSource(this.audioElement);
      this.sourceNode.connect(this.analyser);
    }
  }

  /**
   * Set the callback for lip sync volume updates.
   */
  setLipSyncCallback(callback: LipSyncCallback): void {
    this.lipSyncCallback = callback;
  }

  /**
   * Add audio data (base64 encoded MP3) to the playback queue.
   */
  addAudioChunk(base64Data: string): void {
    this.audioQueue.push(base64Data);
    if (!this.isPlaying) {
      this.playNextInQueue();
    }
  }

  /**
   * Play all accumulated audio chunks as a single audio blob.
   */
  playAccumulatedAudio(base64Chunks: string[]): void {
    if (base64Chunks.length === 0) return;

    // Combine all base64 chunks into a single blob
    const binaryParts: Uint8Array[] = base64Chunks.map((chunk) => {
      const binary = atob(chunk);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i++) {
        bytes[i] = binary.charCodeAt(i);
      }
      return bytes;
    });

    const totalLength = binaryParts.reduce((sum, part) => sum + part.length, 0);
    const combined = new Uint8Array(totalLength);
    let offset = 0;
    for (const part of binaryParts) {
      combined.set(part, offset);
      offset += part.length;
    }

    const blob = new Blob([combined], { type: "audio/mpeg" });
    const url = URL.createObjectURL(blob);

    this.playAudioUrl(url);
  }

  /**
   * Play audio from a URL.
   */
  private async playAudioUrl(url: string): Promise<void> {
    if (!this.audioElement) return;

    await this.initialize();

    if (this.audioContext?.state === "suspended") {
      await this.audioContext.resume();
    }

    this.audioElement.src = url;
    this.isPlaying = true;

    try {
      await this.audioElement.play();
      this.startLipSync();
    } catch (e) {
      console.error("[Audio] Playback error:", e);
      this.isPlaying = false;
    }
  }

  /**
   * Play the next audio chunk in the queue.
   */
  private playNextInQueue(): void {
    if (this.audioQueue.length === 0) {
      this.stopLipSync();
      return;
    }

    // Combine all queued chunks into one
    const chunks = this.audioQueue.splice(0);
    this.playAccumulatedAudio(chunks);
  }

  /**
   * Start the lip sync animation loop.
   */
  private startLipSync(): void {
    if (this.animationFrame !== null) return;

    const update = () => {
      if (!this.analyser || !this.dataArray) return;

      this.analyser.getByteFrequencyData(this.dataArray);

      // Calculate RMS volume (normalized 0-1)
      let sum = 0;
      for (let i = 0; i < this.dataArray.length; i++) {
        sum += this.dataArray[i] * this.dataArray[i];
      }
      const rms = Math.sqrt(sum / this.dataArray.length) / 255;

      // Apply smoothing and scaling for natural mouth movement
      const mouthValue = Math.min(1.0, rms * 2.5);

      if (this.lipSyncCallback) {
        this.lipSyncCallback(mouthValue);
      }

      if (this.isPlaying) {
        this.animationFrame = requestAnimationFrame(update);
      }
    };

    this.animationFrame = requestAnimationFrame(update);
  }

  /**
   * Stop the lip sync animation loop.
   */
  private stopLipSync(): void {
    if (this.animationFrame !== null) {
      cancelAnimationFrame(this.animationFrame);
      this.animationFrame = null;
    }
    // Smoothly close mouth
    if (this.lipSyncCallback) {
      this.lipSyncCallback(0);
    }
  }

  /**
   * Stop all audio playback.
   */
  stop(): void {
    this.audioQueue = [];
    this.isPlaying = false;
    if (this.audioElement) {
      this.audioElement.pause();
      this.audioElement.currentTime = 0;
    }
    this.stopLipSync();
  }

  /**
   * Set playback volume (0-1).
   */
  setVolume(volume: number): void {
    if (this.gainNode) {
      this.gainNode.gain.value = Math.max(0, Math.min(1, volume));
    }
  }

  /**
   * Check if audio is currently playing.
   */
  get playing(): boolean {
    return this.isPlaying;
  }

  /**
   * Clean up resources.
   */
  dispose(): void {
    this.stop();
    if (this.audioContext) {
      this.audioContext.close();
      this.audioContext = null;
    }
  }
}

// Singleton instance
export const audioManager = new AudioManager();
