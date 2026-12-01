# PlayCover repairs

## Environment and inputs

The VM ran macOS 15.7.5 (24G624), reported an Apple M4 Pro (Virtual), and exposed
an Apple Paravirtual Metal device. The user provided these IPAs in Downloads:

| Input file | Bundle ID | Main executable |
| --- | --- | --- |
| `toca-boca-world-v1.140-iosvizor.ipa` | `com.tocaboca.tocalifeworld` | `TocaWorld` |
| `com.roblox.robloxmobile_v2.748.1526_und3fined.ipa` | `com.roblox.robloxmobile` | `Roblox` |
| `Delta-2.747.1486.ipa` | `com.gloop.deltamobile` | `Roblox` |

Each inspected main executable was ARM64 with `cryptid=0`, meaning it was already
decrypted. This was not a complete security audit of the packages. The repair
did not decrypt encrypted executables.

## Installation

Stable PlayCover was installed from its official Homebrew cask:

```bash
HOMEBREW_NO_AUTO_UPDATE=1 brew install --cask playcover/playcover/playcover-community
```

Stable version 3.1.0, build 856, imported and converted Toca World but failed to
launch it. The official 4.0.0-prerelease download was also tried; that application
reported internal version 3.1.0, build 1633. Reimporting still produced the same
scene-creation error. The stable app was retained locally as a backup.

The final Roblox and Delta imports used the prerelease. Import by opening an IPA
with PlayCover, for example:

```bash
open -a /Applications/PlayCover.app "$HOME/Downloads/Delta-2.747.1486.ipa"
```

Converted apps are stored under:

```text
~/Library/Containers/io.playcover.PlayCover/Applications/<bundle-id>.app
```

The working apps still depend on `~/Library/Frameworks/PlayTools.framework`.
Keep that framework installed.

## Observed launch failure

PlayCover converted Toca World's Mach-O build platform to Mac Catalyst
(`LC_BUILD_VERSION` platform 6), but its flat app metadata still included
`LSRequiresIPhoneOS=true` and `CFBundleSupportedPlatforms=[iPhoneOS]`.

PlayCover generated a separate launcher under `~/Applications/PlayCover`.
Most launcher entries were symlinks to the installed app; its Info.plist was
separate in the initial prerelease installation. Toca World's display name had
a trailing space, so the generated path was literally `Toca World .app`.

Toca World failed before a game window with:

```text
FBSWorkspaceErrorDomain Code=2 "Denied"
UIKit applications must check-in via UISApplicationSupportService before creating scenes
NSInternalInconsistencyException: _mainSceneIdentifier should have been set by now!
```

Roblox's initial PlayCover launch failed with the same UIKit scene check-in
rejection. This pointed to app launch/bundle integration rather than establishing
a graphics or encryption failure. Delta was imported and moved directly to the
repaired layout; its original flat launch was not independently tested.

## Unsuccessful attempts

1. Stable and prerelease PlayCover both failed to create Toca World's first scene.
2. Changing only the installed app's metadata was insufficient. The generated
   launcher also had its own metadata and registration. Tests encountered
   permission and missing-executable errors.
3. Updating metadata in both flat bundles and refreshing LaunchServices still
   produced the UIKit scene error.
4. A hybrid layout inside PlayCover's library, exposed through its symlink
   launcher, also failed. The original library app was restored.
5. A separate standard macOS bundle got past scene creation. Unity initially
   exited because its expected root framework/data paths were absent. The
   compatibility links below resolved those missing paths.

These experiments support the separate bundle workaround. They do not prove
that one individual plist key was the sole root cause.

## Working repair

Start from the **PlayCover-converted** app, not the unconverted contents of the
IPA. PlayCover performs the Mach-O conversion and PlayTools integration first.

The new layout is:

```text
<name>.app/
└── Contents/
    ├── Info.plist
    ├── MacOS/
    │   ├── <main executable>
    │   ├── <top-level app-provided .dylib files>
    │   └── Frameworks -> ../Frameworks
    ├── Frameworks/
    ├── PlugIns/
    └── Resources/
```

Other resources were copied to `Contents/Resources`. The copied old resource
signature was removed before signing the new bundle.

The new `Contents/Info.plist` uses:

| Key | Repaired value |
| --- | --- |
| `LSRequiresIPhoneOS` | Removed |
| `CFBundleSupportedPlatforms` | Array containing `MacOSX` |
| `DTPlatformName` | `macosx` |
| `DTSDKName` | `macosx15.0` |
| `DTPlatformVersion` | `15.0` |
| `LSMinimumSystemVersion` | `12.0` |

Bundle identifiers and game versions were preserved. Changing plist SDK fields
does not rebuild the executable or provide newer system APIs.

The `MacOS/Frameworks` link preserves `@executable_path/Frameworks` dependencies.
Toca World's `libswiftIU.dylib` and Delta's `libgloop.dylib` were moved beside
their executables to preserve their `@executable_path` dependencies.

### Signing

Export the **actual entitlements on the converted app**, rather than just the
original entitlements extracted from the IPA. PlayCover composes its own sandbox
entitlements. The command pattern used was:

```bash
codesign -d --entitlements :- "$CONVERTED_APP" > "$ENTITLEMENTS_PLIST"
codesign --force --deep --sign - --entitlements "$ENTITLEMENTS_PLIST" "$NEW_APP"
```

The `:-` argument matters: an earlier test exporting with `codesign -d
--entitlements <filename>` produced readable text, rejected as an invalid blob
when reused for signing. Exporting the XML plist with `:-` corrected that test.

### Toca World: Unity compatibility paths

Unity's iOS code looks for frameworks and data relative to the app root. Add:

```text
Toca World.app/Frameworks -> Contents/Frameworks
Toca World.app/Data       -> Contents/Resources/Data
```

Without the framework path, the app exited before initializing Unity. With only
the framework path, it logged `IL2CPP initialization failed`. With both present,
it initialized Metal and loaded the game.

The tested order signed the standard bundle **first**, then added those root
links. Signing after adding them was rejected with **unsealed contents present
in the bundle root**.

**Limitation:** Toca World's full bundle resource verification still reports
unsealed root contents. It launches on this VM, but this is a local workaround,
not a fully sealed or notarized distributable application.

Roblox Mobile and Delta did not need those root entries. Both passed:

```bash
codesign --verify --deep "$NEW_APP"
```

### LaunchServices and shortcuts

Register and open the new bundle:

```bash
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$NEW_APP"
open -n "$NEW_APP"
```

Desktop shortcuts are symlinks to the `/Applications` bundles. Separate repaired
bundles avoid PlayCover rebuilding its flat launcher on the next library launch.

## Reproduction helper

The included [helper](../scripts/build_catalyst_wrapper.py) consolidates the
layout operations. It exports entitlements privately, creates a new copy, signs
it, and optionally adds the Unity links. It refuses to overwrite a destination
and leaves the source in place.

The individual repair commands were executed and verified in this session. The
consolidated helper was syntax-checked; it was not rerun over the working apps.
On a fresh destination, use:

```bash
python3 scripts/build_catalyst_wrapper.py \
  "$HOME/Library/Containers/io.playcover.PlayCover/Applications/com.tocaboca.tocalifeworld.app" \
  "/Applications/Toca World.app" --unity-root-links

python3 scripts/build_catalyst_wrapper.py \
  "$HOME/Library/Containers/io.playcover.PlayCover/Applications/com.roblox.robloxmobile.app" \
  "/Applications/Roblox Mobile.app"

python3 scripts/build_catalyst_wrapper.py \
  "$HOME/Library/Containers/io.playcover.PlayCover/Applications/com.gloop.deltamobile.app" \
  "/Applications/Delta Mobile.app"
```

Then register/open each bundle. For example, create a desktop shortcut with:

```bash
ln -s "/Applications/Delta Mobile.app" "$HOME/Desktop/Delta Mobile.app"
```

Do not delete saves or replace working apps just to repeat the test. Updating
an IPA in PlayCover does not update the standalone copy; a fresh repaired copy
may be needed after an update.

## Validation

| App | Destination | Observed result |
| --- | --- | --- |
| Toca World 1.140 | `/Applications/Toca World.app` | Title screen, interactive city map/tutorial and mouse input; user subsequently reported no issues |
| Roblox iOS 2.748.1526 | `/Applications/Roblox Mobile.app` | Live Metal renderer, landing page, responsive sign-in button/form |
| Delta 2.747.1486 | `/Applications/Delta Mobile.app` | Live Metal renderer, landing page, responsive sign-in button/form |

Synthetic clicks sent as immediate down/up events were unreliable in the game
UI. Holding mouse-down about **150 ms** before mouse-up worked. This was a
test-driver adjustment, not an app patch.

The supplied Toca IPA showed a third-party modification popup and requested web
sign-in. That request was canceled without entering credentials. Its optional
microphone request was declined; the game still reached the city map.

No Roblox or Delta credentials were entered. Joining experiences, voice,
client-specific functions, account restrictions, and future versions remain
unverified. A successful sign-in screen does not establish those features work.

Original IPAs and PlayCover library entries were retained. The existing native
Mac Roblox installation was preserved. Local rollback material for Toca World
includes its original plist and stable PlayCover app under
`/Volumes/devbox/.playcover`. Repaired bundles depend on the installed PlayTools
framework and existing user/container environment.

## Upstream references

- [Official PlayCover installation docs](https://docs.playcover.io/getting_started/download_playcover)
- [Official PlayCover IPA docs](https://docs.playcover.io/getting_started/download_ipa)
- [Official PlayCover releases](https://github.com/PlayCover/PlayCover/releases)

The workaround and test limits above describe local observations, not an upstream
compatibility guarantee.
