# Browser-Local Super 8 Studio — progress

> Generated from `master.md` and the phase plans. Do not edit by hand.

Updated 2026-12-12 · master v23 · active · 2/5 phases done

## What this is

Anyone with a recent Chrome, Edge, or Safari can open a statically hosted Super 8 studio, pick a video from their own device, tune a film stock and options with a live preview, and export a Super 8-style MP4, without the video ever leaving their machine. No server, upload, or third-party processing is involved. The look comes from the same 17 film stocks as the `super8` CLI, so it matches the CLI's output by eye. The Python CLI stays as the power-user path, and the FastAPI-backed local studio is retired.

## Where it stands

- **Done — P1 Browser Render Spike**: A static Vite + TypeScript page decodes a local clip with Mediabunny/WebCodecs, grades it with a WebGL2 Kodachrome shader, and saves a 960x720 18 fps H.264 MP4 entirely in the…
- **Done — P2 Full Super 8 Look in Shaders**: The browser renders the complete Super 8 look for all 17 stocks and every CLI video option (resolution, aspect crop/pillarbox/original, fps, grain, border, wear, splice flash…
- **Now — P3 Browser Audio Treatment**: Browser exports carry the same audio treatment as the CLI: - `vintage`: mono 44.1 kHz, 220 Hz high-pass, 4.8 kHz low-pass, compand, and pink-noise hiss, encoded AAC at 128k.
- **Planned — P4 Private Browser Studio UI**: Static studio: local clip, stock/option controls, live before/after preview, export with progress; no media leaves the device
- **Planned — P5 Retire Server Studio and Deploy Static App**: The FastAPI studio is removed, the CLI is unchanged, a GitHub Pages workflow builds and deploys web/, and the README documents the browser studio

## Needs you

- P3 implementation by worker
- Risk R1: Safari `AudioEncoder` may lack AAC; the fallback (silent or Opus-in-MP4) must be decided (open)
- Risk R2: FFmpeg's YUV↔RGB conversion and filter math differ from WebGL, so colors may shift; mitigated by the parity contact sheet and numeric guard (open)
- Risk R3: Large or long clips may exhaust memory if output is buffered; stream to disk via the File System Access API where available (open)
- 1 more open risks in `master.md`.

## Proof

- Definition of done: 0/9 checked. Pending: D1, D2, D3, D4, D5, D6, D7, D8, D9.
- P2 proof: `cd web && npm run parity` renders the chart through the CLI and the browser for every stock, logs `max per-channel mean absolute difference: 4.25 / 255` (grade-only and with border, grain 0, wear 0, t=0.5 s), and writes `web/parity-out/contact-sheet.png` and `report.json`; `npx playwright test` passes 33 specs including all 17 stocks and the option matrix with ffprobe-checked dimensions, fps and duration.
- P3 proof: - Verdict: pending

## Decisions worth knowing

- **C1** The engine is WebCodecs (decode/encode) + WebGL2 fragment shaders, with Mediabunny for demuxing and muxing; no ffmpeg.wasm
- **C2** The static browser studio replaces the FastAPI studio, which is removed in P5
- **C3** The parity bar is a by-eye match to CLI reference frames, plus a coarse numeric guard on grade-only frames; grain and wear use a seeded deterministic hash, not FFmpeg's RNG
- **C4** Targets are recent Chrome, Edge, and Safari with WebCodecs; other browsers are feature-detected and get a message.
- **C5** The web toolchain is Vite + TypeScript (strict) + Vitest + Playwright (Chrome channel) + Prettier in `web/`, using npm with a committed lockfile.
- 6 more in `master.md`.

## Detail

- [Master plan](master.md)
- [P1 phase plan](phases/01-browser-render-spike/plan.md)
- [P2 phase plan](phases/02-full-super-8-look-in-shaders/plan.md)
- [P3 phase plan](phases/03-browser-audio-treatment/plan.md)
