# AI Desk Mate: Architecture and Development Plan

## 1. Executive Summary

The "AI Desk Mate" project aims to create a local AI companion featuring a 2D VTuber-style animated avatar, connected to a modular AI brain backend. Designed to reside on the user's desktop, the companion will interact via voice and text, offering a customizable personality, voice, and visual representation. The system architecture prioritizes modularity, local execution capabilities (while supporting cloud APIs for prototyping), and a cross-platform strategy that spans from high-end Windows desktops to edge devices like the Raspberry Pi.

This document outlines the technical architecture, component breakdown, technology stack recommendations, and a phased development roadmap to guide the realization of the AI Desk Mate.

## 2. System Architecture

The AI Desk Mate architecture follows a modular, client-server design pattern. The frontend application (Client) handles the user interface, avatar rendering, and audio playback/recording. The backend service (AI Brain) manages the conversational logic, state, and integrations with Large Language Models (LLMs) and Text-to-Speech (TTS) engines. This separation of concerns ensures that components can be swapped independently.

### Architecture Diagram

```mermaid
graph TD
    subgraph Frontend Client [Tauri Desktop Application]
        UI[User Interface]
        Avatar[Live2D Renderer]
        LipSync[Real-time Lip Sync Engine]
        AudioIO[Audio Capture & Playback]
        
        UI --> Avatar
        AudioIO --> LipSync
        LipSync --> Avatar
    end

    subgraph Backend Service [AI Brain Connector]
        Orchestrator[State & Dialogue Manager]
        Persona[Personality & Config Manager]
        STT[Speech-to-Text Module]
        
        subgraph Provider Abstraction Layer
            LLM_Interface[LLM Provider Interface]
            TTS_Interface[TTS Provider Interface]
        end
    end

    subgraph External Providers
        Local_LLM[llama.cpp / Ollama]
        Cloud_LLM[OpenAI API]
        Local_TTS[Moss TTS / Piper]
        Cloud_TTS[ElevenLabs / Edge TTS]
    end

    Frontend Client <-->|WebSocket / HTTP| Backend Service
    AudioIO -->|Audio Stream| STT
    STT --> Orchestrator
    Orchestrator <--> Persona
    Orchestrator --> LLM_Interface
    Orchestrator --> TTS_Interface
    
    LLM_Interface <--> Local_LLM
    LLM_Interface <--> Cloud_LLM
    TTS_Interface <--> Local_TTS
    TTS_Interface <--> Cloud_TTS
    
    TTS_Interface -->|Audio Stream| AudioIO
```

## 3. Technology Stack Recommendation

Selecting the right technology stack is crucial for achieving the desired balance of performance, cross-platform compatibility, and developer experience.

### Frontend Framework: Tauri 2.0 (Rust + Web Frontend)

For the desktop application, **Tauri 2.0** is the strongly recommended framework over Electron [1]. Tauri utilizes the system's native webview (WebView2 on Windows, WebKit on macOS/Linux) rather than bundling a full Chromium instance. This architectural choice results in significantly smaller bundle sizes (approximately 2.5 MB versus Electron's 85 MB) and drastically lower memory consumption (30-40 MB idle compared to Electron's 200-300 MB) [1]. 

Crucially for a "desk mate" application, Tauri natively supports transparent windows, always-on-top configurations, and click-through functionality, enabling the avatar to float seamlessly on the desktop [2]. Furthermore, Tauri 2.0 introduces mobile support (iOS and Android), aligning perfectly with the project's future platform targets [3].

The web frontend within Tauri should be built using **Vue.js or React**, providing a reactive component structure for the UI overlay and configuration panels.

### Avatar Rendering: PixiJS + pixi-live2d-display

To render the 2D VTuber-style avatar, the combination of **PixiJS** (a fast WebGL 2D rendering engine) and the **pixi-live2d-display** library is the optimal choice [4]. This library provides a unified, high-level API for controlling Live2D models (supporting Cubism 2.1, 3, and 4) directly within the web environment [4]. It handles complex transformations, automatic interactions, and motion playback without requiring deep knowledge of the underlying Live2D SDK internals.

While Inochi2D represents a promising fully open-source alternative, its web runtime is currently less mature, making Live2D the more practical choice for immediate development, given the vast ecosystem of available models [5].

### Real-Time Lip Sync: lipsync-engine

For real-time lip sync from streaming audio, the **lipsync-engine** library is highly recommended [6]. This lightweight (~15KB), zero-dependency library operates natively in the browser using the Web Audio API and AudioWorklets. It performs real-time viseme detection from streaming audio sources (such as TTS output) by analyzing frequency bands, mapping them to standard mouth shapes, and emitting events that can directly drive the Live2D model's mouth parameters [6]. This approach is ideal because it works seamlessly with any TTS provider, whether local or cloud-based, without requiring specialized phoneme data from the API.

### Backend / AI Brain: Python (FastAPI)

The backend service should be implemented in **Python using FastAPI**. Python is the undisputed standard for AI integration, offering the most mature libraries for interacting with local models (llama.cpp python bindings), cloud APIs (OpenAI SDK), and audio processing. FastAPI provides high-performance, asynchronous endpoints and native WebSocket support, which is essential for low-latency streaming of audio and text between the AI Brain and the frontend client.

## 4. Component Breakdown and Data Flow

### The Swappable Provider Pattern

To meet the requirement that all layers (LLM, TTS, Avatar) be swappable, the backend must implement a strict Provider Abstraction Layer. This involves defining abstract base classes (interfaces) for each capability, ensuring the core logic remains agnostic to the specific implementation.

**LLM Provider Interface:**
Must implement a standard `generate_response(prompt, context)` method that yields a stream of text chunks.
- *Implementation 1:* OpenAI Provider (calls `api.openai.com`)
- *Implementation 2:* Llama.cpp Provider (calls local `llama-server` or uses python bindings)

**TTS Provider Interface:**
Must implement a `synthesize_speech(text)` method that yields a stream of audio bytes (e.g., PCM or MP3).
- *Implementation 1:* ElevenLabs Provider (WebSocket streaming API)
- *Implementation 2:* Edge TTS Provider (lightweight cloud option)
- *Implementation 3:* Local TTS Provider (Moss TTS or Piper TTS)

### Live2D Animation and Lip Sync Mechanics

The animation of the 2D avatar relies on manipulating predefined parameters within the Live2D model.

1.  **Idle Animations:** The `pixi-live2d-display` library automatically handles breathing and subtle idle movements defined by the model creator.
2.  **Expressions:** The backend can send emotional state tags (e.g., "happy", "sad") alongside the text response. The frontend maps these tags to specific expression indices in the Live2D model, triggering the corresponding visual change.
3.  **Lip Sync:** As audio streams from the TTS provider, the frontend feeds the audio buffer into the `lipsync-engine` or the built-in `LAppWavFileHandler`. The engine calculates the Root Mean Square (RMS) amplitude or performs frequency analysis to determine the mouth openness value (normalized between 0.0 and 1.0). This value is continuously applied to the Live2D model's `ParamMouthOpenY` parameter on every rendering frame, creating the illusion of speech synchronization [7].

### System Data Flow

The interaction loop follows a precise sequence to minimize perceived latency:

1.  **User Input:** The user speaks into the microphone. The frontend captures the audio and streams it via WebSocket to the backend.
2.  **Transcription:** The backend processes the audio using a Speech-to-Text module (e.g., local Whisper or cloud API) to generate text.
3.  **AI Processing:** The text is passed to the Orchestrator, which retrieves the current conversation history and the selected Persona prompt. The combined context is sent to the active LLM Provider.
4.  **Response Generation:** The LLM Provider begins streaming the text response back to the Orchestrator.
5.  **Speech Synthesis:** As text sentences or clauses complete, the Orchestrator forwards them to the active TTS Provider.
6.  **Audio Streaming:** The TTS Provider streams audio bytes back to the frontend client.
7.  **Animation:** The frontend plays the audio. Simultaneously, the lip-sync engine analyzes the playing audio and updates the Live2D avatar's mouth parameters in real-time.

## 5. Cross-Platform Strategy and Raspberry Pi Considerations

The selection of Tauri and a web-based frontend establishes a strong foundation for cross-platform deployment.

### Desktop (Windows, macOS, Linux)
The primary target, Windows desktop, will utilize the full capabilities of Tauri, providing a seamless, floating desktop pet experience. The same codebase compiles natively for macOS and Linux, utilizing their respective webviews.

### Mobile (iOS, Android)
Tauri 2.0 includes mobile targets. The web frontend will require responsive design adjustments to function as a full-screen application rather than a floating overlay, but the core logic and rendering engine remain identical.

### Edge Devices (Raspberry Pi)
Deploying to a Raspberry Pi presents specific performance challenges. The Raspberry Pi 5 features a VideoCore VII GPU, which provides adequate but limited WebGL performance [8]. Running a full desktop environment with a transparent overlay may cause frame drops.

**Raspberry Pi Strategy:**
1.  **Kiosk Mode:** Instead of a floating desktop pet, the Pi implementation should run the Tauri application (or a bare Chromium browser pointing to the local backend) in fullscreen Kiosk Mode [9].
2.  **Optimized Models:** Utilize simplified Live2D models with fewer polygons and texture layers to reduce the WebGL rendering burden.
3.  **Local Inference:** The Pi 5 (8GB model) is capable of running quantized LLMs (e.g., Llama 3.2 1B or Phi-3 Mini) via `llama.cpp` at acceptable speeds (10-18 tokens/second) provided active cooling is utilized [10].
4.  **Lightweight TTS:** For local TTS on the Pi, Piper TTS is highly recommended due to its optimization for ARM architectures, offering faster-than-real-time synthesis [11].

## 6. Project File Structure

A monorepo structure is recommended to manage the frontend and backend components cohesively.

```text
ai-desk-mate/
├── backend/                  # Python FastAPI application
│   ├── app/
│   │   ├── api/              # REST and WebSocket endpoints
│   │   ├── core/             # Configuration and dependency injection
│   │   ├── models/           # Data schemas (Pydantic)
│   │   ├── providers/        # Swappable provider implementations
│   │   │   ├── llm/          # OpenAI, Llama.cpp implementations
│   │   │   └── tts/          # ElevenLabs, Edge TTS implementations
│   │   └── services/         # Orchestration and dialogue management
│   ├── data/                 # Local database (SQLite) and persona configs
│   └── requirements.txt
├── frontend/                 # Tauri + Vue/React application
│   ├── src-tauri/            # Rust backend for Tauri specific OS integrations
│   │   ├── src/
│   │   └── tauri.conf.json   # Window config (transparent, always-on-top)
│   ├── src/                  # Web frontend source
│   │   ├── assets/           # Live2D models and static assets
│   │   ├── components/       # UI components (Config panel, chat log)
│   │   ├── core/             # Audio handling, WebSocket client
│   │   └── render/           # PixiJS and Live2D integration logic
│   └── package.json
└── README.md
```

## 7. Development Roadmap

The development process is divided into logical phases, starting with a minimum viable product and iterating toward a fully featured, cross-platform application.

### Phase 1: Foundation and Prototyping (MVP)
*Objective: Establish the core interaction loop using cloud APIs.*
- Initialize the Tauri project with a basic web frontend.
- Set up the Python FastAPI backend with WebSocket communication.
- Implement the Provider interfaces and create the initial Cloud Providers (OpenAI for LLM, ElevenLabs/Edge TTS for audio).
- Integrate `pixi-live2d-display` to render a sample avatar in the frontend.
- Implement basic audio playback and volume-based lip sync.

### Phase 2: The "Desk Mate" Experience
*Objective: Refine the desktop integration and visual experience.*
- Configure Tauri for transparent, always-on-top, borderless windows.
- Implement click-through logic so the user can interact with applications behind the avatar.
- Integrate the `lipsync-engine` for precise, frequency-based mouth movements.
- Add UI controls for dragging the avatar and opening a configuration panel.
- Implement emotional state mapping from the LLM response to Live2D expressions.

### Phase 3: Local Execution and Modularity
*Objective: Enable fully offline operation.*
- Integrate `llama.cpp` (via python bindings or local server) as a Local LLM Provider.
- Integrate a local TTS engine (e.g., Piper TTS or Moss TTS) as a Local TTS Provider.
- Integrate a local STT engine (e.g., Whisper.cpp) for voice input.
- Build the Persona Configuration Manager to allow users to save and switch character prompts and voice pairings.

### Phase 4: Cross-Platform Expansion
*Objective: Extend support to mobile and edge devices.*
- Refactor the frontend UI to support responsive, full-screen layouts for mobile devices.
- Compile and test Tauri mobile targets (iOS/Android).
- Optimize WebGL rendering pipeline for lower-end GPUs.
- Create a specific deployment guide and configuration profile for running the system in Kiosk Mode on a Raspberry Pi 5.

## References

[1] "Tauri vs. Electron Benchmark: ~58% Less Memory, ~96% Smaller Bundle," Reddit, April 2025.
[2] "Window Customization - Tauri," Tauri Documentation, June 2026.
[3] "Announcing the Tauri Mobile Alpha Release," Tauri Blog, October 2024.
[4] "pixi-live2d-display," GitHub Repository by guansss.
[5] "Inochi2D," Official Website and GitHub Repository.
[6] "lipsync-engine," GitHub Repository by Amoner.
[7] "Live2D on the Web (Part 2): Integrating Lip Sync for Custom Audio Files in Vue.js," Medium, February 2025.
[8] "Hitting best WebGL performance on RPI 5," Reddit, September 2025.
[9] "How to use a Raspberry Pi in kiosk mode," Raspberry Pi Tutorials.
[10] "Running LLMs on Raspberry Pi and Edge Devices," SitePoint, February 2026.
[11] "balacoon_tts: Fastest neural TTS on Raspberry," Reddit, July 2023.

---

## Appendix A: Research Findings — Open-Source Projects to Learn From

The following table summarizes the most relevant existing open-source projects in this space. Each offers architectural patterns, code, or integrations that can inform the AI Desk Mate design.

| Project | GitHub | Architecture | Key Takeaways |
|---------|--------|-------------|---------------|
| Open-LLM-VTuber | [Open-LLM-VTuber/Open-LLM-VTuber](https://github.com/Open-LLM-VTuber/Open-LLM-VTuber) | Python backend + Web/Electron frontend | Most complete reference. Supports dozens of LLM/TTS/ASR providers via config. Has transparent desktop pet mode. MIT license. |
| Project AIRI | [moeru-ai/airi](https://github.com/moeru-ai/airi) | TypeScript monorepo, Tauri desktop, Vue.js frontend | Uses Tauri for desktop, supports both Live2D and VRM, plays Minecraft/Factorio. 40k+ stars. Shows how to structure a large-scale AI companion. |
| Z-Waif | [SugarcaneDefender/z-waif](https://github.com/SugarcaneDefender/z-waif) | Python frontend tying together external tools | Fully local approach using Oobabooga + RVC + Whisper. Delegates avatar to VTube Studio via API. Good example of the "glue code" pattern. |
| LLM-Live2D-Desktop-Assistant | [ylxmf2005/LLM-Live2D-Desktop-Assitant](https://github.com/ylxmf2005/LLM-Live2D-Desktop-Assitant) | Python backend + Electron frontend | Fork of Open-LLM-VTuber adding screen sensing, clipboard access, voice wake-up, and singing via RVC. Shows Electron desktop integration. |
| Soul of Waifu | [jofizcd/Soul-of-Waifu](https://github.com/jofizcd/Soul-of-Waifu) | Desktop app (Windows) | Live2D/VRM with 28 emotions, multiple LLM providers, lorebooks, smart memory. Good UX reference for character customization. |
| Tauri Desktop Pet (Koi Pond) | [crabnebula-dev/koi-pond](https://github.com/crabnebula-dev/koi-pond) | Tauri + SolidJS | Tutorial-quality example of transparent window, always-on-top, click-through, and sprite animation in Tauri. Directly applicable pattern. |

## Appendix B: Research Findings — Avatar Rendering Libraries

The following table compares the primary options for rendering 2D animated avatars in a web/desktop environment.

| Library | Type | License | Web Support | Lip Sync | Notes |
|---------|------|---------|-------------|----------|-------|
| pixi-live2d-display | Live2D renderer for PixiJS | MIT (library); Live2D SDK has separate license | Full (WebGL) | Via lipsyncpatch fork | Best option. Mature, well-documented, large model ecosystem. |
| pixi-live2d-display-lipsyncpatch | Fork with built-in lip sync | MIT | Full (WebGL, PixiJS v7) | Built-in `model.speak()` | Adds audio-driven lip sync directly. Recommended for simplicity. |
| Live2D Cubism SDK for Web | Official SDK | Free for indie (<10M JPY revenue) | Full (TypeScript/WebGL) | Via LAppWavFileHandler | More complex API, but full feature access. |
| Inochi2D | Open-source Live2D alternative | GPL-2.0 | Limited (no mature web runtime) | N/A | Fully open source but less mature. Written in D language. |
| Spine Runtime (spine-ts) | Skeletal animation | Requires Spine license ($69-$299) | Full (WebGL/Canvas/Three.js) | Manual implementation needed | More game-oriented, less VTuber-focused. |
| VTube Studio API | External app control | Free to develop plugins | Via WebSocket to VTS app | Handled by VTS | Delegates rendering to VTube Studio. Dependency on third-party app. |

## Appendix C: Research Findings — Lip Sync Libraries

The following table compares available approaches for synchronizing avatar mouth movements to audio.

| Library/Tool | Approach | Real-Time | Size | Best For |
|-------------|----------|-----------|------|----------|
| lipsync-engine | Frequency analysis via AudioWorklet | Yes (streaming) | ~15KB | Streaming TTS (OpenAI, ElevenLabs WebSocket) |
| Wawa-Lipsync | Web Audio API AnalyserNode | Yes | Small | Simple integration with HTML audio elements |
| pixi-live2d-display-lipsyncpatch | Audio analysis integrated with Live2D | Yes | Part of library | Live2D models specifically |
| Rhubarb Lip Sync | Speech recognition + phoneme mapping | No (offline processing) | ~50MB binary | Pre-recorded audio, highest quality |
| Azure TTS Visemes | Cloud API provides viseme events | Yes | N/A (cloud) | Azure TTS users |
| Volume/RMS method | Simple amplitude measurement | Yes | Trivial | MVP/prototype, basic mouth open/close |

## Appendix D: Technology Decision Matrix

The following table summarizes the key technology decisions and their justifications.

| Decision | Choice | Alternatives Considered | Justification |
|----------|--------|------------------------|---------------|
| Desktop framework | Tauri 2.0 | Electron, Python+overlay | 96% smaller, 50% less RAM, mobile support, Rust performance, transparent windows |
| Frontend framework | Vue.js or React | Svelte, SolidJS | Largest ecosystem, most community resources, works well with PixiJS |
| Avatar rendering | PixiJS + pixi-live2d-display | Spine, Inochi2D, VTube Studio | Mature, web-native, large model ecosystem, built-in lip sync fork available |
| Backend language | Python (FastAPI) | Node.js, Rust | Best AI/ML library ecosystem, async WebSocket support, llama.cpp bindings |
| Communication protocol | WebSocket | HTTP polling, gRPC | Low-latency bidirectional streaming for audio and text |
| Local LLM | llama.cpp (server mode) | Ollama, vLLM | Lightest weight, OpenAI-compatible API, runs on Pi, most hardware support |
| Local TTS | Piper TTS | Coqui TTS, MeloTTS | Optimized for ARM/edge, fast, good quality, many voice models |
| Lip sync | lipsync-engine | Wawa-Lipsync, Rhubarb | Zero-dependency, streaming-native, renderer-agnostic, works with any audio source |
