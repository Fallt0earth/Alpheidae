# Exterior Ballistics Module — Provenance & License Trail

**Module:** `src/alpheidae/ballistics/kd/`
**Data:** `data/drag_tables/kd{1,7,8}.csv`
**Implementation cycle:** v1.7 (Item 1, headline feature)

This document is the standalone license shield for the KD-table exterior
ballistics module. It exists so the chain of custody from primary source
to ported code is auditable. Do not edit historical sections after the
initial commit — append future additions below.

---

## 1. Primary source

W. R. Jurens, **"Exterior Ballistics with MICROCOMPUTERS"**,
*Warship International* No. 1, 1984, pp. 56–69.

Local copy of the scanned article PDF (~40 MB):
[Docs/Jurens_Ballistics/Exterior_Ballistics_Jurens_1984.pdf](Jurens_Ballistics/Exterior_Ballistics_Jurens_1984.pdf)
(originally retrieved from generalstaff.org's BBOW archive in 2018; the
PDF metadata is `Adobe Acrobat 9.5.5 Image Conversion Plug-in`,
`CreationDate D:20180317`, indicating an image-only scan).

Author byline note: the article masthead reads "W. R. Jurens" but the
BASIC source copyright (see §2 below) reads "W. J. JURENS". Same person;
the *Warship International* byline contains an apparent typo. Subsequent
literature consistently cites him as "W. J. Jurens".

The article is the canonical English-language exposition of stepped
numerical-integration external ballistics for naval projectiles using
the public-domain US Navy KD drag function families.

## 2. BASIC reference implementations

Two BASIC files accompany the article and are tracked in this repo as
reference material:

- [Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS](Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS)
  — the listing as published in 1984. Copyright header (lines 30–90):

  ```
  COPYRIGHT (C) (1983) W. J. JURENS
   62 FIDLER AVENUE
   WINNIPEG, MANITOBA, CANADA
   R3J 2R7
   PH. 204-837-3125
  ```

- [Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Extra_Tables.BAS](Jurens_Ballistics/Ballistics_Jurens_1984_Extra_Tables.BAS)
  — 2018 extension by user "mksheppard" densifying KD-Sphere, KD7, KD8,
  and adding an M829 long-rod sabot table. Header line 91–94:

  ```
  EXTENDED BY MKSHEPPARD IN 2018
  TO INCLUDE MORE DRAG TABLES FROM
  MACH 0 TO MACH 6 (2,000~ M/SEC)
  ```

  Per the 2018 NavWeaps Forums thread on the subject, mksheppard's
  extension was a friendly densification of the article anchors via
  cubic interpolation, and was sanctioned by Jurens personally.

## 3. License trail

### 3.1 Jurens's 1983 personal license, quoted verbatim from p. 67

> The program given in this paper can be freely reproduced if used in
> strictly non-commercial applications. For those readers who might own
> an Apple computer, I will duplicate the master program on a disk or
> tape if they supply me the necessary blank media.

This is the governing license for the BASIC source and, by reasonable
extension, the KD drag-function tabulations and atmosphere/integrator
formulae as they appear in the article.

### 3.2 Codebase license

This codebase (Alpheidae) is released under
**Creative Commons Attribution-NonCommercial 4.0 International
(CC BY-NC 4.0)** — see [LICENSE](../LICENSE). The "NonCommercial"
clause is the same posture as Jurens's 1983 grant: there is no license
tension between the upstream reference and this implementation.

### 3.3 What this implementation *is*

A Python 3 / scipy port of:
- the **KD8 drag-function table** (§4.1 below), exactly as printed,
- the **KD1 (Gavre Law) and KD7 drag-function tables** (§4.2),
- the **three atmosphere models** (US pre-1945 exponential, British
  power-law, ICAO 4th-order polynomial — BAS lines 1770/1790/1810),
- the **stepped-integration retardation formulae** (BAS lines 870–980).

The Python code cites the originating BAS line ranges in module
docstrings. The integrator itself uses `scipy.integrate.solve_ivp`
with the RK45 (Dormand-Prince) adaptive method rather than Jurens's
three-pass predictor-corrector — RK45 is more accurate, the adaptive
timestep replaces Jurens's velocity-tolerance hack, and the algorithmic
choice is independent of the reference. The math is identical physics;
the integration scheme is a deliberate engineering decision.

### 3.4 What this implementation explicitly does *not* derive from

The repository [`github.com/sjjf/master_exterior_ballistics`](https://github.com/sjjf/master_exterior_ballistics)
is a 2010s-era Python 2 port of the same Jurens BASIC by Sandy Floyd,
released under GPL-3.0. **No source file from that repository was read
or installed during this work.** The reference material consulted was
only:
- this repository's `Docs/Jurens_Ballistics/` (the article PDF + the two
  BAS files);
- direct numerical transcription of the printed drag-table columns from
  the article's PDF page images.

This is documented to keep the transitive license clear: the codebase is
not a derivative of the GPL-3.0 Floyd port and inherits no GPL-3.0
obligations.

## 4. Drag tables shipped — provenance per file

### 4.1 `data/drag_tables/kd8.csv` — modern AP / hood-cap streamlined

Source: article p. 67 column "MACH NO VS KD8 FUNCTION" + cross-check
against the BAS `M(0..46)/K(0..46)` arrays (lines 140–200 of
`Ballistics_Jurens_1984_Original.BAS`). The two are byte-for-byte
identical **except** for entries at Mach 2.55, 2.60, 2.65, 2.70 — the
BAS leaves array slots `M(37..40)` uninitialized (defaulting to 0 in
1980s BASIC). The article tabulates 0.109, 0.108, 0.106, 0.105 at those
Mach numbers; we use those values, treating the BAS gap as a latent
data-entry bug that would have produced zero or negative drag in the
linear-interpolation step around Mach 2.55–2.70 if the projectile slowed
through that band.

### 4.2 `data/drag_tables/kd1.csv` — Gavre Law (Russian/Imperial era)

Source: article p. 68 column "MACH NO VS KD1 (GAVRE) LAW". Not
present in either BAS file. 48 anchor points spanning Mach 0.5–3.2
(5 subsonic anchors at 0.5/0.7/0.8/0.9/0.95, then 0.05 steps from
1.00 to 3.00, then 3.1 and 3.2). VERIFIED (v1.7 review, July 2026):
the shipped CSV was checked value-by-value against the article p. 68
scan (PDF page 20 of `Docs/Jurens_Ballistics/
Exterior_Ballistics_Jurens_1984.pdf`) — all 48 Mach anchors and all
48 KD values are byte-identical. An earlier revision of this
paragraph said "47 anchor points"; that was a miscount of the
two-sub-column layout (28 rows Mach 0.5-2.10 + 20 rows 2.15-3.2).

Use envelope: pre-WWI long-pointed naval projectiles, Tsarist-era
Russian guns, French 1880s-1900s school of design. Out-of-scope for
most WWII analyses but useful for the historian's Cold-War-precursor
work.

### 4.3 `data/drag_tables/kd7.csv` — blunt-nose / pre-modern AP

Source: article p. 68 column "MACH NO VS KD7 FUNCTION". 24 sparse
anchor points spanning Mach 0.5–4.5. We carry the article-original
sparse anchors here, NOT mksheppard's 2018 densified version (which
interpolates onto a 0.05-Mach grid via cubic), to preserve primary-
source provenance. The integrator does linear interpolation between
rows.

## 5. Drag tables NOT shipped this cycle — and why

### 5.1 KD2 — known typesetting error in the article

The article's p. 67 column labeled "MACH NO VS KD2 FUNCTION" prints
**byte-for-byte the same Mach/Cd pairs as the KD8 column to its right**
(both span Mach 0.5 → 4.4 with the identical 46-row sequence
`0.0825, 0.0825, …, 0.0735`). This is almost certainly a typesetting
error in the *Warship International* 1984 edition — KD2 and KD8 are
distinct US Navy drag laws in primary BuOrd material.

We refuse to ship a known-wrong table. If the historian needs KD2 for
a specific research case, the recommended path is to source it from a
US Navy BuOrd Manual scan or Hatcher's *Notebook* and add it as a
follow-on data drop, with the YAML `_sources` block citing the primary.

### 5.2 KD3, KD4, KD5, KD6 — not present in this article

The v1.7 checkpoint speculatively listed "KD1 through KD8" as the
public-domain naval drag-function family. The Jurens 1984 article
publishes only KD1, KD2, KD7, KD8 (plus KD-1938-Law, KD-1940-Law,
KD-Sphere, KD-Arrow). KD3/KD4/KD5/KD6 require primary-source extraction
from US Navy material outside this article and are deferred.

### 5.3 KD-1938-Law, KD-1940-Law, KD-Sphere, KD-Arrow — not currently exposed

Tabulated in the article but out-of-scope for naval-AP analysis:
KD-Sphere is for round shot (pre-modern artillery), KD-Arrow is for
long-rod sabots (post-WWII tank ammunition), KD-1938/1940-Law are US
Army artillery laws (different envelope). They can be added as
`data/drag_tables/{sphere,arrow,kd1938,kd1940}.csv` if the historian
needs them.

## 6. Worked-example fixtures

The article carries graphical worked examples on pp. 64–66 (PDF pages
15–17): nomographs of LOG C vs range at QE=45° for MV 600–920 m/s
(figure 5), and AoF / terminal-velocity vs range for MV=760 (figure 6)
and MV=800 (figure 7) m/s with multiple ballistic-coefficient curves.

These graphs are scanned at insufficient resolution to extract precise
fixture values for parity tests. Instead, the test harness will:

1. Translate the BAS source to Python directly (a 60-line transcription)
   and capture its three-pass predictor-corrector output for several
   shot scenarios as JSON fixtures under
   `tests/fixtures/kd_solver/jurens_3pass_*.json`.
2. Compare our scipy.solve_ivp/RK45 implementation against those
   fixtures within a relaxed tolerance (~1% on V_strike, ~0.5° on AoF,
   ~0.5% on range, ~0.1 s on ToF — the difference is RK45 vs three-pass,
   not a port bug).
3. Cross-check against the Iowa Mk 7 published range table already in
   `data/range_tables/us_16in_50_mk7__ap_mk8__mv2500.csv` for an
   end-to-end physical-plausibility test against primary US Navy data.

## 7. Append-only changelog

**v1.7 cycle, 2026-05-09**: initial commit of provenance doc + KD1/KD7/
KD8 CSVs + sub-package skeleton.
