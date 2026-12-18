# Releasing Alpheidae in the Microsoft Store

The point of the Store release: **the Store signs the package it publishes**,
so people who install Alpheidae from it get no SmartScreen warning, a clean
install and uninstall, and updates. The `.exe` built by `rebuild_exe.ps1` is
unsigned and will keep showing the warning; signing that would need a
certificate of our own.

The Store route is an **MSIX package**. Nothing here needs a certificate.

## 1. Once: the app's identity (Partner Center)

1. In [Partner Center](https://partner.microsoft.com/dashboard) choose
   **Apps and games → New product → MSIX or PWA app** and reserve the name
   **Alpheidae**.
2. Open **Product management → Product identity**. Copy three values into
   `build/msix/identity.json` (copy `identity.example.json`):

   | Partner Center | `identity.json` |
   |---|---|
   | Package/Identity/Name | `name` |
   | Package/Identity/Publisher (`CN=...`) | `publisher` |
   | Package/Properties/PublisherDisplayName | `publisher_display_name` |

   They must match exactly or the upload is rejected. They are not secrets
   (every published package carries them) and the file can be committed.

## 2. Build and test the package

```
.venv/Scripts/python.exe build/make_msix.py --check
```

This freezes the program as a folder, wraps it (manifest, logos, resource
index), packs `dist/Alpheidae_<version>.0_x64.msix`, then **registers the
package for your user, runs its self-check inside the package and compares
the report with a run from source, and unregisters it again**. Registering
needs Developer Mode (Settings → System → For developers). Needs the Windows
SDK for `makeappx.exe` and `makepri.exe`.

`--register` leaves it installed so you can use it by hand (Start menu, or
`alpheidae` in a terminal); `--unregister` removes it.

The package is **unsigned on purpose**: upload it as it is.

The version comes from `alpheidae.__version__`; the package version is that
plus `.0` (the Store keeps the fourth number). A new submission needs a
higher version than the last one published.

## 3. The submission

| Section | What to enter |
|---|---|
| Pricing and availability | Free. All markets. Public. |
| Properties | Category **Education** (or Books & reference). Privacy policy URL: `https://github.com/Fallt0earth/Alpheidae/blob/master/PRIVACY.md`. Website: the repository. Support: the repository's issues page. |
| Age ratings | The questionnaire: no violence shown, no user interaction, no purchases, no data sharing. (It is a calculator about historical weapons, with no depictions.) |
| Packages | Upload the `.msix`. Device family: Windows Desktop. |
| Submission options → restricted capabilities | See the `runFullTrust` text below. |
| Store listing | See the draft below. |
| Notes for certification | See below. |

**Why `runFullTrust`** (Partner Center asks):

> Alpheidae is a classic Windows desktop application (Python and Qt, frozen
> with PyInstaller) packaged as MSIX. It needs runFullTrust to run as a
> normal desktop process. It uses no other capability: no network access,
> no background tasks, no access to user files other than the files the user
> opens or saves through the standard file dialogs.

**Notes for certification:**

> No account or sign-in. No network access. To exercise the app: it starts
> on a worked example; press "Calculate", then "Plot vs range" and "Sweep
> all bearings". From a terminal, `alpheidae --self-check report.txt` runs
> the same steps unattended and writes a report ending in "RESULT: OK".
> The app is a research tool for naval historians; it is in English only.

### Listing draft

- **Name:** Alpheidae
- **Short description:** Naval armor penetration, 1905–1945, for historians:
  faithful ports of Nathan Okun's FACEHARD and M79APCLC programs.
- **Description:**

  > Alpheidae answers one question for a naval historian: could this shell,
  > at this range and angle, get through that plate? It is the open-source
  > successor to Nathan Okun's FACEHARD 8.0.
  >
  > Five calculation methods side by side: line-by-line ports of Okun's
  > FACEHARD (face-hardened armor) and M79APCLC (homogeneous armor),
  > checked against tens of thousands of runs of his original programs, and
  > three formulae from the literature (De Marre, Krupp, U.S. Navy
  > empirical) for cross-checking.
  >
  > 53 guns, 91 shells, 31 armors and 37 range tables, each figure with its
  > source. Every result carries an uncertainty bracket, an audit trail of
  > how it was reached and the citations behind it. Where a figure has no
  > source, the program says so instead of guessing.
  >
  > Plot penetration against range, sweep a target round the compass, see
  > what the original programs print for the same shot, and add your own
  > guns and armors.
  >
  > Free, with no account, no ads and no network access. With gratitude to
  > Nathan Okun for sharing his work, and to William Jurens for the
  > exterior-ballistics method.

- **Features:** five penetration methods side by side · the original
  programs' output reproduced · sourced data with citations · uncertainty
  bracket on every result · penetration-versus-range chart · full-circle
  bearing sweep · your own guns and armors
- **Search terms (7 at most):** naval armor, armor penetration, battleship,
  ballistics, FACEHARD, naval history, warship
- **Screenshots:** at least one, 1366×768 or larger, PNG. The four tabs
  (Calculation, Damage, Penetration vs Range, Bearing sweep) make a set.
- **Store logo:** `assets/branding/alpheidae_logo_master.png`, scaled to the
  sizes Partner Center asks for (1:1, 300×300 and up).
- **Copyright:** as in `LICENSE`.
- **Additional licence terms:** Alpheidae is licensed CC BY-NC 4.0; the
  full text and the third-party notices are in the app (About → Third-party
  licences) and in the repository.

## 4. Things to know

- **Where saved entries live.** Installed from the Store, the program still
  sees `%APPDATA%\alpheidae\user_data`, but a folder it creates there is
  really made under `%LOCALAPPDATA%\Packages\<package>\LocalCache\Roaming\`
  and **is deleted when the app is uninstalled**. If that folder already
  existed (from the plain `.exe`), the Store version reads and writes it in
  place. The Manage User Entries dialog shows the real location and opens
  files there (`packaging.on_disk_path`; measured on a registered package).
- **Licences inside the package.** The frozen program contains Qt and
  PySide6 (LGPL v3) and the scientific Python libraries.
  `tools/make_third_party_notices.py` writes their notices at build time
  and the About tab shows them. The LGPL and GPL texts are in
  `build/licenses/`.
- **Content from other people.** Fourteen range tables are as NavWeaps
  prints them, and NavWeaps asks that its content not be used commercially
  without authorization. A free Store listing is the same non-commercial
  use as the free `.exe`, but it is a more public one: worth a word with
  NavWeaps before publishing.
- **Not done by the build:** Microsoft's Windows App Certification Kit. It
  can be run on the package before submitting; the Store runs it anyway.
