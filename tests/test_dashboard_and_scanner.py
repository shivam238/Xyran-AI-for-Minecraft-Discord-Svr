"""Tests for release-tools/scan-release.py secret, protected-identifier, and SHA256SUMS scanning."""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


scanner = _load_module("scan_release", ROOT / "release-tools/scan-release.py")


class ReleaseScannerTests(unittest.TestCase):
    def test_release_scanner_catches_leaks_and_passes_clean_repo(self) -> None:
        self.assertEqual(scanner.scan_repository(ROOT), [])

        with tempfile.TemporaryDirectory(prefix="xyran-scan-test-") as td:
            fake_root = Path(td)
            (fake_root / "worker/src").mkdir(parents=True)
            (fake_root / "worker/src/leak.ts").write_text(
                'const k = "AIzaSyDummyLeakedGeminiKey123456789012345";\n',
                encoding="utf-8",
            )
            findings = scanner.scan_repository(fake_root)
            self.assertTrue(any("gemini_key" in f for f in findings))

            (fake_root / "website").mkdir(parents=True)
            (fake_root / "website/OWNER_REQUEST.txt").write_text("private", encoding="utf-8")
            findings2 = scanner.scan_repository(fake_root)
            self.assertTrue(any("forbidden file name" in f for f in findings2))


if __name__ == "__main__":
    unittest.main()
