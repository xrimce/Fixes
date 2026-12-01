#!/usr/bin/env python3
"""Build a separate macOS bundle from an app already converted by PlayCover.

See docs/playcover.md for tested versions and signing limitations.
The consolidated helper has been syntax-checked; original repairs used the
individual equivalent commands. It does not decrypt or convert Mach-O files.
"""
import argparse
import os
import pathlib
import plistlib
import shutil
import subprocess
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=pathlib.Path)
    parser.add_argument('destination', type=pathlib.Path)
    parser.add_argument('--unity-root-links', action='store_true',
                        help='Add root Data/Frameworks links AFTER signing; full resource verification will fail.')
    args = parser.parse_args()
    if sys.platform != 'darwin':
        parser.error('This helper requires macOS.')
    source = args.source.expanduser().resolve()
    destination = args.destination.expanduser().absolute()
    if os.path.lexists(destination):
        parser.error('Destination already exists; choose a new .app path.')
    if destination.suffix != '.app':
        parser.error('Destination must end in .app.')
    if source == destination or source in destination.resolve().parents:
        parser.error('Destination must be outside the source bundle.')
    info_path = source / 'Info.plist'
    if not info_path.is_file() or (source / 'Contents').exists():
        parser.error('Source must be a flat PlayCover-converted .app bundle.')
    info = plistlib.loads(info_path.read_bytes())
    executable = info['CFBundleExecutable']
    if pathlib.Path(executable).name != executable or not (source / executable).is_file():
        parser.error('Source executable is missing or has an unsupported path.')
    if args.unity_root_links and not (source / 'Data').is_dir():
        parser.error('Unity root links require a source Data directory.')
    # Check the source before creating the destination. This helper cannot
    # substitute for PlayCover's Mach-O conversion.
    load_commands = subprocess.check_output(['otool', '-l', str(source / executable)], text=True)
    if not any(line.strip() in ('platform 6', 'platform MACCATALYST')
               for line in load_commands.splitlines()):
        parser.error('Executable does not report Mac Catalyst platform 6; import through PlayCover first.')

    with tempfile.TemporaryDirectory(prefix='playcover-wrapper-') as temp:
        entitlements = pathlib.Path(temp) / 'entitlements.plist'
        exported = subprocess.check_output(['codesign', '-d', '--entitlements', ':-', str(source)])
        plistlib.loads(exported)  # Reject readable text or invalid export.
        entitlements.write_bytes(exported)
        entitlements.chmod(0o600)

        contents = destination / 'Contents'
        resources = contents / 'Resources'
        contents.mkdir(parents=True)
        # Preserve framework symlinks, file modes and converted binaries.
        subprocess.run(['/usr/bin/ditto', str(source), str(resources)], check=True)
        info.pop('LSRequiresIPhoneOS', None)
        info.update(CFBundleSupportedPlatforms=['MacOSX'], DTPlatformName='macosx',
                    DTSDKName='macosx15.0', DTPlatformVersion='15.0',
                    LSMinimumSystemVersion='12.0')
        (contents / 'Info.plist').write_bytes(plistlib.dumps(info))
        (resources / 'Info.plist').unlink()
        macos = contents / 'MacOS'
        macos.mkdir()
        for item in list(resources.iterdir()):
            if item.name == executable or item.suffix == '.dylib':
                shutil.move(str(item), str(macos / item.name))
        for name in ('Frameworks', 'PlugIns'):
            if (resources / name).exists():
                shutil.move(str(resources / name), str(contents / name))
        if (contents / 'Frameworks').exists():
            (macos / 'Frameworks').symlink_to('../Frameworks')
        old_signature = resources / '_CodeSignature'
        if old_signature.is_symlink():
            old_signature.unlink()
        elif old_signature.exists():
            shutil.rmtree(old_signature)
        subprocess.run(['codesign', '--force', '--deep', '--sign', '-', '--entitlements',
                        str(entitlements), str(destination)], check=True)
        subprocess.run(['codesign', '--verify', '--deep', str(destination)], check=True)
        if args.unity_root_links:
            (destination / 'Frameworks').symlink_to('Contents/Frameworks')
            (destination / 'Data').symlink_to('Contents/Resources/Data')
            print('Unity links added after signing. Full bundle resource verification now reports unsealed root contents.')
    print(f'Created {destination}. Source preserved. Register/open manually as documented.')


if __name__ == '__main__':
    main()
