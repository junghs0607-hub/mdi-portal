# Remotion Composition (STEP 9)

Composes **Scene Video + TTS + Subtitle** into a final MP4, automatically
synchronising each Scene's duration with the TTS audio timing.

The timeline manifest is built by the Flask backend
(`app/services/composition.py`) and passed to Remotion via `--props`. Each scene
becomes a `<Sequence>`; within it the scene video (or gradient fallback) plays,
the TTS `<Audio>` is timed, and the timed subtitle `<Caption>`s render.

## Setup (a machine with Node + a browser)

```bash
# Node version: 18+
cd remotion
npm install        # installs remotion + React + types
npx remotion browser ensure   # downloads the headless browser once
```

> If the platform can't render (no Node/browser), the backend still builds the
> manifest and records a `failed` render job with the reason. The Flask scripts
> `scripts/setup_remotion.sh` / `scripts/render_video.sh` handle this on a
> capable server.

## Render

Re-renders the project saved by `POST /api/projects/<id>/composition`:

```bash
# From the remotion/ directory, with a manifest at manifests/final.json:
npx remotion render src/index.ts out/final.mp4 \
  --props=manifests/final.json --codec=h264
```

## Local preview

```bash
npm run studio
```

Open the `Final` composition, then load props via
`--props` in the CLI or paste the manifest JSON into the Studio editor.
