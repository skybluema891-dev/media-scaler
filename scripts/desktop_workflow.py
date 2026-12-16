"""Dispatch the common manager's schema-1 entry points to the native tools."""
import os
from pathlib import Path
import subprocess
import sys


def main():
    action, *options = sys.argv[1:]
    if action not in {"build", "test"} or len(options) != (action == "build"):
        raise SystemExit("Usage: desktop_workflow.py test | build VERSION")
    root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    if sys.platform == "win32":
        command = ["pwsh", "-NoProfile", "-File", "scripts/build_windows.ps1"]
        command += (["-CheckOnly"] if action == "test" else
                    ["-Version:" + options[0], "-OutputRoot", str(root / "build/candidate")])
    elif sys.platform == "darwin":
        flutter = root / "tools/sdk/flutter/bin"
        if (flutter / "flutter").is_file():
            env["PATH"] = str(flutter) + os.pathsep + env["PATH"]
        if action == "test":
            command = ["bash", "-ec", "flutter pub get --enforce-lockfile && dart analyze lib test && flutter test"]
        else:
            command = ["bash", "scripts/build_macos.sh", options[0]]
    else:
        raise SystemExit("Use a native Windows or macOS build host.")
    return subprocess.call(command, cwd=root, env=env)


if __name__ == "__main__":
    sys.exit(main())
