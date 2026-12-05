"""Configure Windows IPA export with a locally supplied iPhoneOS SDK."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'runtime'))
from ios_tools import setup

if __name__ == '__main__':
    try:
        sdk = sys.argv[1] if len(sys.argv) > 1 else input('Path to your extracted iPhoneOS SDK folder: ')
        setup(sdk.strip().strip('"'), sys.argv[2] if len(sys.argv) > 2 else None)
    except (OSError, ValueError) as exc:
        raise SystemExit(f'iOS setup: {exc}')
