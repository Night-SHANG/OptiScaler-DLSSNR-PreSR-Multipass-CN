"""Smoke-test the real C++ tables on CI, not just minimal fixtures."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which('g++'), 'requires g++ with C++20 support')
class GeneratedTables(unittest.TestCase):
    def test_full_lookup_and_status_tables(self):
        for ch in ('stable', 'master'):
            with self.subTest(channel=ch), TemporaryDirectory() as work:
                generated = Path(work) / 'generated' / 'Strings.generated.h'
                shutil.copy2(ROOT/'overlay/OptiScaler/localization/StatusLocalization.h', work)
                subprocess.run([sys.executable, str(ROOT/'tools/generate_cpp.py'), '--channel',
                                ch, '--out', str(generated)], check=True, capture_output=True)
                exe = Path(work) / 'verify.exe'
                subprocess.run(['g++', '-std=c++20', '-Wall', '-Wextra', '-Werror',
                                '-I', work, str(ROOT/'tests/verify_generated.cpp'),
                                '-o', str(exe)], check=True)
                subprocess.run([str(exe)], check=True, stdout=subprocess.PIPE)
