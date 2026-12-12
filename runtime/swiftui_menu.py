"""Validate the precompiled iOS SwiftUI menu; no Swift compiler is needed by exporters."""
import hashlib
import json
from pathlib import Path

def bundle_directory(toolchain, root, override=None):
    if override:
        return Path(override)
    candidate = Path(toolchain) / 'NativMenu'
    return candidate if (candidate / 'manifest.json').is_file() else Path(root) / 'ios-menu'

def version(value):
    parts = tuple(int(part) for part in str(value).split('.'))
    return parts + (0,) * max(0, 3 - len(parts))

def link_flags(directory, sdk, architecture, platform):
    root, sdk = Path(directory), Path(sdk)
    try:
        data = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
        if data.get('abi') != 2: raise ValueError('menu bridge ABI does not match this runtime; rebuild the menu library')
        if data['version'] != 1 or data['architecture'] != architecture or data['platform'] != platform:
            raise ValueError('archive architecture/platform does not match this build')
        sdk_version = json.loads((sdk / 'SDKSettings.json').read_text(encoding='utf-8'))['Version']
        if version(sdk_version) < version(data['sdk']):
            raise ValueError(f"menu requires SDK {data['sdk']} or newer (found {sdk_version})")
        hashes = data['sha256']
        if not isinstance(hashes, dict): raise ValueError('invalid archive hashes')
        if 'libNativMenu.a' not in hashes or not any(name.startswith('compat/') for name in hashes):
            raise ValueError('menu archive or Swift compatibility libraries are missing')
        for name, digest in hashes.items():
            path = root / name
            if path.resolve().parent not in (root.resolve(), (root / 'compat').resolve()) or not name.endswith('.a'):
                raise ValueError('invalid archive path in manifest')
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f'{name} does not match its manifest')
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise ValueError(f'SwiftUI menu at {root}: {exc}. Install the current iOS library bundle or run runtime/platform/ios/setup-toolchain.sh on macOS.') from exc
    return [str(root / 'libNativMenu.a'), '-L' + str(root / 'compat'),
            '-L' + str(sdk / 'usr/lib/swift'), '-framework', 'SwiftUI']
