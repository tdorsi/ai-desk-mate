# Live2D Model Directory

The avatar needs a Live2D model **and** the Live2D Cubism Core runtime. Neither
is redistributed in this repo (proprietary / licensed), so you download them
once after cloning.

## 1. Cubism Core (required runtime)

Download **`live2dcubismcore.min.js`** from Live2D and place it at
`frontend/public/live2dcubismcore.min.js` (it is loaded by `index.html`):

- https://cubism.live2d.com/sdk-web/cubismcore/live2dcubismcore.min.js

This is proprietary Live2D "Redistributable Code" — see Live2D's Cubism Core
license. Without it, the avatar fails to load (`Could not find Cubism runtime`).

## 2. A Live2D model — Hiyori (free sample)

The **Hiyori** model is a free Cubism 4 sample from Live2D Inc.

1. Download from the official page: https://www.live2d.com/en/learn/sample/
   (or the Cubism SDK samples: https://github.com/Live2D/CubismNativeSamples)
2. Extract into `frontend/public/live2d/hiyori/`.

The app expects this layout (note: the texture folder path must match what the
model's `.model3.json` declares — for Hiyori that is `hiyori_free_t08.2048/`,
**not** nested under a `textures/` folder):

```
public/live2d/hiyori/
├── hiyori_free_t08.model3.json
├── hiyori_free_t08.moc3
├── hiyori_free_t08.physics3.json
├── hiyori_free_t08.cdi3.json
├── motion/
│   ├── hiyori_m01.motion3.json
│   └── ...
└── hiyori_free_t08.2048/
    └── texture_00.png
```

If the avatar loads but is invisible, open the browser console — a
`Texture loading error` means the texture path doesn't match the
`FileReferences.Textures` entry in `hiyori_free_t08.model3.json`.

## Using your own model

1. Put the files in a subdirectory here (e.g. `public/live2d/my-model/`).
2. Update `MODEL_PATH` in `src/components/AvatarView.vue`:
   ```typescript
   const MODEL_PATH = "/live2d/my-model/your_model.model3.json";
   ```

## Licensing

Live2D sample models are provided under the **Live2D Free Material License**:
https://www.live2d.com/en/terms/live2d-free-material-license-agreement/
Review it before redistributing anything built with these assets.
