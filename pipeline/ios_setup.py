"""Configure Windows IPA export with a locally supplied iPhoneOS SDK."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'runtime'))
def check():
    if sys.platform == 'win32':
        from ios_tools import windows_tools, toolchain_dir
        windows_tools()
        if not (Path(toolchain_dir()) / 'SDL3/lib/libSDL3.a').is_file():
            raise SystemExit('iOS dependency bundle missing. Re-extract the Nativ download.')
    else:
        import subprocess
        result = subprocess.run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'],
                                capture_output=True, text=True, check=True)
        if not (Path(result.stdout.strip()) / 'usr/lib/libSystem.tbd').is_file():
            raise SystemExit('Install Xcode with the iPhoneOS SDK first.')
    print('iPhoneOS SDK is ready.')


if __name__ == '__main__':
    if sys.argv[1:] == ['--check']:
        try: check()
        except Exception as exc: raise SystemExit(f'iOS SDK check: {exc}')
        sys.exit(0)
    from ios_tools import setup
    try:
        sdk = sys.argv[1] if len(sys.argv) > 1 else input('Path to your iPhoneOS SDK folder or ZIP: ')
        setup(sdk.strip().strip('"'), sys.argv[2] if len(sys.argv) > 2 else None)
    except (OSError, ValueError) as exc:
        raise SystemExit(f'iOS setup: {exc}')
