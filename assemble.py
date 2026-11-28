#!/usr/bin/env python3
"""Assemble an unused output directory from the code, data and pinned sources."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verified(data, expected, label):
    if digest(data) != expected:
        raise ValueError(f"SHA-256 mismatch for {label}")
    return data


def store(root, name, data):
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def resolve_template(value, documents):
    if isinstance(value, list):
        return [resolve_template(x, documents) for x in value]
    if isinstance(value, dict):
        if set(value) == {"$upstream"}:
            pointer = value["$upstream"]
            text = documents[pointer["file"]]
            for step in pointer["path"]:
                text = text[step]
            if "slice" in pointer:
                start, stop = pointer["slice"]
                text = text[start:stop]
            return text
        return {k: resolve_template(v, documents) for k, v in value.items()}
    return value


def generate(frozen, rows, work):
    # Some historical builders also write execution times. Only the requested,
    # hash-verified input files are transferred out of this disposable copy.
    shutil.copytree(frozen, work)
    for row in rows:
        (work / row["path"]).parent.mkdir(parents=True, exist_ok=True)
    batch = work / "analysis/finqa_validation"
    exp = work / "experiment"

    def run(path, *args):
        subprocess.run([sys.executable, str(path), *map(str, args)], cwd=work,
                       stdout=subprocess.DEVNULL, check=True)

    store(work, "analysis/finqa_validation/history/initial_execution/finqa_evaluate_initial_bytes.py",
          (work / "data/finqa/finqa_evaluate.py").read_bytes() + b"\n")
    run(batch / "code/run_batch.py", "--data", work / "data/finqa", "--root", batch)
    run(exp / "p4b_batch01/code/build_packets.py")
    run(exp / "p4b_batch02b/code/build_packets.py")
    run(exp / "p4b_batch02/run.py")
    common = json.loads((exp / "p4b_batch01/packets/COMMON_CASES.json").read_bytes())
    for case in common:
        del case["draft"]
    (exp / "p4b_batch03b/source_inputs.json").write_text(
        json.dumps(common, indent=2, ensure_ascii=False), encoding="utf-8")
    for row in rows:
        path = row["path"]
        data = verified((work / path).read_bytes(), row["sha256"], path)
        store(frozen, path, data)


def assemble(code, data_root, dest, cache, fetch):
    rows = json.loads((data_root / "REPLAY_MAP.json").read_bytes())["records"]
    full = bool(cache or fetch)
    for row in rows:
        kind, name = row["kind"], row["path"]
        if kind in ("code", "data"):
            home = code if kind == "code" else data_root
            value = (home / name).read_bytes()
        elif kind == "upstream" and full:
            if cache:
                value = (cache / name).read_bytes()
            else:
                with urllib.request.urlopen(row["url"], timeout=90) as response:
                    value = response.read(row["bytes"] + 1)
        else:
            continue
        store(dest, name, verified(value, row["sha256"], name))
    for row in rows:
        if row["kind"] == "alias":
            target = dest / row["target"]
            if target.exists():
                store(dest, row["path"], verified(target.read_bytes(), row["sha256"], row["path"]))
    if full:
        documents = {
            row["path"]: [json.loads(line) for line in (dest / row["path"]).read_bytes().splitlines()]
            for row in rows if row["kind"] == "upstream" and row["path"].endswith(".jsonl")
        }
        for row in rows:
            if row["kind"] != "template":
                continue
            value = verified((data_root / row["asset"]).read_bytes(), row["asset_sha256"], row["asset"])
            result = resolve_template(json.loads(value), documents)
            encoded = (json.dumps(result, indent=2, ensure_ascii=row["ascii"]) + "\n").encode()
            store(dest, row["path"], verified(encoded, row["sha256"], row["path"]))
        with tempfile.TemporaryDirectory() as tmp:
            generate(dest, [r for r in rows if r["kind"] == "generate"], Path(tmp) / "work")
    count = 0
    for row in rows:
        path = dest / row["path"]
        if not path.is_file() and not full:
            continue
        verified(path.read_bytes(), row["sha256"], row["path"])
        count += 1
    return count, len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path, help="extracted Dataverse payload")
    parser.add_argument("--out", required=True, type=Path, help="new output directory")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--upstream", type=Path, help="local root containing pinned data/ inputs")
    source.add_argument("--fetch", action="store_true", help="download the 20 pinned inputs in REPLAY_MAP")
    args = parser.parse_args()
    code = Path(__file__).resolve().parent
    out = args.out.resolve()
    if out.exists():
        raise SystemExit(f"Output already exists: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        assembled = Path(tmp) / "evidence"
        assembled.mkdir()
        count, total = assemble(code, args.data.resolve(), assembled,
                                args.upstream.resolve() if args.upstream else None, args.fetch)
        os.rename(assembled, out)
    print(f"Verified {count} of {total} original replay paths in {out}")


if __name__ == "__main__":
    main()
