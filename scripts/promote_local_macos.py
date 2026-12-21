"""Freeze a local-only Mac app before measurement and promote identical bytes."""
import argparse
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import subprocess
import sys

from mac_candidate import prepare, publish, require, verify

ROOT = Path(__file__).resolve().parents[1]
REPO = "skybluema891-dev/media-scaler"
COMMON = Path.home() / ".codex/common-apps"


def run(*cmd):
    subprocess.run(cmd, check=True, cwd=ROOT)


def task(ticket, operation):
    output = subprocess.check_output(
        [sys.executable, "-B", COMMON / "manager.py", "task", operation,
         "--project", ROOT, "--id", ticket], cwd=ROOT)
    row = json.loads(output)
    require(row["id"] == ticket and row["state"] == "active" and row["app"] == "scaler"
            and Path(row["root"]) == ROOT and not row["invalid"], "Wrong or inactive project task")
    return row


def version_check(app, version):
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    build = str(info["CFBundleVersion"])
    require(info["CFBundleShortVersionString"] == version and build.isdecimal(),
            "Mac product version mismatch")
    expected = "version: " + version + "+" + build
    require(expected in (ROOT / "pubspec.yaml").read_text().splitlines(),
            "Product source and bundle versions differ")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--task-id", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true", help="create final signed candidate only")
    mode.add_argument("--verify-installed", action="store_true", help="recheck installed app without writes")
    args = parser.parse_args()
    version, ticket = args.version, args.task_id
    require(platform.system() == "Darwin" and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version),
            "Use a numeric Mac release version")
    require(re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", ticket), "Invalid task ID")
    require(Path(os.environ["COMMON_APP_DEV"]).resolve(strict=True) == ROOT
            and Path(os.environ.get("CODEX_HOME") or COMMON.parent).absolute() == COMMON.parent,
            "Use the installed common manager in the original development folder")
    sys.path.insert(0, str(COMMON))
    import completion as guard
    import manager
    require(guard.BASE == COMMON and guard.repo_name(ROOT) == REPO, "Wrong common tools or repository")
    paths = manager.paths(ROOT)
    require(paths["COMMON_APP_ID"] == "media-scaler", "Unexpected app mapping")
    for key in ("COMMON_APP_DEV", "COMMON_APP_RELEASE", "COMMON_APP_DATA", "COMMON_APP_BUILD"):
        require(Path(paths[key]) == Path(os.environ[key]), "Manager path mismatch: " + key)
    release = guard.safe_directory(paths["COMMON_APP_RELEASE"])
    data = guard.safe_directory(paths["COMMON_APP_DATA"])
    build = guard.safe_directory(paths["COMMON_APP_BUILD"])
    name = f"Mac-{platform.machine()}-{version}"
    destination = release / name
    folder = build / "candidate" / name
    archive = folder / "signed-local.zip"
    candidate = folder / "media_scaler.app"
    plan = task(ticket, "show")["conditions"]
    require(plan and plan["device"] == "MacBook" and plan["release"] and plan["github"]
            and plan["repository"] == REPO and plan.get("deployment") == "zip-members"
            and Path(plan["artifact"]) == archive and Path(plan["installed"]) == destination,
            "Expected a matching, versioned local zip-members plan")
    if not args.verify_installed:
        require(not os.path.lexists(destination), "Existing release is protected")
    runtime = {"id": "media-scaler", "data_mode": "portable",
               "data_relative": os.path.relpath(data, destination)}
    if args.prepare:
        source = guard.safe_directory(build / "macos/Build/Products/Release/media_scaler.app")
        version_check(source, version)
        guard.safe_directory(folder, create=True)
        prepare(source, candidate, archive, runtime, ROOT / "macos/Runner/Release.entitlements", run)
        print(archive, guard.digest(archive))
        return

    guard.safe_directory(folder)
    version_check(candidate, version)
    require(json.loads((candidate / "Contents/Resources/runtime.json").read_bytes()) == runtime,
            "Unexpected runtime mapping")

    def check():
        task(ticket, "pre")
        current, target = guard.release_context(ROOT, version)
        require(current == plan and guard.digest(archive) == target["artifact"], "Unbound package")
        guard.remote_check(current, target, ROOT)

    if args.verify_installed:
        check()
        app = guard.safe_directory(destination) / candidate.name
        verify(app, archive)
        version_check(app, version)
        run("/usr/bin/codesign", "--verify", "--deep", "--strict", app)
        check()
        print("Verified", app)
        return
    publish(candidate, archive, destination, check, lambda: task(ticket, "deployed"), run)
    print(destination / candidate.name)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit("Media Scaler promotion refused: " + str(exc))
