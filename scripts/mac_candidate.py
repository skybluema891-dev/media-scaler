"""Inventory the entire locally signed app. Never extract a supplied archive."""
import hashlib
import json
import os
from pathlib import Path
import stat
import unicodedata
import zipfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def key(name):
    return unicodedata.normalize("NFC", name).casefold()


def inventory(bundle):
    require(bundle.name == "media_scaler.app" and stat.S_ISDIR(bundle.lstat().st_mode),
            "Not a direct app directory")
    names = set()
    layout = []
    files = {}
    for entry in [bundle, *sorted(bundle.rglob("*"))]:
        path = entry.relative_to(bundle.parent).as_posix()
        info = entry.lstat()
        require(key(path) not in names and ":" not in path and "\\" not in path,
                "Ambiguous bundle path")
        names.add(key(path))
        mode = stat.S_IMODE(info.st_mode)
        if stat.S_ISLNK(info.st_mode):
            link = os.readlink(entry)
            require(not os.path.isabs(link) and entry.resolve(strict=True).is_relative_to(bundle.resolve()),
                    "External or dangling app link")
            layout.append([path, "link", link])
        elif stat.S_ISDIR(info.st_mode):
            layout.append([path, "directory", mode])
        else:
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "Unexpected object in app")
            files[path] = entry
            layout.append([path, "file", mode])
    require(files, "Empty app")
    digest = hashlib.sha256(json.dumps(layout, separators=(",", ":")).encode()).hexdigest()
    return files, ("media-scaler-local-v1:" + digest).encode()


def pack(bundle, archive):
    files, seal = inventory(bundle)
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_STORED) as package:
        package.comment = seal
        for name, path in files.items():
            package.write(path, name)
    verify(bundle, archive)


def verify(bundle, archive):
    files, seal = inventory(bundle)
    with zipfile.ZipFile(archive) as package:
        require(package.comment == seal, "App links, names or permissions changed")
        require(sorted(files) == sorted(package.namelist()), "Missing, duplicate or extra app content")
        for member in package.infolist():
            with package.open(member) as zipped, files[member.filename].open("rb") as actual:
                require(hashlib.file_digest(zipped, "sha256").digest() ==
                        hashlib.file_digest(actual, "sha256").digest(), "App file changed")


def prepare(source, candidate, archive, runtime, entitlements, run):
    require(not os.path.lexists(candidate) and not os.path.lexists(archive), "Candidate already exists")
    run("/usr/bin/codesign", "--verify", "--deep", "--strict", source)
    run("/usr/bin/ditto", source, candidate)
    inventory(candidate)
    resources = candidate / "Contents/Resources"
    require(resources.resolve() == resources.absolute(), "Linked resource directory")
    with (resources / "runtime.json").open("x", encoding="utf-8") as stream:
        json.dump(runtime, stream, ensure_ascii=False)
        stream.write("\n")
    run("/usr/bin/codesign", "--force", "--sign", "-", "--entitlements", entitlements, candidate)
    run("/usr/bin/codesign", "--verify", "--deep", "--strict", candidate)
    pack(candidate, archive)


def publish(candidate, archive, dest, check, deployed, run):
    """Local managed version only. Use the OS's exclusive rename, preserve prior releases."""
    import ctypes
    import tempfile
    require(not os.path.lexists(dest), "Existing release is protected")
    check()
    verify(candidate, archive)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".mac-stage-") as scratch:
        staged = Path(scratch) / "version"
        staged.mkdir()
        app = staged / candidate.name
        run("/usr/bin/ditto", candidate, app)
        verify(app, archive)
        run("/usr/bin/codesign", "--verify", "--deep", "--strict", app)
        check()
        require(not os.path.lexists(dest), "Release appeared before promotion")
        rename = ctypes.CDLL(None, use_errno=True).renamex_np
        rename.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint)
        rename.restype = ctypes.c_int
        if rename(os.fsencode(staged), os.fsencode(dest), 0x00000004):  # macOS RENAME_EXCL
            raise OSError(ctypes.get_errno(), "Exclusive release rename failed")
    # Never remove a deployed version on error. Keep the previous version available.
    verify(dest / candidate.name, archive)
    run("/usr/bin/codesign", "--verify", "--deep", "--strict", dest / candidate.name)
    deployed()
