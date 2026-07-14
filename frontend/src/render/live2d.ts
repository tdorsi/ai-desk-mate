/**
 * Live2D avatar renderer using PixiJS and pixi-live2d-display.
 * 
 * Handles model loading, idle animations, lip sync parameter updates,
 * and expression changes.
 */

import * as PIXI from "pixi.js";
// @ts-ignore - pixi-live2d-display types
// Import the Cubism 4 build (for .moc3/.model3.json models like Hiyori).
// The bare "pixi-live2d-display" entry pulls in the Cubism 2 runtime and
// requires live2d.min.js, which we don't ship. Requires the Cubism 4 Core
// (live2dcubismcore.min.js) to be loaded globally — see index.html.
import { Live2DModel, MotionPreloadStrategy } from "pixi-live2d-display/cubism4";

// Register PIXI to window for pixi-live2d-display
(window as any).PIXI = PIXI;

export interface Live2DRendererOptions {
  canvas: HTMLCanvasElement;
  width: number;
  height: number;
  modelPath: string;
}

export class Live2DRenderer {
  private app: PIXI.Application | null = null;
  private model: any = null;
  private mouthOpenValue = 0;
  private targetMouthValue = 0;
  private idleTimer: number | null = null;
  private isInitialized = false;
  // Resolved once at load: the mouth-open parameter id this model actually
  // has (e.g. "ParamMouthOpenY" for Cubism 4 models like Hiyori).
  private mouthParamId: string | null = null;

  /**
   * Initialize the PixiJS application and load the Live2D model.
   */
  async initialize(options: Live2DRendererOptions): Promise<void> {
    const { canvas, width, height, modelPath } = options;

    // Create PixiJS application
    this.app = new PIXI.Application({
      view: canvas,
      width,
      height,
      backgroundAlpha: 0, // Transparent background
      antialias: true,
      resolution: window.devicePixelRatio || 1,
      autoDensity: true,
    });

    try {
      // Load the Live2D model.
      // autoInteract:false — pixi-live2d-display 0.4.0 wires pointer interaction
      // via Pixi 6's InteractionManager, which Pixi 7 removed (throws
      // "manager.on is not a function"). We drive lip sync manually and don't
      // need focus-follow-cursor for the MVP.
      this.model = await Live2DModel.from(modelPath, {
        motionPreload: MotionPreloadStrategy.IDLE,
        autoInteract: false,
      });

      // Scale and position the model
      this.model.anchor.set(0.5, 0.5);
      this.fitModel(width, height);

      // Add to stage
      this.app.stage.addChild(this.model);

      // Enable automatic idle motion
      this.model.internalModel.motionManager.startRandomMotion("Idle");

      // Resolve the mouth parameter id once (varies between Cubism 2/4
      // models). Doing this at load time avoids per-frame string probing.
      this.mouthParamId = this.resolveMouthParam();
      if (this.mouthParamId) {
        console.log(`[Live2D] Lip sync bound to parameter '${this.mouthParamId}'`);
      } else {
        console.warn("[Live2D] No mouth-open parameter found; lip sync disabled");
      }

      // Apply the mouth value AFTER the model's own motion/parameter update
      // each frame. pixi-live2d-display updates motions in its own ticker
      // callback (added when the model is attached), and idle motions write
      // ParamMouthOpenY too — writing before them meant our value was
      // overwritten every frame, which is why the scaffolded lip sync never
      // visibly moved the mouth. Ticker callbacks run in add-order, so
      // adding ours here (after addChild) guarantees we write last.
      this.app.ticker.add(this.update.bind(this));

      this.isInitialized = true;
      console.log("[Live2D] Model loaded successfully");
    } catch (e) {
      console.error("[Live2D] Failed to load model:", e);
      throw e;
    }
  }

  /**
   * Fit the model within the avatar zone for a portrait / bust framing.
   *
   * Two things have to be right here:
   *
   * 1. Idempotency. In pixi-live2d-display `model.width`/`model.height` reflect
   *    the CURRENT scale, and fitModel runs at init AND on every resize
   *    (window + ResizeObserver, which fires once on observe()). Reading the
   *    already-scaled size and re-deriving scale compounds across calls,
   *    driving scale toward 1.0 and blowing the model up until only the top of
   *    the head shows. Resetting scale to 1 before measuring makes fitModel
   *    idempotent — the same width/height always yields the same fit.
   *
   * 2. Framing. Live2D models store their content centred in their internal
   *    canvas (empty headroom above the head, footroom below the feet), so a
   *    centre anchor (0.5, 0.5) matches where the character actually lives. A
   *    base Math.min fit zoomed by 1.4 gives a portrait/bust shot (legs
   *    cropped at the bottom, which is the intended desk-mate look), and
   *    placing the centre slightly above the zone middle (0.45 * height) sits
   *    the face in the upper portion of the avatar zone.
   */
  private fitModel(width: number, height: number): void {
    if (!this.model) return;

    // Reset scale before measuring so the intrinsic (unscaled) size is used
    // every call — see idempotency note above.
    this.model.scale.set(1);
    const intrinsicWidth = this.model.width || 1;
    const intrinsicHeight = this.model.height || 1;

    // Base fit (neither dimension overflows) zoomed by 1.4 for a portrait /
    // bust framing.
    const scale = Math.min(width / intrinsicWidth, height / intrinsicHeight) * 1.4;

    // Centre anchor matches the centre of the model's internal canvas. Place
    // the centre below the zone middle so the head sits lower with headroom
    // above — at 0.45 the face was flush with the top and idle breathing /
    // fidget motion pushed the eyes out of frame.
    this.model.anchor.set(0.5, 0.5);
    this.model.scale.set(scale);
    this.model.x = width / 2;
    this.model.y = height * 0.6;
  }

  /**
   * Find which mouth-open parameter id this model supports.
   */
  private resolveMouthParam(): string | null {
    try {
      const coreModel = this.model?.internalModel?.coreModel;
      if (!coreModel) return null;
      const candidates = ["ParamMouthOpenY", "PARAM_MOUTH_OPEN_Y", "ParamMouthOpen"];
      for (const param of candidates) {
        const index = coreModel.getParameterIndex?.(param);
        if (typeof index === "number" && index >= 0) {
          return param;
        }
      }
    } catch {
      /* fall through */
    }
    return null;
  }

  /**
   * Update loop called every frame (runs after the model's own motion
   * update — see initialize() for why the ordering matters).
   */
  private update(_delta: number): void {
    if (!this.model || !this.isInitialized || !this.mouthParamId) return;

    // Smooth mouth movement toward the latest RMS-driven target
    const smoothing = 0.3;
    this.mouthOpenValue += (this.targetMouthValue - this.mouthOpenValue) * smoothing;
    // Snap tiny residuals so the mouth fully closes
    if (this.mouthOpenValue < 0.01 && this.targetMouthValue === 0) {
      this.mouthOpenValue = 0;
    }

    try {
      const coreModel = this.model.internalModel.coreModel;
      coreModel.setParameterValueById?.(this.mouthParamId, this.mouthOpenValue);
    } catch {
      // Silently handle parameter errors
    }
  }

  /**
   * Set the mouth open value (0-1) for lip sync.
   */
  setMouthOpen(value: number): void {
    this.targetMouthValue = Math.max(0, Math.min(1, value));
  }

  /**
   * Trigger an expression/motion for an emotion (happy, sad, surprised,
   * thinking, angry — the buckets emitted by the backend's emotion-tag
   * detection).
   *
   * Models with .exp3.json expression files get the expression by name.
   * Models without expressions (e.g. the free Hiyori sample, which ships
   * motions only) fall back to playing a motion so the emotion is still
   * visibly acknowledged.
   */
  setExpression(expression: string): void {
    if (!this.model) return;

    try {
      const settings = this.model.internalModel?.settings;
      const hasExpressions = (settings?.expressions?.length ?? 0) > 0;

      if (hasExpressions) {
        this.model.expression(expression);
        return;
      }

      // No expression files: react with a motion instead. Prefer a group
      // named after the emotion (e.g. "Happy"), fall back to "TapBody",
      // then "Idle", using whatever the model actually defines.
      const motionGroups = Object.keys(
        settings?.motions ?? {}
      );
      const capitalized = expression.charAt(0).toUpperCase() + expression.slice(1);
      const group =
        motionGroups.find((g) => g.toLowerCase() === expression.toLowerCase()) ??
        (motionGroups.includes("TapBody") ? "TapBody" : undefined) ??
        (motionGroups.includes("Tap") ? "Tap" : undefined) ??
        (motionGroups.includes("Idle") ? "Idle" : undefined);
      if (group) {
        console.debug(`[Live2D] Emotion '${expression}' → motion group '${group}' (no expressions in model; tried '${capitalized}')`);
        this.model.motion(group);
      }
    } catch (e) {
      console.warn(`[Live2D] Expression '${expression}' not found`);
    }
  }

  /**
   * Play a motion by group and index.
   */
  playMotion(group: string, index: number = 0): void {
    if (!this.model) return;

    try {
      this.model.motion(group, index);
    } catch (e) {
      console.warn(`[Live2D] Motion '${group}[${index}]' not found`);
    }
  }

  /**
   * Resize the renderer.
   */
  resize(width: number, height: number): void {
    if (!this.app) return;
    this.app.renderer.resize(width, height);
    this.fitModel(width, height);
  }

  /**
   * Check if the renderer is ready.
   */
  get ready(): boolean {
    return this.isInitialized;
  }

  /**
   * Clean up resources.
   */
  dispose(): void {
    if (this.idleTimer !== null) {
      clearInterval(this.idleTimer);
    }
    if (this.app) {
      this.app.destroy(true);
      this.app = null;
    }
    this.model = null;
    this.isInitialized = false;
  }
}

// Singleton instance
export const live2dRenderer = new Live2DRenderer();
