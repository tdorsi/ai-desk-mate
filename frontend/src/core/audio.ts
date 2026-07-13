/**
 * Audio playback and RMS-based lip sync module.
 *
 * Data flow (see ChatPanel.vue for the WebSocket side):
 *   backend TTS → base64 MP3 chunks over WebSocket → accumulated until
 *   `audio_done` → decoded into a Blob → played through an <audio> element
 *   routed into the Web Audio graph:
 *
 *     MediaElementSourceNode → AnalyserNode → GainNode → destination
 *
 *   While playback is active, a requestAnimationFrame loop reads the
 *   analyser's *time-domain* samples, computes the RMS level, and feeds a
 *   normalized 0..1 value to the lip sync callback (AvatarView wires that to
 *   live2dRenderer.setMouthOpen → ParamMouthOpenY).
 *
 * Why time-domain RMS instead of getByteFrequencyData:
 *   The previous implementation averaged the *frequency-magnitude* bins,
 *   which is dominated by spectral distribution rather than loudness and
 *   produced tiny, near-constant values (mouth never visibly moved). True
 *   RMS over time-domain samples tracks perceived volume directly.
 *
 * Fixes in this revision (the scaffolded version never worked in practice):
 *   1. Time-domain RMS (above) with adaptive gain so speech maps to a
 *      useful 0..1 range regardless of TTS output level.
 *   2. The rAF loop previously killed itself: it read `isPlaying` which was
 *      only set *after* play() resolved, and the "ended" handler set
 *      isPlaying=false without cancelling the frame — leaving a stale
 *      animationFrame id that blocked every later startLipSync() call.
 *      The loop now runs while the audio element itself reports playback,
 *      and start/stop are driven by the element's play/ended/pause events.
 *   3. Mouth reliably closes on end/stop/error (callback fired with 0).
 *   4. The AudioContext is resumed on each playback attempt — a suspended
 *      context (autoplay policy) silently produced all-zero analyser data.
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
  private timeDomainData: Float32Array<ArrayBuffer> | null = null;
  private currentObjectUrl: string | null = null;

  constructor() {
    this.initAudioElement();
  }

  private initAudioElement(): void {
    this.audioElement = new Audio();

    // Lip sync lifecycle is tied to the element's actual playback state so
    // the analysis loop can never outlive (or miss) real audio.
    this.audioElement.addEventListener("play", () => {
      this.isPlaying = true;
      this.startLipSync();
    });

    this.audioElement.addEventListener("ended", () => {
      this.isPlaying = false;
      this.stopLipSync();
      this.releaseObjectUrl();
      this.playNextInQueue();
    });

    this.audioElement.addEventListener("pause", () => {
      // Covers programmatic stop() and any external pause.
      if (this.audioElement && this.audioElement.ended) return; // "ended" handles it
      this.isPlaying = false;
      this.stopLipSync();
    });

    this.audioElement.addEventListener("error", () => {
      console.error("[Audio] Element error:", this.audioElement?.error);
      this.isPlaying = false;
      this.stopLipSync();
      this.releaseObjectUrl();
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
    // 2048-sample window (~46ms at 44.1kHz) is a good RMS window for speech.
    this.analyser.fftSize = 2048;
    this.analyser.smoothingTimeConstant = 0.5;
    this.timeDomainData = new Float32Array(new ArrayBuffer(this.analyser.fftSize * 4));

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
   * If nothing is playing, playback starts immediately.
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

    // Detect the container from magic bytes so both Edge/ElevenLabs (MP3) and
    // Piper (WAV) play correctly. WAV files start with the ASCII tag "RIFF".
    const isWav =
      combined.length >= 4 &&
      combined[0] === 0x52 && // R
      combined[1] === 0x49 && // I
      combined[2] === 0x46 && // F
      combined[3] === 0x46; //  F
    const blob = new Blob([combined], { type: isWav ? "audio/wav" : "audio/mpeg" });
    this.releaseObjectUrl();
    this.currentObjectUrl = URL.createObjectURL(blob);

    void this.playAudioUrl(this.currentObjectUrl);
  }

  /**
   * Play audio from a URL through the analyser graph.
   */
  private async playAudioUrl(url: string): Promise<void> {
    if (!this.audioElement) return;

    await this.initialize();

    // A suspended AudioContext yields silent output AND all-zero analyser
    // data, so resume must succeed before playback for lip sync to work.
    if (this.audioContext?.state === "suspended") {
      try {
        await this.audioContext.resume();
      } catch (e) {
        console.warn("[Audio] AudioContext resume failed:", e);
      }
    }

    this.audioElement.src = url;

    try {
      await this.audioElement.play();
      // The element's "play" event has already set isPlaying and started
      // the lip sync loop at this point.
    } catch (e) {
      console.error("[Audio] Playback error:", e);
      this.isPlaying = false;
      this.stopLipSync();
    }
  }

  /**
   * Play the next batch of queued chunks (all currently queued chunks are
   * combined into one utterance).
   */
  private playNextInQueue(): void {
    if (this.audioQueue.length === 0) return;
    const chunks = this.audioQueue.splice(0);
    this.playAccumulatedAudio(chunks);
  }

  /**
   * Start the lip sync animation loop.
   *
   * Each frame: read time-domain samples → RMS → normalize → callback.
   * The loop self-terminates when the audio element stops playing, and
   * always leaves the mouth closed (callback(0)) on exit.
   */
  private startLipSync(): void {
    if (this.animationFrame !== null) return; // already running

    // Adaptive normalization: track the peak RMS of the current utterance
    // so quiet TTS voices still open the mouth. Floor prevents noise from
    // being amplified into jitter.
    let peakRms = 0.08;

    const update = () => {
      const el = this.audioElement;
      const stillPlaying = !!el && !el.paused && !el.ended;

      if (!stillPlaying || !this.analyser || !this.timeDomainData) {
        this.animationFrame = null;
        this.lipSyncCallback?.(0); // close mouth
        return;
      }

      // True RMS over the time-domain window (samples are -1..1 floats).
      this.analyser.getFloatTimeDomainData(this.timeDomainData);
      let sum = 0;
      for (let i = 0; i < this.timeDomainData.length; i++) {
        const s = this.timeDomainData[i];
        sum += s * s;
      }
      const rms = Math.sqrt(sum / this.timeDomainData.length);

      peakRms = Math.max(peakRms, rms);

      // Normalize against the utterance peak, gate out background noise,
      // and shape with a soft curve for more natural articulation.
      const gated = rms < 0.01 ? 0 : rms;
      const normalized = Math.min(1, gated / peakRms);
      const mouthValue = Math.pow(normalized, 0.6); // lift mid-range values

      this.lipSyncCallback?.(mouthValue);

      this.animationFrame = requestAnimationFrame(update);
    };

    this.animationFrame = requestAnimationFrame(update);
  }

  /**
   * Stop the lip sync animation loop and close the mouth.
   */
  private stopLipSync(): void {
    if (this.animationFrame !== null) {
      cancelAnimationFrame(this.animationFrame);
      this.animationFrame = null;
    }
    this.lipSyncCallback?.(0);
  }

  private releaseObjectUrl(): void {
    if (this.currentObjectUrl) {
      URL.revokeObjectURL(this.currentObjectUrl);
      this.currentObjectUrl = null;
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
    this.releaseObjectUrl();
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
      void this.audioContext.close();
      this.audioContext = null;
    }
  }
}

// Singleton instance
export const audioManager = new AudioManager();
