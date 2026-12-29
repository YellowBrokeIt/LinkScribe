"""Recover the exact runtime projection offline; never execute recovered files."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import zipfile

ARCHIVE_SHA256 = "ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc"


def blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def safe_path(name):
    p = PurePosixPath(name)
    if (not name or p.is_absolute() or p.as_posix() != name or not p.parts
            or ".." in p.parts or "\\" in name or ":" in name or "\0" in name
            or any(part.casefold() == ".git" for part in p.parts)):
        raise ValueError(f"Unsafe path: {name!r}")
    return p


def reconstruct(archive, inventory, manifest):
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != ARCHIVE_SHA256:
            raise ValueError("Wrong retained source archive")
    if inventory.get("truncated") is not False:
        raise ValueError("Incomplete inventory")
    targets = {}
    for item in inventory["tree"]:
        name = item["path"]
        safe_path(name)
        if (name in targets or item["type"] != "blob" or item["mode"] not in ("100644", "100755")
                or not re.fullmatch(r"[0-9a-f]{40}", item["sha"])
                or type(item["size"]) is not int or item["size"] < 0):
            raise ValueError(f"Invalid inventory entry: {name}")
        targets[name] = item
    if not targets:
        raise ValueError("Empty inventory")
    edits = {}
    for name, base, expected, splices in manifest:
        safe_path(name)
        if name in edits or name not in targets or expected != targets[name]["sha"]:
            raise ValueError(f"Unexpected or duplicate splice target: {name}")
        edits[name] = (base, splices)
    result = {}
    with zipfile.ZipFile(archive) as source:
        names = source.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate archive member")
        for name, item in targets.items():
            data = source.read("LinkScribe/" + name)
            if name in edits:
                base, splices = edits[name]
                if blob(data) != base:
                    raise ValueError(f"Base blob mismatch: {name}")
                lines = data.decode("utf-8").split("\n")
                upper = len(lines)
                for start, count, additions in reversed(splices):
                    if (type(start) is not int or type(count) is not int or count < 0
                            or not 0 <= start <= start + count <= upper
                            or not isinstance(additions, list)
                            or any(not isinstance(line, str) or "\n" in line for line in additions)):
                        raise ValueError(f"Invalid splice: {name}")
                    lines[start:start + count] = additions
                    upper = start
                data = "\n".join(lines).encode("utf-8")
            if len(data) != item["size"] or blob(data) != item["sha"]:
                raise ValueError(f"Target blob mismatch: {name}")
            result[name] = (data, int(item["mode"][-3:], 8))
    return result


def write_runtime(result, destination):
    # All bytes must already have been validated. Exclusive directory ownership.
    if any(p.is_symlink() for p in destination.parents):
        raise ValueError("Symlinked destination parent")
    destination.mkdir(exist_ok=False)
    try:
        for name, (data, mode) in result.items():
            target = destination / safe_path(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(mode)
    except BaseException:
        shutil.rmtree(destination)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    result = reconstruct(args.archive, json.loads(args.inventory.read_text(encoding="utf-8")),
                         json.loads(args.manifest.read_text(encoding="utf-8")))
    write_runtime(result, args.destination)
    print(f"Verified and recovered {len(result)} runtime blobs")


if __name__ == "__main__":
    main()
