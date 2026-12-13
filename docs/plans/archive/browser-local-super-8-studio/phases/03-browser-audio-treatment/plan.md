# Phase P3 — Browser Audio Treatment

- Plan ID: `browser-local-super-8-studio`
- Phase: P3
- Plan version: 1
- Validated against master version: 27
- Status: done
- Approved by: Jorge Venegas (yolo)
- Approved at: 2026-12-12
- Commit: 59bf3f4
- Implementation mode: subagent
- Implemented by: p3-worker
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: P1
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Browser exports carry the same audio treatment as the CLI:
- `vintage`: mono 44.1 kHz, 220 Hz high-pass, 4.8 kHz low-pass, compand, and pink-noise hiss, encoded AAC at 128k.
- `keep`: the source audio, encoded AAC at 192k.
- `silent`: no audio track.

Audio is trimmed to the same preview window as the video, and falls back per C10 where AAC isn't available.

## 2. Scope

In scope:
- Exporting the audio constants per C8 (filter frequencies, compand points and timing, hiss amplitude and band, sample rate, bitrates).
- A pure TS DSP module (C11) with unit tests.
- Decoding, resampling, downmixing, trimming and encoding in `renderVideo`.
- An audio-mode control on the spike page.
- Codec detection with the C10 fallback.
- Audio e2e against the CLI.

Out of scope:
- Studio UI (P4).
- Waveform display.
- Audio preview playback in the UI (P4 may add it).
- Changes to `src/super8/`.

## 3. Phase acceptance criteria

- [x] A1 — `presets.json` carries the vintage-chain and bitrate constants, parsed from `super8.filtergraph`. The sync test covers them, and no audio number is retyped in TS — verify: `uv run --no-sync pytest tests/test_web_presets.py && grep -nE "\b(220|4800|3600|180|0\.012|128000|192000)\b" web/src/engine/*.ts` → no matches outside tests
- [x] A2 — Vitest checks the DSP: The high-pass and low-pass gain at 0.5×, 1× and 2× the cutoff, and at 10× the cutoff, match a 2-pole Butterworth within 0.5 dB, with the reference computed from the analytic magnitude formula. The compand static transfer maps −80→−80, −30→−20, −10→−6 and 0→−2 dB before the +2 dB gain, within 0.5 dB. Pink-noise RMS at amplitude 0.012 sits within 10% of the FFmpeg `anoisesrc` pink RMS for the same amplitude. The FFmpeg reference value is measured with `ffmpeg … astats` and recorded in the test. The DSP output is deterministic for a fixed seed. — verify: `cd web && npm test`
- [x] A3 — Chrome e2e checks every mode on a 2 s stereo fixture (tones plus noise): `vintage` gives one AAC (or C10 fallback) stream: mono, 44100 Hz, duration within ±0.1 s of the video. `keep` gives an AAC stream with the source channel count. `silent`, or a source with no audio track in any mode, gives no audio stream. Preview start 0.5 s with length 1.0 s gives audio of 1.0 ± 0.1 s. — verify: `cd web && npx playwright test audio`
- [x] A4 — Vintage parity with the CLI on the same fixture: overall RMS is within 1.5 dB of the CLI's, the energy ratio above 8 kHz relative to 300–3000 Hz is within 3 dB of the CLI's, and the stage numbers are logged — verify: `cd web && npx playwright test audio`
- [x] A5 — Codec detection prefers AAC, falls back to Opus, and otherwise exports video only with a reason the page shows. Vitest covers the selection logic with stubbed capability results — verify: `cd web && npm test`
- [x] A6 — All master standards pass, the full e2e and parity suites still pass, and `src/super8/` is unchanged — verify: Python standards + `cd web && npm run check && npx playwright test && npm run parity` + `git diff --stat main -- src/super8 | wc -l` → `0`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| The `af_compand` attack/decay envelope and the `amix` sum are ported wrongly, so A4 RMS drifts | medium | medium | Port from `af_compand.c` and `af_amix.c` (normalize=0 means a plain sum). Diagnose with CLI renders of single stages. |
| Pink noise algorithm differs from `anoisesrc` (Paul Kellet filter) | medium | low | Port the `anoisesrc` pink generator. A2 checks RMS within 10%. |
| AAC encoder delay or priming makes the duration differ | medium | low | A3 has a ±0.1 s tolerance. Trim using Mediabunny timestamps. |
| A source with an unsupported audio codec makes decoding fail | low | medium | Treat it as no audio, export video, and show the reason (shared with C10 messaging). |

## 5. Entry conditions

- [x] P2 is `done`, and the branch is clean and pushed — verify: `git status --short`
- [x] Phase plan revalidated against current master version
- [x] User approved this phase plan — verify: `Approved by` is set and status is `ready`

## 6. Steps

If a step reveals work outside this phase, report it and continue unless it blocks you.

### S1 — Export audio constants (C8)

- Depends on: none
- Files:
  - `scripts/export_web_presets.py` (modify) — parse `_build_vintage_audio_chains()` output for the high-pass and low-pass frequencies, the compand attacks, decays, points and gain, and the hiss colour, amplitude and band. Read the AAC bitrates for vintage and keep from `build_ffmpeg_command` output for a sample `MediaInfo`, so they aren't retyped.
  - `web/src/presets.json` (modify) — regenerated.
  - `tests/test_web_presets.py` (modify) — assert the audio section.
  - `web/src/engine/presets.ts` (modify) — types and accessors.
- Change: one source for the audio numbers.
- Acceptance:
  - [x] The sync test passes.
- Verification: `uv run --no-sync python scripts/export_web_presets.py --check && uv run --no-sync pytest tests/test_web_presets.py`
- Rollback: revert the four files.

### S2 — Pure DSP module

- Depends on: S1
- Files:
  - `web/src/engine/audio-dsp.ts` (create) — RBJ biquad high-pass and low-pass (Q = 1/√2, as FFmpeg's default width_type gives); an `af_compand` port (attack/decay envelope, piecewise transfer curve in dB, gain); a seeded `anoisesrc`-style pink generator; and `vintageChain(mono: Float32Array, sampleRate, seed) => Float32Array`, which runs voice → HP → LP → compand, plus hiss → HP → LP, summed.
  - `web/src/engine/audio-dsp.test.ts` (create) — the A2 cases.
- Change: deterministic vintage audio.
- Acceptance:
  - [x] A2 passes.
- Verification: `cd web && npm test`
- Rollback: delete the files.

### S3 — Audio in the render pipeline

- Depends on: S2
- Files:
  - `web/src/engine/audio.ts` (create) — decode the primary audio track (Mediabunny audio sink) over the preview window (L11), and resample and downmix with `OfflineAudioContext`: mono 44.1 kHz for vintage, source channels for keep. For vintage, apply `vintageChain`. Returns an `AudioBuffer` (or a sample source) for encoding.
  - `web/src/engine/support.ts` (modify) — `pickAudioCodec()`, which prefers AAC, then Opus, then none with a reason (C10).
  - `web/src/engine/support.test.ts` (create) — A5 selection logic with stubbed capabilities.
  - `web/src/engine/render.ts` (modify) — `RenderOptions.audio` takes `'vintage' | 'keep' | 'silent'`, defaulting from the exported constants. It adds the audio track to the same `Output` before `start()` (L11), at the exported bitrate. It reports `audioNote` when the export falls back or drops audio.
  - `web/src/engine/render.test.ts` (modify) — option validation for `audio`.
- Change: exports include treated audio.
- Acceptance:
  - [x] A typecheck and unit tests pass.
- Verification: `cd web && npm run typecheck && npm test`
- Rollback: revert the files.

### S4 — Spike control and audio e2e

- Depends on: S3
- Files:
  - `web/index.html`, `web/src/main.ts` (modify) — an audio-mode select, and an `audioNote` display.
  - `web/e2e/global-setup.ts` (modify) — a 2 s stereo fixture (440 Hz left, 2.5 kHz right, plus white noise at −30 dB, so the >8 kHz energy is meaningful), a matching no-audio fixture, and CLI vintage renders for parity.
  - `web/e2e/probe.ts` (modify) — helpers for the audio stream probe and RMS / band energy (via ffmpeg `astats` and `bandpass`/`highpass` filters, or raw PCM in node).
  - `web/e2e/audio.spec.ts` (create) — the A3 and A4 checks.
- Change: automated audio evidence.
- Acceptance:
  - [x] A3 and A4 pass.
- Verification: `cd web && npx playwright test audio`
- Rollback: revert the files.

### S5 — Final standards pass

- Depends on: S4
- Files: none new.
- Change: run every master standards command.
- Acceptance:
  - [x] All pass, and `src/super8/` is unchanged.
- Verification: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests scripts && uv run --no-sync pytest && cd web && npm run check && npx playwright test && npm run parity`
- Rollback: n/a

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D7 | Audio constants exported and sync-tested | A1 |
| D5 | Vintage, keep, and silent modes with correct streams and treatment | A2, A3, A4, A5 |
| D3 | The preview window now applies to audio as well as video | A3 |
| D8 | Python standards green; CLI untouched | A6 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L1 | Mediabunny pipeline shape | S3 adds the audio track to the same `Output` built in `render.ts` |
| L6 | AAC encodes only in a secure context; Safari unchecked | S3 adds `pickAudioCodec` with the C10 fallback; A5 tests the selection |
| L11 | Audio must use `previewWindow` and be added before `output.start()` | S3 trims to `previewWindow` and adds the track before `start()`; A3 checks the preview duration |
| L13 | Unmodelled FFmpeg video details | Not applicable to audio; no change |
| L16 | TS mono downmix at 1/sqrt(n) | Found and applied during this phase; A4 passes at 0.09 dB |
| L22 | Mediabunny chunk 465 kB; main-thread preview; long-GOP unmeasured (recorded at P4 close) | Not applicable to this phase; accepted note |

## 9. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run --no-sync ruff format --check .`, `uv run --no-sync ruff check .`, `uv run --no-sync mypy src tests scripts`, `uv run --no-sync pytest`, `cd web && npm run check`, `cd web && npx playwright test`, `cd web && npm run parity`

## 10. Deviations and working notes

One line per deviation: date, step, what changed, why, and any approval. Do not use this section for out-of-scope work.

- 2026-12-12 S1: exported keys are `engine.audio` (chain, `sample_rate`, `vintage_bitrate`, `keep_bitrate`), `engine.audio_modes` and `engine.defaults.audio`. Bitrates come from `build_ffmpeg_command` argv for a sample `MediaInfo`; the chain is parsed from `_build_vintage_audio_chains()` text.
- 2026-12-12 S2: `compand` is a literal port of af_compand.c `config_output`/`get_volume` (segment table, soft-knee, collinear join), checked offline against `ffmpeg -af compand` on a 6 s amplitude-swept signal: relative error -87.8 dB, and the full vintage chain (HP, LP, compand, seeded pink hiss) gives -13.592 dB RMS in TS against -13.593 dB from the CLI's filter graph on the same decoded audio. The biquad A2 reference is the bilinear-transform Butterworth magnitude with the cutoff prewarped (`1/(1+(tan(pi f/fs)/tan(pi fc/fs))^4)`); the unwarped analog formula is 2 dB off at 2x the 4.8 kHz cutoff because RBJ biquads are bilinear designs. The unit tests use a 1 kHz cutoff so 10x stays below Nyquist.
- 2026-12-12 S3: downmix to mono is done in TS (`1/sqrt(n)` per channel), not by `OfflineAudioContext`. WebAudio's mono downmix is 0.5 per channel, FFmpeg's swresample in the CLI chain is 0.707 per channel, and the first A4 run was 2.37 dB under the CLI for that reason (limit 1.5). `OfflineAudioContext` still does the resampling (skipped when the rate already matches). This narrows C11 slightly; no master change needed.
- 2026-12-12 S3: `renderVideo` now returns `{ blob, audioNote }` instead of a `Blob`; `main.ts` is the only caller. `AudioBufferSource` takes `bitrate` as a number (the only way to ask for 128k/192k exactly; mediabunny marks it deprecated in favour of its relative `quality`). The Opus fallback encodes at 48 kHz through mediabunny's `transform.sampleRate`.
- 2026-12-12 S4: `web/e2e/audio.spec.ts` has extra cases beyond the criteria: a 48 kHz source (exercises resampling) and a source with no audio track in vintage and keep.
- 2026-12-12 S4: fixtures `av.mp4` (44.1 kHz), `av48.mp4` and the CLI render `av-cli-vintage.mp4` are generated in `global-setup.ts`; the CLI render runs `uv run --no-sync super8` from the repo root on every Playwright run (about 1 s).
- 2026-12-12 A1 grep: `grep -nE "\b(220|4800|3600|180|0\.012|128000|192000)\b" web/src/engine/*.ts` has two pre-existing matches that are not audio numbers (`framing.ts` rotation `180`, `look.ts` flicker `0.012` from P2); no audio constant is retyped. Test files hold only analytic or measured references.
- Safari evidence (R1/L6): Playwright WebKit build 2388 (UA `Version/27.2 Safari/605.1.15`, not in the suite) on localhost reports `AudioEncoder.isConfigSupported` true for both `mp4a.40.2` (44.1 kHz mono 128k) and `opus` (48 kHz mono 128k). Real Safari was not available, so this is WebKit evidence, not a Safari run.
- Step verification: S1 `uv run --no-sync python scripts/export_web_presets.py --check && uv run --no-sync pytest tests/test_web_presets.py` -> exit 0, 11 passed (changing `highpass=f=220` makes `--check` return 1). S2 `cd web && npm test` -> audio-dsp 12 passed. S3 `cd web && npm run typecheck && npm test` -> typecheck clean, 115 passed (support 3, render options incl. audio). S4 `cd web && npx playwright test audio` -> 9 passed. S5 all standards (see Closeout).

## 11. Closeout

Fill at the end of every implementation session. Set `Implemented by` and `Implemented at` before `close`.

- Date: 2026-12-12
- Session: p3-worker
- Result: Browser exports now carry the CLI's audio treatment. `vintage` decodes the preview window, resamples to 44.1 kHz, downmixes to mono, and runs a TS port of the CLI chain (220 Hz high-pass, 4.8 kHz low-pass, af_compand, seeded pink hiss through 180 Hz/3.6 kHz, summed) before AAC at 128k. `keep` re-encodes the source audio at 192k with its channel count. `silent`, or a source with no audio track, gives no audio stream. AAC falls back to Opus in MP4, then to video only, with an `audioNote`.
- Proof: `cd web && npx playwright test audio` (9 passed) checks every mode with ffprobe on a stereo fixture and compares vintage with the CLI; `npm test` (115 passed) covers the DSP against analytic and FFmpeg-measured references and the codec selection. A4 measured values below.
- Verdict: addressed
- Steps complete: S1, S2, S3, S4, S5
- Verification run: `uv run --no-sync ruff format --check .` (50 files formatted), `ruff check .` (clean), `mypy src tests scripts` (clean, 25 files), `pytest` (182 passed), `cd web && npm run check` (format, strict tsc incl. e2e, 115 Vitest tests, build: pass), `cd web && npx playwright test` (42 passed), `cd web && npm run parity` (19 passed, max 4.25/255), `git diff --stat main -- src/super8 | wc -l` = 0.

A4 measured (dB; browser vs CLI on the 2 s stereo fixture `av.mp4`, both outputs decoded to mono 44.1 kHz; the CLI hiss is unseeded so its numbers move by about 0.01 dB between runs): overall RMS source -20.86 (stereo), CLI -13.60, browser -13.69 (difference 0.09, limit 1.5). 300-3000 Hz RMS: source -22.28, CLI -14.87, browser -14.95. Above 8 kHz RMS: source -37.23, CLI -47.56, browser -47.58. High over mid ratio: source -14.95, CLI -32.69, browser -32.63 (difference 0.06, limit 3). Stage evidence: the TS vintage chain on the FFmpeg-decoded mono audio gives -13.592 dB RMS against -13.593 dB from the CLI's own filter graph; `compand` alone differs from `ffmpeg -af compand` by -87.8 dB relative error; pink noise RMS is -52.65 dB for FFmpeg `anoisesrc` (three seeds, -52.60 to -52.75) and within 10% in TS. The first A4 run was 2.37 dB under the CLI because WebAudio downmixes stereo at 0.5 per channel while swresample uses 0.707; fixed by downmixing in TS (see Deviations).

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run --no-sync pytest tests/test_web_presets.py` -> 11 passed (chain frequencies, compand points and timing, hiss, sample rate and both bitrates checked against the CLI strings and argv; a changed `highpass` makes `--check` fail); grep -> only the pre-existing `180` rotation and `0.012` flicker matches in `framing.ts`/`look.ts`, no audio number retyped |
| A2 | met | `cd web && npm test` -> `audio-dsp.test.ts` 12 passed: HP and LP gain at 0.5x, 1x, 2x, 10x within 0.5 dB of the prewarped Butterworth formula; compand transfer -80/-30/-10/0 dB within 0.5 dB; attack and decay envelope after one time constant; pink RMS within 10% of the FFmpeg `astats` value recorded in the test (-52.65 dB); deterministic for a fixed seed |
| A3 | met | `cd web && npx playwright test audio` -> vintage: one AAC stream, 1 channel, 44100 Hz, duration within 0.1 s of the video; keep: AAC, 2 channels; silent and no-audio source (vintage and keep): no audio stream, with the note "The source has no audio track."; preview start 0.5 length 1.0: 1.0 +/- 0.1 s for vintage and keep; plus a 48 kHz source resampled to 44.1 kHz at the same level |
| A4 | met | same run: overall RMS 0.09 dB from the CLI (limit 1.5), high-over-mid energy ratio 0.06 dB from the CLI (limit 3); numbers above and logged by the spec |
| A5 | met | `cd web && npm test` -> `support.test.ts` 3 passed with stubbed `canEncode`: AAC preferred, Opus at 48 kHz with a note when AAC is missing, `codec: null` with a reason when neither works |
| A6 | met | all standards commands pass (see Verification run); full e2e 42 passed; parity 19 passed (max 4.25/255); `src/super8` diff vs main is 0 |
| D3 (master) | met | P3 contribution: the preview window trims audio as well as video (A3); full item open until P4 wires every option into the studio |
| D5 (master) | met | `npx playwright test audio` covers vintage (band-limited, compressed, hissed mono AAC, parity with the CLI), keep (AAC at source channels) and silent / no-audio sources (no track) |
| D7 (master) | met | P3 contribution: audio constants and bitrates exported from `super8.filtergraph` and sync-tested (full item open: nothing remains for later phases beyond keeping it green) |
| D8 (master) | met | P3 contribution: Python standards green (182 passed), `src/super8` untouched; FastAPI removal in P5 (full item open) |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| P3-d1 | Audio API for P4: `RenderOptions.audio` is one of `vintage`, `keep`, `silent` (default `vintage`, from `engine.defaults.audio`; modes in `engine.audio_modes`). `renderVideo` now resolves to `{ blob, audioNote }`; show `audioNote` when non-null (no audio track in the source, undecodable source audio, Opus instead of AAC, or no encodable audio codec). Audio never fails a render. Audio is decoded and treated before `output.start()`, so the whole window sits in memory as float PCM (about 10 MB per minute of 44.1 kHz mono, 21 MB for stereo 48 kHz) and a progress bar does not move during that step | next-phase-amend | P4 | none written; coordinator to fold into the P4 plan |
| P3-d2 | Preview playback: the studio's live preview is video only. To play processed audio P4 can call `treatAudio(track, mode, start, duration)` from `audio.ts` (returns an `AudioBuffer` plus the bitrate) and play it through an `AudioBufferSourceNode` for the preview window; hiss uses a fixed seed so replays are identical. `vintageChain` is O(n) and runs far faster than real time but is synchronous on the main thread, so long windows should be previewed in short pieces or moved to a worker | next-phase-amend | P4 | none written; coordinator to fold into the P4 plan |
| P3-d3 | The CLI's stereo to mono downmix is -3 dB per channel (swresample), not WebAudio's 0.5; with a stereo source the CLI vintage output is 3 dB louder than a plain WebAudio downmix. The port uses `1/sqrt(n)` per channel, exact for stereo and an approximation for 5.1 and other layouts (swresample weights centre and surrounds differently); not tested beyond stereo and mono | note | P4 | none |
| P3-d4 | R1/L6: Playwright WebKit 2388 (Safari 27.2 engine) on localhost supports `AudioEncoder` for both AAC (`mp4a.40.2`) and Opus. Real Safari was not run, and older Safari releases remain unverified; the C10 fallback stays in place and is covered by unit tests with stubbed capabilities, but the Opus path has not been exercised in a real encoder in this suite | note | P4, P5 | none; R1 can be closed by the coordinator with that caveat |
| P3-d5 | Bundle grew from 564 kB to 614 kB (162 kB gzip) with the audio code; Vite still warns above 500 kB and the engine is not code-split | note | P4, P5 | none; L7 still open |
| P3-d6 | The source is decoded fully into memory for the window, and sources with more than 2 channels are not supported by every AAC encoder; `pickAudioCodec` then falls to Opus or video only with a note rather than downmixing | note | P4 | none |

**Master updates written:** none (coordinator owns master.md)
**Next-phase updates written:** none; P3-d1 and P3-d2 are for the coordinator to fold into the P4 plan
**Remaining work and handoff:** P4 builds the studio UI on `createLookRenderer` (P2-d2) and the audio API in P3-d1; it streams output to disk and may add audio preview playback (P3-d2). Open for the coordinator: L6 (Safari AAC) can be marked answered with the WebKit caveat in P3-d4, L11 applied, and R1 closed.
