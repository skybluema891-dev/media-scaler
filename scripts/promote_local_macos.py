"""Place a verified, local-only macOS build in the managed release area."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    development = Path(os.environ["COMMON_APP_DEV"]).resolve()
    if root != development or platform.system() != "Darwin":
        raise SystemExit("Run through the common manager from the macOS development root.")
    source = root / "build/macos/Build/Products/Release/media_scaler.app"
    plist = source / "Contents/Info.plist"
    version = subprocess.check_output(
        ["/usr/libexec/PlistBuddy", "-c", "Print CFBundleShortVersionString", str(plist)],
        text=True,
    ).strip()
    if args.version != version or not all(part.isdecimal() for part in version.split(".")):
        raise SystemExit("The built app version does not match the requested version.")
    data = Path(os.environ["COMMON_APP_DATA"]).resolve(strict=True)
    release = Path(os.environ["COMMON_APP_RELEASE"]).resolve(strict=True)
    destination = release / f"Mac-{platform.machine()}-{version}"
    if destination.exists() or destination.is_symlink():
        raise SystemExit(f"Preserved existing deployment: {destination}")
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(source)], check=True)
    with tempfile.TemporaryDirectory(dir=release, prefix=".mac-stage-") as scratch:
        staged = Path(scratch) / "version"
        staged.mkdir()
        app = staged / source.name
        subprocess.run(["ditto", str(source), str(app)], check=True)
        runtime = {"id": "media-scaler", "data_mode": "portable",
                   "data_relative": os.path.relpath(data, destination)}
        (app / "Contents/Resources/runtime.json").write_text(
            json.dumps(runtime, ensure_ascii=False) + "\n", encoding="utf-8")
        # Adding runtime.json changes the outer seal. Nested signatures remain intact.
        subprocess.run(["codesign", "--force", "--sign", "-", "--entitlements",
                        str(root / "macos/Runner/Release.entitlements"), str(app)], check=True)
        subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True)
        staged.rename(destination)
    print(destination / source.name)


if __name__ == "__main__":
    main()
