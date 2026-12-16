"""Package the stable NR build without collecting binaries from the build tree.

PRs store just the two localized overlays. Releases combine those exact overlays
with the matching upstream ZIPs, whose model bundles are not tracked in git.
The two upstream release assets are immutable inputs, never a floating "latest".
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import stat
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / 'upstream.json').read_text(encoding='utf-8'))
SHA = 'aec18be1302b45eff6f9de33b04af5935b50c2f8'
TAG = 'v0.10.3.3'
PINS = {
    'standard': ('OptiScaler-NR-v0.10.3.3.zip', 1127787937,
                 '20074ab0efe88ba5b4de1e87d2b70d032385a64ac60183a4dc9d2c1fe74dda99'),
    'rtx40-mfg': ('OptiScaler-NR-v0.10.3.3-rtx40-mfg.zip', 1127813518,
                  '883ecff7feb4cfa6e5ebc19aefaffe4d0b5d82f8b46d55ea3ba3829ba2c001d2'),
}
URL = 'https://github.com/wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass/releases/download/' + TAG + '/'
FOLDERS = {'standard': 'Release', 'rtx40-mfg': 'Release-RTX40-MFG'}
MFG_MARKER = b'RTX 40 MFG unlock (restart)'
TAG_MARKER = ('OptiScaler NR package: ' + TAG + '\0').encode('ascii')
DOCS = {
    'OptiScalerCN.ini': ROOT / 'Localization' / 'OptiScalerCN.ini',
    'README.CN.zh-CN.md': ROOT / 'README.zh-CN.md',
    'UPSTREAM.CN.md': ROOT / 'UPSTREAM.md',
}
REQUIRED = {
    'OptiScaler.dll', 'OptiScaler.ini', 'setup_windows.bat', 'setup_linux.sh',
    '!! EXTRACT ALL FILES TO GAME FOLDER !!',
    *('OptiScaler/' + name for name in (
        'libxess.dll', 'libxess_dx11.dll', 'libxell.dll', 'libxess_fg.dll',
        'amd_fidelityfx_vk.dll', 'amd_fidelityfx_loader_dx12.dll',
        'amd_fidelityfx_upscaler_dx12.dll', 'amd_fidelityfx_framegeneration_dx12.dll',
        'D3D12_OptiScaler/D3D12Core.dll')),
    *('OptiScaler/nvfp4/' + name for name in (
        'host4/modelA_fp8.plan', 'host4/fused_manifest.txt', 'int8/int8_set2.bin',
        'int8/int8_set3.bin', 'int8/int8_set4.bin', 'fp8/modelA_fp8.plan',
        'fp8/fp8_set5.bin', 'fp8/fp8_set6.bin')),
}
MANIFEST = 'SHA256SUMS.txt'


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as src:
        for chunk in iter(lambda: src.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def validate_dll(raw: bytes, variant: str):
    if not raw.startswith(b'MZ') or TAG_MARKER not in raw or '保存设置'.encode() not in raw:
        raise ValueError('Expected a localized DLL with the correct NR package version')
    if (MFG_MARKER in raw) != (variant == 'rtx40-mfg'):
        raise ValueError('Wrong RTX 40 MFG DLL variant')


def validate_names(names):
    missing = REQUIRED - set(names)
    if missing:
        raise ValueError(f'Missing upstream files: {sorted(missing)}')
    for name in set(names) - REQUIRED - {MANIFEST}:
        relative = name.removeprefix('OptiScaler/nvfp4/').lower()
        if (not name.startswith('OptiScaler/nvfp4/') or ':' in name or
                any(p in ('', '.', '..') for p in name.split('/')) or
                relative.startswith(('host/', 'host4/mixed/')) or
                relative in ('host4/mixed_set1.bin', 'host4/mixed_set1.txt') or
                relative.endswith(('.md', '.dll', '.exe', '.ps1', '.bat', '.cmd', '.lnk'))):
            raise ValueError(f'Unexpected upstream file: {name}')


def members(archive: ZipFile):
    result = {}
    seen = set()
    for item in archive.infolist():
        name = item.filename.replace('\\', '/')
        if name.endswith('/'):
            continue
        key = name.casefold()
        if (key in seen or item.flag_bits & 1 or
                stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG)):
            raise ValueError(f'Invalid archive member: {name}')
        seen.add(key)
        result[name] = item
    return result


def filename(variant, compact):
    suffix = '' if variant == 'standard' else '-rtx40-mfg'
    if compact:
        suffix += '-overlay'
    return f"{CFG['package_prefix']}-{TAG}-{SHA[:12]}{suffix}.zip"


def metadata(out, compact):
    packages = []
    for variant, (upstream, _, sha) in PINS.items():
        name = filename(variant, compact)
        packages.append(dict(variant=variant, package=name, sha256=digest(out / name),
                             upstream_asset=upstream, upstream_sha256=sha))
    meta = dict(upstream_repository=CFG['repository'], upstream_ref=TAG, upstream_commit=SHA,
                package=packages[0]['package'], sha256=packages[0]['sha256'], packages=packages,
                overlay_only=compact, hybrid_assets=False, rtx40_mfg=True,
                built_at_utc=datetime.now(timezone.utc).isoformat())
    (out / 'build-metadata.json').write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
    for item in packages:
        print(f"{item['sha256']}  {item['package']}")


def build(source: Path, out: Path, commit: str):
    if commit != SHA:
        raise ValueError(f'No verified model pack for upstream {commit}; do not reuse {TAG} assets')
    out.mkdir(parents=True, exist_ok=True)
    for variant, folder in FOLDERS.items():
        raw = (source / 'x64' / folder / 'OptiScaler.dll').read_bytes()
        validate_dll(raw, variant)
        with ZipFile(out / filename(variant, True), 'w', ZIP_DEFLATED) as z:
            z.writestr('OptiScaler.dll', raw)
            for name, path in DOCS.items():
                z.write(path, name)
    metadata(out, True)


def get_asset(variant, assets, scratch):
    name, size, sha = PINS[variant]
    path = (assets or scratch) / name
    if not assets:
        with urlopen(URL + name, timeout=180) as remote, path.open('xb') as target:
            shutil.copyfileobj(remote, target, 1024 * 1024)
    if path.stat().st_size != size or digest(path) != sha:
        raise ValueError(f'Upstream size or SHA256 mismatch: {name}')
    return path


def combine(base, overlay, output, variant):
    hashes = {}
    with ZipFile(base) as original, ZipFile(overlay) as cn, ZipFile(output, 'w', ZIP_DEFLATED, compresslevel=3) as z:
        sources = members(original)
        validate_names(sources)
        replacements = members(cn)
        if set(replacements) != set(DOCS) | {'OptiScaler.dll'}:
            raise ValueError('Wrong overlay manifest')
        validate_dll(cn.read(replacements['OptiScaler.dll']), variant)
        for name in sorted((sources.keys() | replacements.keys()) - {MANIFEST}):
            archive, item = (cn, replacements[name]) if name in replacements else (original, sources[name])
            h = hashlib.sha256()
            with archive.open(item) as src, z.open(name, mode='w') as dst:
                for chunk in iter(lambda: src.read(1024 * 1024), b''):
                    dst.write(chunk)
                    h.update(chunk)
            hashes[name] = h.hexdigest().upper()
        z.writestr(MANIFEST, ''.join(f'{value} *{name}\r\n' for name, value in hashes.items()))
    with ZipFile(output) as z:
        bad = z.testzip()
        if bad:
            raise ValueError(f'Corrupt output member: {bad}')


def assemble(source: Path, out: Path, assets: Path | None = None):
    m = json.loads((source / 'build-metadata.json').read_text(encoding='utf-8-sig'))
    if (m['upstream_commit'] != SHA or m['upstream_ref'] != TAG or m['overlay_only'] is not True or
            [entry['variant'] for entry in m['packages']] != list(PINS)):
        raise ValueError('The input must be both verified CN overlays from the same release')
    out.mkdir(parents=True, exist_ok=True)
    for entry in m['packages']:
        variant = entry['variant']
        overlay = source / filename(variant, True)
        if entry['package'] != overlay.name or digest(overlay) != entry['sha256']:
            raise ValueError(f'CN overlay SHA256 mismatch: {variant}')
        with TemporaryDirectory(dir=out) as temp:
            base = get_asset(variant, assets, Path(temp))
            target = out / filename(variant, False)
            combine(base, overlay, Path(temp) / target.name, variant)
            (Path(temp) / target.name).replace(target)
    metadata(out, False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('build', 'assemble'))
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--commit')
    parser.add_argument('--compact', action='store_true')
    parser.add_argument('--assets', type=Path, help='Directory with verified upstream ZIPs (optional)')
    args = parser.parse_args()
    if args.action == 'assemble':
        assemble(args.source, args.out, args.assets)
    elif args.compact:
        build(args.source, args.out, args.commit)
    else:
        with TemporaryDirectory() as temp:
            build(args.source, Path(temp), args.commit)
            assemble(Path(temp), args.out, args.assets)


if __name__ == '__main__':
    main()
