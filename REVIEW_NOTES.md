# REVIEW_NOTES.md — guidance for `/ultrareview` reviewers

> **For ultrareview reviewers:** read this file before reviewing. It states the
> project's overriding goal, the specific focus areas for this review cycle,
> and the things that look like bugs but are intentional design choices.
> The PR description / branch is large; this file is the steering wheel.

## 0. The single most important thing

**This project is a faithful port of three QuickBASIC source files.** Correctness
is judged against the BAS sources, not against independent physics intuition or
published article values.

The three authoritative BAS sources, kept in-repo:

| Source | Author | Subsystem | Port location |
|---|---|---|---|
| `Docs/facehard/FH80MAIN.BAS` + `FH80SBM1.BAS` + `FH80SBM2.BAS` | Nathan Okun | FACEHARD penetration kernel (~5,000 lines) | `src/alpheidae/calc/facehard/` |
| `Docs/M79APCLC/M79apclc.bas` + `M79lprnt.bas` | Nathan Okun | M79APCLC post-impact damage | `src/alpheidae/calc/m79apclc.py` |
| `Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS` + `_Extra_Tables.BAS` | William Jurens | KD-table exterior ballistics integrator | `src/alpheidae/ballistics/kd/` |

If a Python function appears to disagree with "what the physics should say," the
question is **not** "is the Python right" — the question is "does the Python
match the BAS?" If yes, the Python is correct by definition for this project's
purposes; the disagreement is either a known BAS quirk (which we faithfully
reproduce — see §3) or a port bug.

Every ported function carries a `Port of <FILE>.BAS:<start>-<end>` docstring.
**Verifying a port means opening the cited BAS range and reading it side-by-side
with the Python.** This is the gold-standard review activity for this codebase.

## 1. What this review cycle is mostly about

The v2.0 / v1.7-Item-1 commit (`34309fc`) is the large one under review. Five
distinct workstreams landed in it; please weight your attention accordingly.

### 1a. KD-table exterior ballistics (highest review priority)

**Port target:** `Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS`.

**Port location:** `src/alpheidae/ballistics/kd/`:
- `models.py` — Pydantic models for drag tables and trajectories.
- `drag_tables.py` — CSV loader + cache (KD1, KD7, KD8).
- `atmosphere.py` — three density models + sound speed + gravity. Lines to
  cross-check: `Ballistics_Jurens_1984_Original.BAS:880` (density), `:890`,
  `:1770`, `:1790`, `:1810` (gravity).
- `kd_solver.py` — `scipy.solve_ivp` RK45 integrator with terminal-impact and
  apogee events. Replaces Jurens's manual stepped-Euler loop with a higher-
  order method **but must produce the same trajectory state at impact within
  documented tolerance.**
- `form_factor.py` — `scipy.brentq` inverse solvers for form factor and
  departure QE.

**What I most want a second opinion on:**

1. **Did the scipy RK45 substitution introduce numerical divergence from
   Jurens's stepped-Euler at any flight regime?** Specifically: high-QE
   plunging trajectories (>40° elevation), supersonic mid-flight, near-apogee
   behavior. The KD8 cross-check against Iowa Mk 7 BuOrd table passes within
   ±5% range / ±4° AoF / ±7% V_strike (`tests/test_kd_solver.py`), but those
   tolerances are loose enough that a subtle integrator bias could hide inside
   them. Open `Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS` and
   confirm the differential-equation form in `kd_solver.py:_derivatives` is
   the same one Jurens integrates.

2. **Are the KD-table values byte-identical to the article?** Open
   `data/drag_tables/{kd1,kd7,kd8}.csv` and cross-check against the Jurens
   1984 *Warship International* article (cited in
   `Docs/exterior_ballistics_provenance.md`). Particular attention to KD8
   M(37..40) rows (Mach 2.55-2.70) — the BAS file leaves these uninitialized;
   we used the published article values. See §3.

3. **Form-factor solver convergence.** `tools/fit_form_factor.py` reports
   FF=0.99 with 3.09% scatter for Iowa Mk 7 / Mk 8 AP / US-pre-1945 — that's
   the gold standard. Other tables show higher scatter; the file documents
   why (short-range under-determination of FF, uncertain atmospheres for
   non-USN guns). Confirm the explanation is honest and not papering over a
   solver bug.

### 1b. License / clean-room compliance

**Why this matters specifically here:** Jurens's 1984 article carries a
*personal* license (he hand-wrote that anyone is welcome to use his BAS for
non-commercial work). The Floyd reimplementation of the same algorithm is
GPL-3, which would virally relicense Alpheidae if consulted. The KD-solver
was therefore clean-room reimplemented from the article + BAS only.

**Please verify:**

1. `Docs/exterior_ballistics_provenance.md` — does the citation trail hold up?
   Jurens 1983 personal license quoted verbatim, GPL-3 Floyd explicitly not
   consulted, CC BY-NC 4.0 license chosen for Alpheidae to align with
   Jurens's NonCommercial terms.
2. `LICENSE` — recently switched MIT → CC BY-NC 4.0. Did all references in
   `pyproject.toml`, README, About panel, source headers track the change
   consistently?
3. Any leftover MIT references in code or docs would be a finding.

### 1c. Rename `facehard2` → `alpheidae`

The Python package was renamed throughout. The inner FACEHARD subsystem
(`src/alpheidae/calc/facehard/`) kept its name on purpose — that's the Okun
algorithm scope, not the app scope.

**Please verify:**

1. No `facehard2` import survives in `src/alpheidae/**` or `tests/**`.
2. `pyproject.toml` script entry, `$ALPHEIDAE_DOSBOX_EXE` env var, audit
   strings, README, About panel, exe name all updated.
3. Back-compat shim for `$FACEHARD2_DOSBOX_EXE` still works and emits a
   `DeprecationWarning` (in `src/alpheidae/data/packaging.py`
   `find_dosbox_exe()`).
4. `$APPDATA\facehard2\user_data\` → `$APPDATA\alpheidae\user_data\` migration
   shim handles existing user YAMLs without data loss.

### 1d. Real-world validation suites

Five validation suites landed in `Docs/test_validation_data/` plus
corresponding `tests/test_*_real_world_validation.py` files and
`tools/export_*.py` CSV exporters.

**Please verify:**

1. The reported error percentiles are honest — i.e., the test files don't
   silently drop or downweight outliers to hit a target.
2. The 4.6% real kernel-failure rate for FACEHARD vs Mk 16 Mod 4 / Class A
   excludes only cases where the port matches `FACEHD80.EXE` bit-identically
   under DOSBox (verified via `tools/capture_mk16mod4_fh80_validation.py`).
   I.e., "kernel failure" means "Okun's original code also fails here" — not
   "port disagrees with reality." If you can confirm that distinction reads
   correctly in the test code, that's the key audit.
3. The CSV exporters produce spreadsheet-reviewable outputs for a historian
   to cross-check by hand.

### 1e. CC BY-NC 4.0 license transition

`pyproject.toml`, `LICENSE`, headers — see §1b.

## 2. What NOT to flag (intentional design choices)

These look like bugs at first glance but are explicitly intentional. Flagging
them as findings wastes everyone's time. They are documented in
`Docs/v1.7-CHECKPOINT.md` "cut corner" closure ledger.

| Item | Why it's intentional |
|---|---|
| Vector-path obliquity diverges ~1° from cosine product on simple cases | By design — Okun's formula assumes cosine-product convention; vector path is for arbitrary plate normals. See `geometry/compound_angle.py` and `test_vector_path_close_to_cosine_product_on_simple_belt`. |
| `SETMINEV` alternative dispatch for curved plates above 45° (FH80MAIN.BAS:2018-2028) not ported | Documented limitation in `calc/facehard/damage.py` module docstring. Deferred to v1.8 Item 4 unless historian requests. |
| FF hardcoded to 1.0 in the v1.7 KD-solver GUI | Documented disclaimer in the audit pane. Per-shell form-factor library + KD7-vs-KD8 selection deferred. The historian sees an honest "± error band" warning. |
| KD2 not shipped in `data/drag_tables/` | The KD2 column in the Jurens 1984 article is byte-identical to KD8 (1984 typesetting error). Refused with documentation rather than shipping a duplicate. |
| KD6 not shipped | Not present in the article. Refused rather than fabricated. |
| Jurens KD8 M(37..40) divergence between BAS and our CSV | See §3 — we use the published article values; BAS slots are uninitialized. Intentional and documented. |
| FACEHARD port reproduces Okun's dispatch quirks (e.g., `IF SHAT=0 AND OB <= 45 …`) without "cleanup" | The project goal is faithful reproduction, not modernization. |
| Cut corners #2-14 marked closed in the ledger | These are historical artifacts of the v1.3-v1.6 development cycle. They are *closed*, not open. Only #1 (vector-path obliquity) remains open and is by-design. |

## 3. The "faithfully reproduce BAS bugs" rule

This is unusual enough to call out explicitly:

> When the original BAS has a latent bug, the port matches the BAS behavior
> and documents the divergence from the published article values. We are
> porting source code, not idealised physics.

Concrete example: in `Ballistics_Jurens_1984_Original.BAS`, the KD8 drag-
coefficient array slots `M(37)` through `M(40)` (Mach 2.55-2.70) are
uninitialized — they default to zero. The published article has values
there. **The Alpheidae port matches the BAS** (i.e., reproduces the bug)
because:

1. The historian end-user is studying Okun's and Jurens's published work,
   including its known errata.
2. Faithfully reproducing the BAS means a user can cross-check our outputs
   against the original DOS binary running under DOSBox.
3. "Fixing" the bug silently would create a divergence the historian can't
   audit.

The fix-by-using-article-values lives in `data/drag_tables/kd8.csv` as a
**data-layer choice with provenance**, not a code-layer "correction."

If you see a port behavior that surprises you, **the first question is "does
the BAS do this?"**, not "is this a bug?". Open the cited BAS line range
before flagging.

## 4. Repo-specific conventions to keep in mind

- **Sign convention:** angles are stored **from-normal** (0° = right-angles,
  90° = grazing) inside the kernels. Conversions happen at
  `geometry/compound_angle.reduce_to_net_obliquity`. Never expose from-face
  or from-horizontal angles past that boundary.
- **Pydantic strict mode:** all models use `extra="forbid"`. Adding a YAML
  field requires adding it to the model — silent acceptance is off by design.
- **Citation discipline:** every numeric YAML field traceable to a primary
  source carries a `_sources:` block. Unsourced PQFs MUST set
  `is_sourced: false` and list `pqf_neighbors`.
- **No fabricated values.** When data is missing, refuse with documentation
  rather than guess.
- **Test discipline:** `541 passing, 0 xfailed, 1 skipped` at v2.0 close.
  Every kernel change must keep this. Adding xfails requires explicit BAS-
  line documentation in `tests/test_facehard_parity.py:_KNOWN_PORT_GAPS`
  (currently empty).
- **Kernel work lands before GUI work.** Every commit must keep `pytest`
  green; the calc layer is the gate.

## 5. How to run the validation locally

```powershell
# Full suite — must remain ≥ 541 passing, 0 xfailed
$env:QT_QPA_PLATFORM = "offscreen"
.venv\Scripts\python.exe -m pytest

# KD-solver focused
.venv\Scripts\python.exe -m pytest tests/test_kd_solver.py tests/test_kd_atmosphere.py tests/test_kd_drag_tables.py -v

# FACEHARD parity (bit-identical to FACEHD80.EXE under DOSBox)
.venv\Scripts\python.exe -m pytest tests/test_facehard_parity.py -v

# Real-world validation suites
.venv\Scripts\python.exe -m pytest tests/test_facehard_real_world_validation.py tests/test_m79apclc_real_world_validation.py tests/test_brit_us_german_armor_validation.py -v

# Form-factor cross-check tool
.venv\Scripts\python.exe tools/fit_form_factor.py

# Validation report regen
.venv\Scripts\python.exe tools/validate_kd_vs_range_tables.py
```

## 6. Where to look first

If your review window is limited, prioritise in this order:

1. **`src/alpheidae/ballistics/kd/kd_solver.py`** vs
   `Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS:880-1810` —
   does the differential-equation form match? Does the integrator
   substitution preserve trajectory state at impact?
2. **`data/drag_tables/kd8.csv`** vs the Jurens 1984 article — byte-identical?
3. **`Docs/exterior_ballistics_provenance.md`** + `LICENSE` — does the
   license-shield story hold up?
4. **`tests/test_facehard_real_world_validation.py`** — is the 4.6%
   "kernel failure" categorisation methodology honest?
5. **`tests/test_facehard_parity.py`** — still bit-identical to FH80 under
   DOSBox? (This is the existing gate; a regression here is the highest-
   severity possible finding.)

If you have additional time:

6. Rename audit (§1c) — any stale `facehard2` references in code or docs?
7. Cut-corner closure ledger in `Docs/v1.7-CHECKPOINT.md` §"Carried-forward"
   — are any items marked closed actually still partly open?

Thanks for the review.
