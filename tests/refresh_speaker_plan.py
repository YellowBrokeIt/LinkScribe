"""Prepare a reviewable source-binding refresh, never alter a frozen plan in place."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re


def digest(data):
    return hashlib.sha256(data).hexdigest()


def refresh(raw, root, expected_sha, allowed):
    if digest(raw) != expected_sha:
        raise ValueError("Plan identity changed")
    plan = json.loads(raw)
    root = Path(root).resolve(strict=True)
    seen, changes = set(), {}
    for entry in plan["source_files"]:
        name, old = entry["path"], entry["sha256"]
        path = PurePosixPath(name)
        if (name in seen or path.is_absolute() or path.as_posix() != name
                or not path.parts or ".." in path.parts or "\\" in name
                or not re.fullmatch(r"[0-9a-f]{64}", old)):
            raise ValueError("Invalid source binding: " + name)
        seen.add(name)
        target = root.joinpath(*path.parts)
        if target.resolve(strict=True) != target or not target.is_file():
            raise ValueError("Unsafe source binding: " + name)
        new = digest(target.read_bytes())
        if old != new:
            changes[name] = (old, new)
    if set(changes) != set(allowed):
        raise ValueError("Unexpected source changes: " + ", ".join(sorted(set(changes) ^ set(allowed))))
    # Preserve the exact bytes of all non-binding fields, including fixture,
    # model settings, resource ceilings and reference labels.
    text = raw.decode("utf-8")
    for name, (old, new) in changes.items():
        pattern = r'("path"\s*:\s*' + re.escape(json.dumps(name)) + r'\s*,\s*"sha256"\s*:\s*")' + old + r'(")'
        text, count = re.subn(pattern, lambda m: m[1] + new + m[2], text)
        if count != 1:
            raise ValueError("Ambiguous source binding: " + name)
    for entry in plan["source_files"]:
        if entry["path"] in changes:
            entry["sha256"] = changes[entry["path"]][1]
    if json.loads(text) != plan:
        raise ValueError("Non-binding plan content changed")
    return text.encode("utf-8"), changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--expected-plan-sha256", required=True)
    parser.add_argument("--allow", action="append", default=[])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    candidate, changes = refresh(args.plan.read_bytes(), args.root, args.expected_plan_sha256, args.allow)
    with args.output.open("xb") as output:
        output.write(candidate)
    print(json.dumps({"candidate_sha256": digest(candidate), "changes": changes}, indent=2))


if __name__ == "__main__":
    main()
