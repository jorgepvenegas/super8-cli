# Browser-Local Super 8 Studio — progress

> Generated from `master.md` and the phase plans. Do not edit by hand.

Updated 2026-12-12 · master v15 · active · 1/5 phases done

## What this is

Anyone with a recent Chrome, Edge, or Safari can open a statically hosted Super 8 studio, pick a video from their own device, tune a film stock and options with a live preview, and export a Super 8-style MP4, without the video ever leaving their machine. No server, upload, or third-party processing is involved. The look comes from the same 17 film stocks as the `super8` CLI, so it matches the CLI's output by eye. The Python CLI stays as the power-user path, and the FastAPI-backed local studio is retired.

## Where it stands

- **Done — P1 Browser Render Spike**: A static Vite + TypeScript page decodes a local clip with Mediabunny/WebCodecs, grades it with a WebGL2 Kodachrome shader, and saves a 960x720 18 fps H.264 MP4 entirely in the…
- **Now — P2 Full Super 8 Look in Shaders**: Complete the Super 8 look in the browser.
- **Planned — P3 Browser Audio Treatment**: Vintage, keep, and silent audio modes work in browser renders, with the vintage band-limited, compressed, hiss-mixed sound
- **Planned — P4 Private Browser Studio UI**: Static studio: local clip, stock/option controls, live before/after preview, export with progress; no media leaves the device
- **Planned — P5 Retire Server Studio and Deploy Static App**: The FastAPI studio is removed, the CLI is unchanged, a GitHub Pages workflow builds and deploys web/, and the README documents the browser studio

## Needs you

- P2 implementation by worker
- Risk R1: Safari `AudioEncoder` may lack AAC; the fallback (silent or Opus-in-MP4) must be decided (open)
- Risk R2: FFmpeg's YUV↔RGB conversion and filter math differ from WebGL, so colors may shift; mitigated by the parity contact sheet and numeric guard (open)
- Risk R3: Large or long clips may exhaust memory if output is buffered; stream to disk via the File System Access API where available (open)
- 1 more open risks in `master.md`.

## Proof

- Definition of done: 0/9 checked. Pending: D1, D2, D3, D4, D5, D6, D7, D8, D9.
- P1 proof: `cd web && npx playwright test` passes render and privacy specs in Chrome; the ffprobe-checked output is h264 960x720 18/1 with a warm frame mean (139,129,107) from a neutral 128 gray source.
- P2 proof: - Verdict: pending

## Decisions worth knowing

- **C1** The engine is WebCodecs (decode/encode) + WebGL2 fragment shaders, with Mediabunny for demuxing and muxing; no ffmpeg.wasm
- **C2** The static browser studio replaces the FastAPI studio, which is removed in P5
- **C3** The parity bar is a by-eye match to CLI reference frames, plus a coarse numeric guard on grade-only frames; grain and wear use a seeded deterministic hash, not FFmpeg's RNG
- **C4** Targets are recent Chrome, Edge, and Safari with WebCodecs; other browsers are feature-detected and get a message.
- **C5** The web toolchain is Vite + TypeScript (strict) + Vitest + Playwright (Chrome channel) + Prettier in `web/`, using npm with a committed lockfile.
- 4 more in `master.md`.

## Detail

- [Master plan](master.md)
- [P1 phase plan](phases/01-browser-render-spike/plan.md)
- [P2 phase plan](phases/02-full-super-8-look-in-shaders/plan.md)
