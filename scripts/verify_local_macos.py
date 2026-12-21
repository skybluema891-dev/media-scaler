"""Run explicitly with python3 -B scripts/verify_local_macos.py on a Mac."""
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

from mac_candidate import pack, prepare, publish, verify
from promote_local_macos import run


class LocalPromotion(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir=os.environ.get("CODEX_VERIFY_DIR"))
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.candidate = self.root / "media_scaler.app"
        self.archive = self.root / "signed-local.zip"
        self.target = self.root / "release"
        self.file = self.candidate / "Contents/Resources/file"
        self.file.parent.mkdir(parents=True)
        self.file.write_bytes(b"local fixture")
        self.link = self.file.with_name("link")
        self.link.symlink_to("file")

    def test_unaccepted_candidate_never_publishes(self):
        pack(self.candidate, self.archive)
        deployed = Mock()
        with self.assertRaises(ValueError):
            publish(self.candidate, self.archive, self.target, Mock(side_effect=ValueError("pre")), deployed, run)
        self.assertFalse(self.target.exists())
        deployed.assert_not_called()

    def test_changed_file(self):
        pack(self.candidate, self.archive)
        self.file.write_bytes(b"different")
        with self.assertRaises(ValueError):
            verify(self.candidate, self.archive)

    def test_added_file(self):
        pack(self.candidate, self.archive)
        self.file.with_name("extra").touch()
        with self.assertRaises(ValueError):
            verify(self.candidate, self.archive)

    def test_changed_mode(self):
        pack(self.candidate, self.archive)
        self.file.chmod(self.file.stat().st_mode ^ 0o100)
        with self.assertRaises(ValueError):
            verify(self.candidate, self.archive)

    def test_changed_link(self):
        self.file.with_name("same").write_bytes(self.file.read_bytes())
        pack(self.candidate, self.archive)
        self.link.unlink()
        self.link.symlink_to("same")
        with self.assertRaises(ValueError):
            verify(self.candidate, self.archive)

    def test_external_link(self):
        self.link.unlink()
        self.link.symlink_to(self.root)
        with self.assertRaises(ValueError):
            pack(self.candidate, self.archive)

    def test_existing_release(self):
        self.target.mkdir()
        self.target.joinpath("old").write_bytes(b"protected")
        with self.assertRaises(ValueError):
            publish(self.candidate, self.archive, self.target, Mock(), Mock(), run)
        self.assertEqual(self.target.joinpath("old").read_bytes(), b"protected")

    def test_signed_app(self):
        source = self.root / "build" / self.candidate.name
        (source / "Contents/Resources").mkdir(parents=True)
        binary = source / "Contents/MacOS/fixture"
        binary.parent.mkdir()
        subprocess.run(["/usr/bin/clang", "-x", "c", "-", "-o", binary],
                       input=b"int main(void){return 0;}\n", cwd=self.root, check=True)
        plist = dict(CFBundleIdentifier="local.fixture.MediaScaler", CFBundleExecutable="fixture",
                     CFBundleVersion="1", CFBundleShortVersionString="0.0.1", CFBundlePackageType="APPL")
        (source / "Contents/Info.plist").write_bytes(plistlib.dumps(plist))
        run("/usr/bin/codesign", "--force", "--sign", "-", source)
        entitlements = self.root / "fixture.entitlements"
        entitlements.write_bytes(plistlib.dumps({}))
        candidate = self.root / "signed" / source.name
        candidate.parent.mkdir()
        runtime = {"id": "fixture", "data_mode": "portable", "data_relative": "../data"}
        prepare(source, candidate, self.archive, runtime, entitlements, run)
        baseline = (candidate / "Contents/MacOS/fixture").read_bytes()
        events = []
        publish(candidate, self.archive, self.target, lambda: events.append("pre"),
                lambda: events.append("deployed"), run)
        self.assertEqual(events, ["pre", "pre", "deployed"])
        installed = self.target / candidate.name
        self.assertEqual((installed / "Contents/MacOS/fixture").read_bytes(), baseline)
        self.assertEqual(json.loads((installed / "Contents/Resources/runtime.json").read_bytes()), runtime)
        self.assertFalse((source / "Contents/Resources/runtime.json").exists())
        run(installed / "Contents/MacOS/fixture")


if __name__ == "__main__":
    if sys.platform != "darwin":
        raise SystemExit("A real Mac is required")
    tests = unittest.defaultTestLoader.loadTestsFromTestCase(LocalPromotion)
    report = unittest.TextTestRunner(verbosity=2).run(tests)
    if report.testsRun < 8 or not report.wasSuccessful() or report.skipped:
        raise SystemExit(1)
