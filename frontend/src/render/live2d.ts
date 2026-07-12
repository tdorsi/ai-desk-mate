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

      // Start the animation loop
      this.app.ticker.add(this.update.bind(this));

      this.isInitialized = true;
      console.log("[Live2D] Model loaded successfully");
    } catch (e) {
      console.error("[Live2D] Failed to load model:", e);
      throw e;
    }
  }

  /**
   * Fit the model within the given dimensions.
   */
  private fitModel(width: number, height: number): void {
    if (!this.model) return;

    const modelWidth = this.model.width;
    const modelHeight = this.model.height;
    const scale = Math.min(width / modelWidth, height / modelHeight) * 0.8;

    this.model.scale.set(scale);
    this.model.x = width / 2;
    this.model.y = height / 2 + (modelHeight * scale * 0.1);
  }

  /**
   * Update loop called every frame.
   */
  private update(delta: number): void {
    if (!this.model || !this.isInitialized) return;

    // Smooth mouth movement
    const smoothing = 0.3;
    this.mouthOpenValue += (this.targetMouthValue - this.mouthOpenValue) * smoothing;

    // Apply mouth parameter
    try {
      const coreModel = this.model.internalModel.coreModel;
      // Try common parameter names
      const mouthParams = ["ParamMouthOpenY", "PARAM_MOUTH_OPEN_Y", "ParamMouthOpen"];
      for (const param of mouthParams) {
        const index = coreModel.getParameterIndex?.(param);
        if (index !== undefined && index >= 0) {
          coreModel.setParameterValueById?.(param, this.mouthOpenValue);
          break;
        }
      }
      // Fallback: try direct parameter setting
      if (coreModel.setParameterValueByIndex) {
        // Mouth open is typically one of the first parameters
        coreModel.setParameterValueById?.("ParamMouthOpenY", this.mouthOpenValue);
      }
    } catch (e) {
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
   * Trigger an expression/motion on the model.
   */
  setExpression(expression: string): void {
    if (!this.model) return;

    try {
      // Try to set expression by name
      this.model.expression(expression);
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
