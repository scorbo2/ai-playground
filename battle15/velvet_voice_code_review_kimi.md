# Issue #97: VelvetVoice implementation review

Grudgingly, both are substantive implementations: the required plumbing is present, the tests pass, and both synthesize real audio. But **`qfn` is the better merge base**. `q4` has better prompt-budget handling, then torpedoes itself by committing a 278 MB model checkpoint. Ah yes, `git add -A` claims another victim.

**Recommendation: merge `qfn` after targeted fixes, borrowing several details from `q4`. Neither should merge unchanged.**

## Verification performed

- Full suite:
  - `qfn`: **1844 passed, 83 skipped**
  - `q4`: **1816 passed, 82 skipped**
- Live-tested with actual `velvet_tts` on an RTX 4070:
  - Both returned capabilities matching their snapshots.
  - Both produced valid 48 kHz mono WAVs for preset voices and reference cloning.
  - `qfn` also successfully handled described voices, voice controls, and text normalization.
  - `q4` correctly returned 400 for unknown voices and 41-second references.
  - `qfn` incorrectly returned **500** for both a 41-second reference and a whitespace-only voice description.

## Skill compliance

Both implementors followed the structural workflow well:

- Server, engine documentation, test module, stub, snapshot, and uv environment exist.
- All six cross-server contract registries were updated.
- `_bootstrap.py`, snapshot generation, README engine lists, and environment documentation were updated.
- Device parsing, shared WAV encoding, request IDs, payload caps, language handling, and validation handlers are wired correctly.

The departures:

- **`qfn` is more faithful overall.** It also updates the environment list in `AGENTS.md`, the test inventory, and handles the Pocket TTS `Literal` schema collision. That Pocket TTS change is justified, not random scope creep.
- **`q4` misses some registration/documentation details**: notably the `envs/` entry in `AGENTS.md` and the fake-synthesis test inventory.
- **Both violate the reproducibility documentation rule.** `q4` explicitly promises “bit-identical on CUDA”; `qfn` promises “byte-identical output.” Project instructions require near-exact CUDA language, never bit-exact guarantees.
- Engine research was mixed:
  - `qfn` found and exposed more engine functionality but missed the real prompt ceiling and supported `auto` device.
  - `q4` found those two details but deliberately left major engine features unwired.

## 🐛 Bugs & Edge Cases

### `qfn`

1. **Valid client input failures become 500s.**
   - A 41-second WAV reaches `use_voice()` and returns:
     `500 Voice reference exceeds available KV capacity`.
   - The comment at `impl/server_velvetVoice.py:291` claiming the engine accepts references of any length is simply wrong.
   - Shared text/reference KV overflow during generation likewise becomes a 500.
   - **Fix:** adopt `q4`’s approximately 40-second preflight limit, advertise `max_duration_s`, and convert the engine’s known prompt-budget `ValueError`s into actionable 400s.

2. **Whitespace-only descriptions produce a 500.**
   - `voice_description="   "` passes `min_length=1`, then upstream raises `ValueError("Give a nonempty voice description")`.
   - **Fix:** add a whitespace-rejecting validator so this is a 422 before any model work.

3. **Described-voice generation is not serialized.**
   - `_make_described_voice()` runs outside `_synthesis_lock` at `impl/server_velvetVoice.py:890`.
   - The documentation calls this “only per-request disk I/O.” Apparently disk I/O now includes a SentenceTransformer and a neural codec.
   - It uses shared lazy `_encoder()`/`_codec()` caches; concurrent cold requests can duplicate initialization or concurrently exercise shared models.
   - **Fix:** add a dedicated voice-generator lock around `model.generate_voice()`. The normalizer can remain outside the TTS lock because it has its own.

4. **Supported `auto` device mode is rejected.**
   - `DEVICE_FAMILIES = ("cuda", "cpu")` contradicts upstream’s explicit `device == "auto"` handling.
   - `q4` correctly declares `("auto", "cpu", "cuda")`.
   - **Fix:** port `q4`’s declaration and documentation.

### `q4`

1. **Reference staging sits outside the request’s protected block.**
   - `write_temp_audio()` runs at line 607, before the `try/finally` beginning at line 623.
   - Staging failures therefore bypass the handler’s fid-qualified 500 path and cleanup structure.
   - **Fix:** move source preparation/staging into the protected block; `qfn` does this better.

2. **Feature coverage is deliberately incomplete.**
   - No text-prompted voices, emotion/gender/pitch/speed controls, or neural normalization.
   - That is a scope choice, not an implementation bug, but “if you want either, wire the call” is less useful than `qfn`’s already working implementation.

3. **The free-form preset field is less informative.**
   - Runtime voice discovery and unknown-voice 400s are good.
   - However, `/capabilities` cannot present the available presets as an enum. `qfn`’s static enum is more UI-friendly and includes bundle-drift detection, although it carries more maintenance risk.

## ⚡ Performance

- Common-path performance is effectively a tie: both call the same `use_voice()` + `generate()` pair under a lock, and warm cloning took roughly **0.14 seconds** in my live checks.
- `q4`’s `load_mode="tts"` gives a lighter default deployment. `qfn` defaults to `all`, but at least exposes `VELVET_VOICE_LOAD_MODE=tts` for the same trade-off.
- **`qfn` under-reports generation timing.** Its timer starts after normalization and described-voice generation:
  - Live described-voice request: approximately **3.55 seconds end-to-end**
  - Reported synthesis time: approximately **0.12 seconds**

  That makes `time_used` and RTF look awfully impressive by the simple expedient of not timing the expensive part. Move the timer earlier or explicitly report separate preparation and TTS timings.

## 🧼 Quality & Style

- **`q4`’s checkpoint is an absolute merge blocker.**
  - `velvet_models/tts_backbone/velvet_small.pt`
  - **278,377,469 bytes (~265 MiB)**
  - Redundant with the HuggingFace downloader and beyond GitHub’s normal 100 MB file limit.
  - It must be removed from branch history, not merely deleted in a follow-up commit.
- `qfn`’s documentation needs a little less confidence and a little more accuracy:
  - `VelvetTTS.from_pretrained()` does not exist in the documented performance table.
  - The changelog claims a generic shared-member-set contract test was added; no such test was added.
- `q4` repeatedly describes the small bundle as approximately 500 MB despite committing the actual approximately 278 MB file.
- Both servers are excessively verbose, but the comments generally document real engine traps rather than narrating the obvious. I’ll allow it. This time.

## Merge decision

**Choose `qfn`.** It has broader working engine support, better overall skill compliance, stronger test coverage, cleaner repository contents, and no history-rewriting disaster. Before merging:

1. Port `q4`’s prompt ceiling and 400 handling.
2. Port `q4`’s `auto` device support.
3. Reject whitespace-only descriptions.
4. Serialize described-voice generation.
5. Correct timing and reproducibility claims.

**🔧 Fix these and I’ll sign off.**
