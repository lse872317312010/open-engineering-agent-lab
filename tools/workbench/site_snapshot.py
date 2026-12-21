"""Read the already audited Site v94 magnetic snapshot if the Actions copy expires."""

import base64
import hashlib
import json
import re
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SITE = "https://oeal-engineering-workbench.lse87231731.chatgpt.site"
REFERENCE = Path(__file__).with_suffix(".json")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def block(meta):
    key, size = meta["sha"], meta["size"]
    if not re.fullmatch("[a-f0-9]{64}", key) or not 0 < size <= 9 * 1024 * 1024:
        raise ValueError("Invalid Site snapshot block reference")
    url = f"{SITE}/assets/linked/{key}.bin"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=30) as stream:
                content = stream.read(size + 1)
            break
        except OSError:
            if attempt == 2:
                raise
    if len(content) != size or sha(content) != key:
        raise ValueError("Site snapshot block failed SHA-256 verification: " + key)
    return content


def check_sources(ref, recipe, spec, motor):
    if ref["recipe_sha256"] != recipe:
        raise ValueError("The current solver inputs differ from the registered Site recipe")
    if ref["model"] != spec["model"] or ref["model"] != sha(motor):
        raise ValueError("Site motor model mismatch")
    if len(spec["runs"]) != 52 or any(len(row["points"]) != 285 for row in spec["runs"]):
        raise ValueError("Unexpected replay clock or case count")


def restore(ref, recipe, spec, motor):
    check_sources(ref, recipe, spec, motor)
    data = json.loads(zlib.decompress(block(ref["manifest"])))
    fields = data["induction"]
    if fields["solver"] != ref["solver"] or fields["model"] != ref["model"]:
        raise ValueError("Unknown Site solver or model")
    registered = {str(r["index"]): r["digest"] for r in spec["runs"]}
    if len(registered) != 52 or registered != {k: r["trace"] for k, r in fields["runs"].items()}:
        raise ValueError("Site source trace mismatch")

    # Preserve the exact zlib columns and insertion order used by compress_replay.py.
    keys = [m[col] for m in fields["meshes"] for col in ("id", "basis")]
    keys.extend(r["data"] for r in fields["runs"].values())

    def columns(key):
        meta = data["embedded"][key]
        raw = block(meta)
        pos = 0
        values = {}
        for name, size in meta["columns"]:
            part = raw[pos : pos + size]
            pos += size
            if size <= 0 or len(part) != size or name in values:
                raise ValueError("Invalid snapshot column")
            values[name] = base64.b64encode(part).decode("ascii")
        if pos != len(raw) or sha(json.dumps(values, sort_keys=True).encode())[:24] != key:
            raise ValueError("Site array integrity check failed")
        return key, values

    with ThreadPoolExecutor(max_workers=4) as pool:
        fields["embedded"] = dict(pool.map(columns, keys))
    result = json.dumps(fields, allow_nan=False, separators=(",", ":")).encode("ascii")
    if len(result) != ref["bytes"] or sha(result) != ref["sha256"]:
        raise ValueError("The reconstructed snapshot differs from the full native audit")
    return result


def recover_site(proof, work, recipe, name):
    ref = json.loads(REFERENCE.read_bytes())
    inputs = json.loads((work / "requests.json").read_bytes())
    result = restore(ref, recipe, inputs, (work / "motor.fem").read_bytes())
    proof.mkdir(parents=True, exist_ok=True)
    (proof / "replay-magnetic.json").write_bytes(result)
    origin = dict(
        name=name,
        sha256=ref["sha256"],
        site_version=ref["version"],
        site_revision=ref["site_revision"],
        url=SITE + "/workbench.html#analysis/replay",
    )
    build = dict(solver_sha256=ref["solver"], recipe_sha256=recipe, source="Site snapshot")
    for file, info in [
        ("origin", origin),
        ("browser-check", ref["native_audit"]),
        ("build", build),
    ]:
        (proof / (file + ".json")).write_text(json.dumps(info, indent=2) + "\n", encoding="utf8")
    print("Restored the independently audited Site v94 snapshot. SHA-256:", ref["sha256"])
