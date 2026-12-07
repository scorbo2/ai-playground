# Issue #97 — Velvet Voice: `issue_97_velvet_voice_qfn` vs `issue_97_velvet_voice_q4`

Reviewed against `1.6-dev` (`f1156d0`), branches `aa07751` (qfn) and `cff34c9` (q4).
Engine reference checkout: `~/TTS/VelvetVoice` (`velvet_tts` 0.7.0).

Scope of the review: full read of both `impl/server_velvetVoice.py` files and docs,
both test suites run green, plus independent verification of every claim either
author makes about pydantic, the engine, or the KV cache. Verification commands and
their output are inline so this document can be re-run.

| | qfn | q4 |
| --- | --- | --- |
| Server lines | 1096 | 761 |
| Engine doc lines | 297 | 186 |
| Test lines | 697 | 571 |
| Total diff | +2754 / −28, 25 files | +1844 / −6, 20 files |
| Files touched outside the new engine | `server_pocketTTS.py`, `pocket_tts_capabilities.json`, `test_server_pocketTTS.py`, `stubs/soundfile.py`, `AGENTS.md` | `.gitignore`, `AGENTS.md` |
| Voice sources exposed | clip / `voice_description` (+emotion, gender, speed, pitch) / 27-name enum | clip / preset name (free-form `str`) |
| Full suite | passes | passes |

Neither branch touched `RELEASE_VERSION` or `SCHEMA_VERSION` — correct for a new
engine (AGENTS.md rule 4). Both registered in all six contract tests, `_bootstrap.py`,
`update_snapshots.py`, `impl/README.md`, `README.md`, and `docs/04`.

---

## The PocketTTS question, answered

Both implementations had to decide where the `voice` enum comes from. The two answers
are the entire difference between the branches.

**qfn** hard-coded the bundled voice names into a `Literal`
(`impl/server_velvetVoice.py:265`, `:300`):

```python
PRESET_VOICES = ("alba", "anna", "azelma", ... "vera")   # 27 names
PresetVoice = Literal[PRESET_VOICES]
```

Those 27 names are identical *as a set* to PocketTTS's
`_ORIGINS_OF_PREDEFINED_VOICES` — same Les-Mis-named recordings, because VelvetVoice is
a Pocket-TTS descendant (`~/TTS/VelvetVoice/information/characters.txt` is the same
list). Two `Literal`s with the same member set is the exact landmine
`canonical_language_codes()` exists for, and qfn's diagnosis is correct rather than
cargo-culted (reproduction below).

**q4** never built that `Literal` (`impl/server_velvetVoice.py:266`): `voice` is
`str | None`, validated at request time against the *loaded checkpoint* via
`_preset_voices()` → `frozenset(engine.tts._bundle_data["voices"])`, unknown name → 400
listing what the bundle offers. No `Literal` ⇒ no shared member set ⇒ **no reason to
touch PocketTTS, the PocketTTS snapshot, or the shared `soundfile` stub**.

q4 also states the upstream fact correctly: the vendor's `pyproject.toml` has
`exclude = ["information*"]`, so the voice table never ships in the wheel and there is
nothing importable to derive an enum from. qfn's comment ("the engine publishes no table
of them") is wrong — `information/characters.txt` *is* the published table, the wheel
just excludes it. That distinction is why a copy of it rots.

### Reproduction: the collision is real, and it needs the fleet to fire

CPython compares/hashes `Literal` by the frozenset of its args:

```console
$ python3 -c "from typing import Literal
A=('x','y','z'); B=('z','y','x')
print(Literal[A]==Literal[B], hash(Literal[A])==hash(Literal[B]))"
True True
```

Two modules alone do **not** collide — each keeps its own order. Add any third server
module and the contamination appears. On the qfn branch with `server_pocketTTS.py` and
`test_server_pocketTTS.py` reverted to `1.6-dev` (i.e. the unfixed state), velvet
imported last:

```console
$ python3 impl/tests/update_snapshots.py && head -3 impl/tests/snapshots/velvet_voice_capabilities.json  # enum
velvet voice enum: ['cosette', 'marius', 'javert', 'alba', 'jean', 'anna', 'vera', ...]   # ← PocketTTS's dict order
```

Minimum trigger found by bisection (one extra server module is enough):

```console
extra=-                    velvet enum head: ['alba', 'anna', 'azelma']      # clean
extra=server_chatterbox    velvet enum head: ['cosette', 'marius', 'javert'] # contaminated
extra=server_luxTTS        velvet enum head: ['cosette', 'marius', 'javert'] # contaminated
extra=server_qwen3TTS      velvet enum head: ['cosette', 'marius', 'javert'] # contaminated
```

This is the same mechanism that shipped the Ming language-enum bug
(`impl/tests/test_language_contract.py:255`), including the "invisible unless the whole
fleet is loaded" property.

### Fleet audit of shared enum member sets

```
1.6-dev, 15 servers .................. shared-set collisions: 0
qfn  + server_velvetVoice, 16 servers  shared-set collisions: 0   (both declare sorted)
q4   + server_velvetVoice, 16 servers  shared-set collisions: 0   (no shared set at all)
```

qfn is clean only because two unrelated servers now hand-maintain the same sorted
order. q4 is clean because the invariant is not needed. Audit script at the end.

**Bottom line:** qfn's PocketTTS change is correct and necessary *given a design
decision made three files earlier in a different server*. That is what scope explosion
looks like in this repo.

---

## Overall impression

Grudging respect. Both branches actually ran on real hardware (`/tmp/velvet-qfn-live.log`,
`/tmp/velvet-q4-live.log` and the produced WAVs are still on disk), both suites pass,
and neither fiddled with the version constants. qfn's per-mode VRAM/RTF table and its
`load_mode` field gating (422 at the boundary instead of an engine `RuntimeError`
arriving as a 500) are the best engine doc in the repo.

It is not over-engineered in the usual sense. It is *over-committed*: roughly 150 lines
(voice table + drift detector + two-file collateral in another engine + a shared-stub
edit) exist solely to service one enum that did not need to be an enum.

---

## 🐛 Bugs & Edge Cases

### 1. No upper bound on the reference clip → engine failure surfaces as a 500

`impl/server_velvetVoice.py:1074` (qfn) checks `duration < MIN_PROMPT_DURATION_S` and
nothing else, while `MAX_AUDIO_B64_LEN` admits ~156 s. Measured ceiling, using the
branch's own `envs/velvetvoice/.venv` and the local `velvet_small.pt`:

```console
rate 48000 capacity 512 device cuda:0
  5s  ACCEPTED
 20s  ACCEPTED
 35s  ACCEPTED
 40s  ACCEPTED
 41s  ValueError: Voice reference exceeds available KV capacity. Use a shorter reference...
 50s  ValueError: Voice reference exceeds available KV capacity. ...
 70s  ValueError: Voice reference exceeds available KV capacity. ...
```

In qfn that `ValueError` from `use_voice()` falls into `except Exception` at `:940` →
**HTTP 500 with a traceback**. q4 declares `MAX_PROMPT_DURATION_S = 40.0`, enforces it
at the boundary with a 400, and its comment ("measured … between 40 s (502 slots,
accepted) and 41 s (rejected)") is exactly right.

**Fix:** take q4's window and its `reference_audio.max_duration_s`.

### 2. KV-budget text failures are also 500s

Same root cause: engine `ValueError`s are never classified. Verified on GPU —
a 900-word single chunk, and a 923-char paragraph paired with a 35 s clip:

```console
text chars: 923
ref=/tmp/kv_35.wav: ValueError: A text chunk or voice prompt exceeds KV capacity. ...
ref=alba:           generated 43.7s audio
huge text alone:    ValueError: A text chunk or voice prompt exceeds KV capacity. ...
```

qfn → 500. q4 wraps `use_voice()` and `generate()` in `except ValueError` → 400 with
advice a client can act on. At 3 a.m. this is the difference between a clean 400 and a
mystery 500.

### 3. `_make_described_voice` runs outside `_synthesis_lock`, and the voice generator has no lock

`:890` calls `model.generate_voice(...)`; the lock is taken at `:894`. Grepping the
vendor for locks:

```console
$ grep -rn "Lock\|threading" velvet_tts/ --include=*.py
velvet_tts/engine.py:3:import threading
velvet_tts/engine.py:73:        self._lock = threading.Lock()
velvet_tts/text_normalizer/model_cpp.py:6:from threading import Lock
velvet_tts/text_normalizer/model_cpp.py:30:        self._lock = Lock()
```

Nothing in `velvet_tts/controls/`. Meanwhile `VoiceLibrary.generate` drives
`lru_cache`d, process-wide-shared `SentenceTransformer` and `MioCodec` instances
(`velvet_tts/controls/search.py:36-48`). Two concurrent `voice_description` requests
mean concurrent inference on shared modules, *plus* GPU work overlapping a generation
that is politely holding the lock. qfn's own new AGENTS.md bullet — "*its own lock
covers each call, not the pair*" — is the argument against this.

**Fix:** move the `generate_voice()` call inside `_synthesis_lock`. The normalizer call
at `:879` *is* correctly outside: `SpeechTextNormalizer` really does own a `Lock`
(`model_cpp.py:30`, used at `:140`). Credit where due.

### 4. Missing `except HTTPException: raise` before the catch-all (`:940`)

Nothing raises `HTTPException` inside that `try` today (`_check_reference_audio` runs
before it), so this is latent rather than live — but the first boundary check added
inside the `try` gets its 400 laundered into a 500. q4 has the three-line guard.

### 5. The advertised enum can lie, and the failure is a 500

`_voice_name_drift()` / `_warn_on_voice_name_drift()` (33 lines + 2 tests) only log.
A name `/capabilities` recommends that the bundle lacks reaches the engine and becomes a
500. Warning-only is a defensible call; the missing-name path should still be a 400, as
in q4.

### 6. First-request download storm behind `load_mode=all`

`VELVET_VOICE_LOAD_MODE=all` pre-loads the *engine's* weights, but
`ibm-granite/granite-embedding-small-english-r2` (via `sentence-transformers`),
`Aratako/MioCodec-25Hz-24kHz` and the ~360 MB WavLM file are `lru_cache`d lazily inside
`VoiceLibrary.generate`. qfn's own doc admits this (`server_velvetVoice.md` ~line 109);
the first `voice_description` request on a fresh box still pulls hundreds of MB inside
the request. Warm them at startup or put it in the Quickstart as an SLO hazard.

### 7. `DEVICE_ALLOW_INDEX=True` interacts with an engine quirk

`velvet_tts/pipeline.py`: `if self.device == 'cuda:0': batch_size = 32`. So
`VELVET_VOICE_DEVICE=cuda:0` silently changes the engine's batch size (and VRAM profile)
compared with `cuda`. Not qfn's bug, but a gotcha that belongs in its
`server_velvetVoice.md` since the ordinal is permitted.

### 8. q4's mirror-image hole

If `_bundle_data` is unreadable, `runtime.voices is None` and validation is skipped, so
a `voice` like `"nope/"` reaches `VelvetTTS._voice_source()` → `FileNotFoundError`,
which is not a `ValueError` → 500. Two lines of
`except (ValueError, FileNotFoundError)` closes it.

---

## ⚡ Performance

- **No voice-state cache:** justified in prose and consistent with the engine
  (`_prepare_voice` re-encodes on every `use_voice`; no path cache). Logs show 0.12–0.15 s
  total per request. Leaving ~50 ms of repeat-clip reuse on the table versus PocketTTS's
  LRU — a comment, not a defect.
- **Normalizer outside the lock:** correct, and a real win (~0.34 s not queued).
- **Cost of the extra subsystems is measured and honest:** 528 MiB → 1.6 GB → 1.65 GB
  VRAM and 2.5 → 3.8 GB RSS by mode. This is the kind of doc the repo asks for
  (AGENTS.md "Where things live": measured numbers go in the per-engine doc).

---

## 🔒 Security

- Payload valve aliased as `MAX_AUDIO_B64_LEN`, `max_length=` on the field, comment
  names its sample rate and the arithmetic divides — `test_payload_cap_contract.py` is
  satisfied. 422 redactor registered. `fid` discipline is by the book (first statement,
  every request-scoped log line, every 500 `detail`).
- `_preview()` writes up to 60 chars of client text *and* the voice description into the
  log (`:970`, `:1003`). Most fleet servers log `text_len` only. Worth a comment as a
  deliberate choice, or drop to `text_len`.
- Bug #1 means an unauthenticated caller can produce full engine tracebacks (with temp
  paths in the message) on demand. Fixing #1 largely fixes this.
- 500 `detail` echoing raw engine exceptions is a fleet-wide pattern, not a qfn sin;
  noted only because #1 and #2 increase how often it is reachable.

---

## 🧼 Quality & Style

- **AGENTS.md:** the new "Shared `Literal` member sets" bullet is a good rule that
  generalises the language lesson. The `(chatterbox, kittentts, omnivoice, velvetvoice)`
  enumeration added inside the `envs/` bullet is precisely the rot the file's own budget
  rule warns about; q4 left that sentence alone.
- **`README.md` changelog overclaims:** "a contract test now keeps any two servers from
  sharing a member set again" — no such test exists in the branch.
  `grep -rn "member set" impl/tests/ tts-engine-common/tests/` finds one comment and no
  assertion. Ship the test (below) or delete the sentence.
- **Shared stub edit:** adding `info.format = "WAV"` to `impl/tests/stubs/soundfile.py`
  is honest, but it permanently caps the stub at "can only ever claim WAV", so every
  future format gate must monkeypatch. q4's
  `raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WAVE"` is equally precise and needed
  no shared-stub change.
- `del _runtime.model` at `:615`, immediately before `_runtime = None`, is theatre.
- **Keep:** the `load_mode`-derived gating (`_NORMALIZER_NOTE`,
  `VOICE_GENERATOR_UNAVAILABLE`, 422 instead of engine `RuntimeError`) and the
  import-time config validation that names the offending variable — both are better than
  the equivalent in q4 and should survive any merge.
- **Stub fidelity** (faithful `AVAILABLE` copy with an ordering rationale; mirrored
  constructor refusals) is exemplary and matches the documented stub↔engine convention.
- q4's omission: it did not update the `impl/README.md` test-coverage paragraph, which
  qfn did.
- Control envelopes verified against the vendor: `information/character_creation.md`
  gives `speed 0.5–1.5`, `pitch -5.0–5.0`, `emotion_strength 0.0–2.0`,
  `gender_strength 0.0–1.0` — qfn's `SPEED_MIN`/`PITCH_MAX`/etc. match exactly.

---

## Recommendation

**Merge q4's shape, port qfn's features.**

1. Base on q4: no PocketTTS collateral, no shared-stub change, correct error classes
   (400 vs 500), measured 3–40 s window, `except HTTPException: raise`, voice names read
   from the loaded bundle instead of a copy that can drift.
2. Cherry-pick qfn's `normalize_text` and `voice_description` (+ emotion/gender/
   speed/pitch) — that is the engine's headline feature and q4 declines it entirely. Move
   the generator call inside `_synthesis_lock` and route failures through q4's
   ValueError→400 mapping.
3. Keep qfn's `VELVET_VOICE_*` naming, `requires-python = ">=3.12"` rationale,
   `env-prefix = "VELVET_VOICE"`, VRAM/RTF tables and `load_mode` documentation — all
   better than q4's equivalents.
4. Add the shared-member-set audit test; drop the changelog sentence until it exists.
5. Fix q4's `FileNotFoundError` hole (#8) while in there.
6. Loose end for either branch: `/tmp/velvet_voice_rest_api/` still holds 8 staged
   clips (all 240044 bytes, i.e. the same reference clip, UUID-named) left over from the
   Dec-6 bring-through sessions. Provenance unverified, and it is *not* the GPU-free
   suite: re-running `pytest -k "staged or cleanup or 500"` adds zero files, so the
   `finally: cleanup_temp(...)` path is exercised and does delete. Debris from killed
   workers is expected for any per-request-delete scheme — but neither doc says what
   reclaims the directory on a long-lived box. One sentence each ("wipe
   `$TMPDIR/velvet_voice_rest_api` to reclaim disk") closes it.

If qfn is merged as-is instead, items **1, 2, 3 (lock), 4 (`HTTPException`)** are
blockers, not nits — and the PocketTTS enum reorder must be called out to that engine's
owner, since it changes a client-visible `/capabilities` enum for an engine this ticket
never touched.

**Verdict: 🔧 Fix these and I'll sign off** — for qfn after the four blockers; the
q4-based merge described above can ship today.

