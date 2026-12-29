"""Rebuild a candidate from a trusted archive and exact Git tree inventory.

Offline recovery only: never executes recovered files or updates an existing tree.
Use a recursive Git tree response for the requested commit, not a capped compare.
Supply changed blob bytes in an optional overlay, using repository-relative paths.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile
import zipfile


def blob_id(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def inventory(tree: dict, scope: str) -> dict:
    if tree.get("truncated") is not False or not isinstance(tree.get("tree"), list):
        raise ValueError("a complete, non-truncated Git tree is required")
    if scope not in {"runtime", "tests", "all"}:
        raise ValueError("invalid scope")
    result = {}
    seen = set()
    for item in tree["tree"]:
        path = item["path"]
        p = PurePosixPath(path)
        if (not path or p.is_absolute() or p.as_posix() != path or
                ".." in p.parts or "\\" in path or ":" in path or "\0" in path or
                any(part.casefold() == ".git" for part in p.parts)):
            raise ValueError(f"unsafe tree path: {path!r}")
        if path in seen:
            raise ValueError(f"duplicate tree path: {path}")
        seen.add(path)
        if item["type"] == "tree":
            continue
        selected = (scope == "all" or len(p.parts) == 1 or
                    p.parts[0] in {"static", "distribution", "models"} or
                    (scope == "tests" and p.parts[0] in {"tests", "docs"}))
        if not selected:
            continue
        if (item["type"] != "blob" or item["mode"] not in {"100644", "100755"}
                or not re.fullmatch(r"[0-9a-f]{40}", item["sha"])
                or type(item.get("size")) is not int or item["size"] < 0):
            raise ValueError(f"unsupported tree entry: {path}")
        result[path] = item
    if not result:
        raise ValueError("empty recovery scope")
    return result


def recover(archive: Path, tree: dict, overlay: Path | None, destination: Path | None,
            scope: str = "tests", prefix: str = "LinkScribe/") -> dict:
    entries = inventory(tree, scope)
    if destination is not None and destination.exists():
        raise FileExistsError(destination)
    report = {"scope": scope, "archive_matches": [], "overlay_matches": [], "missing": []}
    staging = None
    if destination is not None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=".recover-", dir=destination.parent))
    try:
        with zipfile.ZipFile(archive) as z:
            members = z.namelist()
            if len(members) != len(set(members)):
                raise ValueError("duplicate archive member")
            names = set(members)
            for path, item in sorted(entries.items()):
                data = None
                source = None
                name = prefix + path
                if name in names and z.getinfo(name).file_size == item["size"]:
                    candidate = z.read(name)
                    if blob_id(candidate) == item["sha"]:
                        data, source = candidate, "archive_matches"
                if data is None and overlay is not None:
                    candidate_path = overlay / path
                    # Do not follow symlinks, including symlinked parents.
                    if (candidate_path.is_file() and
                            all(not p.is_symlink() for p in (candidate_path, *candidate_path.parents)) and
                            candidate_path.stat().st_size == item["size"]):
                        candidate = candidate_path.read_bytes()
                        if blob_id(candidate) == item["sha"]:
                            data, source = candidate, "overlay_matches"
                if data is None:
                    report["missing"].append({"path": path, "sha": item["sha"], "size": item["size"]})
                    continue
                report[source].append(path)
                if staging is not None:
                    target = staging / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
                    target.chmod(int(item["mode"][-3:], 8))
        report["complete"] = not report["missing"]
        if staging is not None and report["complete"]:
            # Refuse replacing an existing destination, including an empty directory.
            destination.mkdir(exist_ok=False)
            try:
                for child in staging.iterdir():
                    child.rename(destination / child.name)
            except BaseException:
                shutil.rmtree(destination)
                raise
        return report
    finally:
        if staging is not None:
            shutil.rmtree(staging)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("tree", type=Path)
    p.add_argument("--overlay", type=Path)
    p.add_argument("--destination", type=Path)
    p.add_argument("--scope", choices=("runtime", "tests", "all"), default="tests")
    args = p.parse_args()
    report = recover(args.archive, json.loads(args.tree.read_text()), args.overlay,
                     args.destination, args.scope)
    print(json.dumps(report, indent=2))
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
