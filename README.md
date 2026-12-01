# PlayCover VM fixes

Repairs tested on **2026-12-01** in an Apple Silicon macOS VM:
macOS **15.7.5 (24G624)**, Apple **M4 Pro (Virtual)**, and **Apple Paravirtual** graphics.

| App | Build | Verified result |
| --- | --- | --- |
| Toca World | 1.140 | Interactive city map and mouse input; user subsequently reported no issues |
| Roblox Mobile | 2.748.1526 | Landing page and responsive sign-in screen |
| Delta Mobile | 2.747.1486 | Landing page and responsive sign-in screen |

Use the **Toca World**, **Roblox Mobile**, and **Delta Mobile** desktop shortcuts.
Their repaired bundles are in `/Applications`. The original PlayCover library
launchers are not the working launch path.

Roblox gameplay and Delta-specific functions were **not tested**. No account
credentials were entered during those tests. Results apply to these builds and
this VM; compatibility with other versions is unverified.

- [Diagnosis, attempts, bundle layouts, signing and validation](docs/playcover.md)
- [Reproduction helper for already-converted apps](scripts/build_catalyst_wrapper.py)

This repository contains PlayCover repair documentation and a local wrapper
helper. It contains no IPA files, app binaries, credentials, tokens, device state,
or raw logs.
