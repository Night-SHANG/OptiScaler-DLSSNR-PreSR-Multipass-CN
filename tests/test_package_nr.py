"""Offline tests for the pinned NR package contract (no model downloads)."""
from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import package_nr as nr


class TestPackageNR(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.build = self.root / 'build'
        self.dist = self.root / 'dist'
        self.assets = self.root / 'upstream'
        self.assets.mkdir()
        self.pins = {}
        for variant, (name, _, _) in nr.PINS.items():
            out = self.build / 'x64' / nr.FOLDERS[variant]
            out.mkdir(parents=True)
            dll = b'MZ' + nr.TAG_MARKER + ('保存设置').encode() + b'\0'
            if variant == 'rtx40-mfg':
                dll += nr.MFG_MARKER
            (out / 'OptiScaler.dll').write_bytes(dll)
            path = self.assets / name
            with ZipFile(path, 'w') as z:
                for member in nr.REQUIRED:
                    z.writestr(member.replace('/', '\\'), b'upstream-' + variant.encode())
                z.writestr('SHA256SUMS.txt', b'old')
            self.pins[variant] = name, path.stat().st_size, nr.digest(path)
        p = patch.object(nr, 'PINS', self.pins)
        p.start()
        self.addCleanup(p.stop)

    def test_both_flavours_round_trip(self):
        nr.build(self.build, self.dist, nr.SHA)
        result = self.root / 'assembled'
        nr.assemble(self.dist, result, self.assets)
        meta = json.loads((result / 'build-metadata.json').read_text())
        self.assertFalse(meta['overlay_only'])
        self.assertEqual(len(meta['packages']), 2)
        for entry in meta['packages']:
            variant = entry['variant']
            p = result / entry['package']
            self.assertEqual(nr.digest(p), entry['sha256'])
            with ZipFile(p) as z:
                self.assertEqual(z.read('OptiScaler.dll'), (self.build / 'x64' / nr.FOLDERS[variant] / 'OptiScaler.dll').read_bytes())
                self.assertEqual(z.read('OptiScaler/nvfp4/host4/modelA_fp8.plan'), b'upstream-' + variant.encode())
                self.assertIn(b'Language=zh-CN', z.read('OptiScalerCN.ini'))
                lines = z.read('SHA256SUMS.txt').decode().splitlines()
                self.assertEqual(len(lines), len(z.namelist()) - 1)
                for line in lines:
                    check, name = line.split(' *')
                    self.assertEqual(check.lower(), hashlib.sha256(z.read(name)).hexdigest())

    def test_invalid_or_unexpected_manifest(self):
        for name in ('../bad', '/abs', 'X:/fake', 'OptiScaler/nvfp4/host/unused.bin',
                     'nvngx_dlssnr.dll', 'OptiScaler/nvfp4/host4/mixed_set1.bin',
                     'OptiScaler/nvfp4/Fake.DLL', 'OptiScaler/nvfp4/UPPER/../fake'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                nr.validate_names(nr.REQUIRED | {name})
        with self.assertRaises(ValueError):
            nr.validate_names(nr.REQUIRED - {'OptiScaler/nvfp4/host4/modelA_fp8.plan'})

    def test_wrong_version_or_variant_cannot_be_packaged(self):
        with self.assertRaises(ValueError):
            nr.build(self.build, self.dist, 'different-ref')
        for raw in (b'MZ', b'MZ' + nr.TAG_MARKER + nr.MFG_MARKER, b'MZ' + nr.TAG_MARKER):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                nr.validate_dll(raw, 'standard')

    def test_no_fallback_to_unverified_assets_or_cn_binary(self):
        nr.build(self.build, self.dist, nr.SHA)
        name, size, sha = self.pins['standard']
        self.pins['standard'] = name, size, '0' * 64
        with self.assertRaisesRegex(ValueError, 'SHA256'):
            nr.assemble(self.dist, self.root / 'failed', self.assets)
        self.pins['standard'] = name, size, sha
        meta = json.loads((self.dist / 'build-metadata.json').read_text())
        (self.dist / meta['package']).write_bytes(b'corrupt')
        with self.assertRaisesRegex(ValueError, 'SHA256'):
            nr.assemble(self.dist, self.root / 'failed2', self.assets)
