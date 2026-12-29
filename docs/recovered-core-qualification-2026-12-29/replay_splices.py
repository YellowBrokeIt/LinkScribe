"""Rebuild reviewed UTF-8 blobs from the exact retained source archive."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

BASE_SHA256 = "ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc"


def reconstruct(archive, manifest):
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != BASE_SHA256:
            raise ValueError("Wrong retained source archive")
    result = {}
    with zipfile.ZipFile(archive) as source:
        for name, expected, splices in json.loads(manifest.read_text(encoding="utf-8")):
            if Path(name).name != name or name in ("", ".", "..") or "\\" in name or name in result:
                raise ValueError("Unsafe or duplicate overlay path")
            lines = source.read("LinkScribe/" + name).decode("utf-8").split("\n")
            upper = len(lines)
            for start, count, additions in reversed(splices):
                if not 0 <= start <= start + count <= upper:
                    raise ValueError("Invalid splice interval")
                lines[start:start + count] = additions
                upper = start
            data = "\n".join(lines).encode("utf-8")
            if hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() != expected:
                raise ValueError(f"Git blob mismatch: {name}")
            result[name] = data
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    result = reconstruct(args.archive, args.manifest)
    args.destination.mkdir(parents=False, exist_ok=False)
    for name, data in result.items():
        target = args.destination / name
        target.write_bytes(data)
        if name.endswith(".sh"):
            target.chmod(0o755)
    print(f"Verified and reconstructed {len(result)} Git blobs")


if __name__ == "__main__":
    main()
