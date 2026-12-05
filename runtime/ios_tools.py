"""Windows-hosted iOS tool discovery and LLVM response files (no Xcode commands)."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[1]

def config_path():
    base = os.environ.get('LOCALAPPDATA') or str(Path.home())
    return Path(base) / 'ProjectNativ' / 'ios.json'

def configuration():
    path = config_path()
    if not path.exists(): return {}
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(value, dict): raise ValueError('expected an object')
        return value
    except (ValueError, OSError) as exc:
        raise SystemExit(f'iOS configuration {path}: {exc}')

def toolchain_dir():
    return os.environ.get('ATIV_IOS_TOOLCHAIN') or configuration().get('toolchain') or str(ROOT / 'ios-toolchain')

def windows_tools():
    cfg = configuration()
    sdk = Path(os.environ.get('ATIV_IOS_SDK') or cfg.get('sdk') or ROOT / 'ios-sdk')
    if not (sdk / 'usr/lib/libSystem.tbd').is_file():
        raise SystemExit('iOS export: set up an iPhoneOS SDK first. Run "Setup iOS export.cmd" or set ATIV_IOS_SDK to its folder.')
    if not (sdk / 'usr/include/c++/v1/mutex').is_file():
        raise SystemExit('iOS export: this SDK is missing Apple libc++ headers (usr/include/c++/v1). Use a complete SDK.')
    candidates = [os.environ.get('ATIV_IOS_LLVM'), cfg.get('llvm'),
                  str(ROOT / 'toolchain/llvm-mingw/bin'), shutil.which('clang')]
    compiler = None
    for candidate in candidates:
        if not candidate: continue
        p = Path(candidate)
        if p.is_dir(): p = p / 'clang.exe'
        if p.is_file(): compiler = p.resolve(); break
    if compiler is None: raise SystemExit('iOS export: Windows LLVM is missing; set ATIV_IOS_LLVM to its bin folder.')
    linker = compiler.parent / 'ld64.lld.exe'
    if not linker.exists():
        source = compiler.parent / 'ld.lld.exe'
        if not source.exists(): source = compiler.parent / 'lld.exe'
        if not source.exists(): raise SystemExit('iOS export: LLVM needs the Mach-O LLD linker (ld64.lld.exe).')
        shutil.copy2(source, linker)  # LLD selects its Mach-O driver from its executable name.
    cxx = compiler.parent / 'clang++.exe'
    if not cxx.exists(): raise SystemExit(f'iOS export: missing {cxx}')
    return str(compiler), str(cxx), str(linker), str(sdk.resolve())

def static_sdl_flags(toolchain):
    root = Path(toolchain)
    pc = (root / 'SDL3/lib/pkgconfig/sdl3.pc').read_text(encoding='utf-8')
    flags = [str(root / 'SDL3/lib/libSDL3.a')]
    for kind, name in re.findall(r'-Wl,-(weak_framework|framework),([A-Za-z0-9_]+)', pc):
        flags.extend(['-' + kind, name])
    return flags

def response_args(argv, path):
    # LLVM's tokenizer accepts quoted forward-slash Windows paths and escaped quotes.
    def quote(arg):
        return '"' + str(arg).replace('\\', '/').replace('"', '\\"') + '"'
    Path(path).write_text('\n'.join(quote(arg) for arg in argv[1:]) + '\n', encoding='utf-8')
    return [argv[0], '@' + str(path)]

def macho_link_args(linker, sdk, minimum, objects, libraries, output):
    # Drive Mach-O LLD directly: some Windows clang distributions compile Darwin
    # objects but do not supply Apple's architecture/platform linker defaults.
    settings = Path(sdk) / 'SDKSettings.json'
    version = json.loads(settings.read_text(encoding='utf-8')).get('Version', '')
    if not re.fullmatch(r'\d+(?:\.\d+){0,2}', version):
        raise ValueError(f'Cannot determine iPhoneOS SDK version from {settings}')
    return [str(linker), '-arch', 'arm64', '-platform_version', 'ios', str(minimum), version, '-pie',
            '-syslibroot', str(sdk), '-L' + str(Path(sdk)/'usr/lib'),
            '-F' + str(Path(sdk)/'System/Library/Frameworks'),
            '-o', str(output), *objects, *libraries, '-lobjc', '-lSystem', '-adhoc_codesign']

def extract_sdk(archive, destination):
    """Materialize Unix SDK links as ordinary files; Windows ZIP tools lose them."""
    root = Path(destination).resolve()
    root.mkdir(parents=True, exist_ok=True)
    def inside(name):
        path = (root / name).resolve()
        if not path.is_relative_to(root) or ':' in str(name) or '\\' in str(name):
            raise ValueError(f'unsafe SDK archive path: {name}')
        return path
    links = {}
    with zipfile.ZipFile(archive) as source:
        for info in source.infolist():
            path = inside(info.filename)
            if info.is_dir(): path.mkdir(parents=True, exist_ok=True); continue
            path.parent.mkdir(parents=True, exist_ok=True)
            if stat.S_ISLNK(info.external_attr >> 16):
                target = source.read(info).decode('utf-8')
                links[path] = inside((path.parent / target).relative_to(root).as_posix())
            else:
                with source.open(info) as src, path.open('wb') as dst: shutil.copyfileobj(src, dst)
    while links:
        progress = False
        for path, target in list(links.items()):
            if target in links or not target.exists(): continue
            if target.is_dir():
                if any(p.is_relative_to(target) for p in links): continue
                shutil.copytree(target, path, dirs_exist_ok=True)
            else: shutil.copyfile(target, path)
            del links[path]; progress = True
        if not progress: raise ValueError('SDK archive contains broken or cyclic links')
    sdks = [p for p in root.rglob('*.sdk') if (p/'usr/lib/libSystem.tbd').is_file()]
    if len(sdks) != 1: raise ValueError('SDK archive must contain exactly one complete .sdk folder')
    return sdks[0]

def setup(sdk, llvm=None):
    if Path(sdk).suffix.lower() == '.zip':
        sdk = extract_sdk(sdk, config_path().parent / 'SDK' / Path(sdk).stem)
    values = {'sdk': str(Path(sdk).resolve())}
    if llvm: values['llvm'] = str(Path(llvm).resolve())
    path = config_path(); path.parent.mkdir(parents=True, exist_ok=True)
    old = configuration()
    updated = dict(old, **values)
    path.write_text(json.dumps(updated, indent=2), encoding='utf-8')
    try:
        tools = windows_tools()
        subprocess.run([tools[0], '--version'], check=True)
        if not (Path(toolchain_dir()) / 'SDL3/lib/libSDL3.a').is_file():
            raise SystemExit('iOS dependency bundle missing: extract ios-toolchain beside the launcher.')
    except BaseException:
        # Do not keep a configuration that failed validation.
        if old: path.write_text(json.dumps(old, indent=2), encoding='utf-8')
        else: path.unlink(missing_ok=True)
        raise
    print('iOS export configured. Use Build for iPhone / iPad in the launcher.')
