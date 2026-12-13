"""Narrow bindings in an isolated, pinned v81 tree, never the user's solver files."""

import runpy
from zipfile import ZipFile

from isolates import require, sha

HOOK = """
// Per-worker diagnostic input, consumed in edge order, reset between trajectories.
namespace {
thread_local const unsigned char *override_masks = nullptr;
thread_local long long mask_count = 0, mask_index = 0;
}
extern "C" long long replay_mask(const unsigned char *p, long long length) {
    const long long consumed = mask_index;
    override_masks = p;
    mask_count = length;
    mask_index = 0;
    return consumed;
}
"""
APPLY = """if (override_masks != nullptr) {
                if (mask_index >= mask_count) return 31;
                const int prescribed = override_masks[mask_index++];
                if (prescribed > 7 || ((bits ^ prescribed) & (7 ^ off))) return 32;
                bits = prescribed;
                for (int l=0; l<3; ++l) rails[l]=(bits >> (2-l)) & 1;
                row[4] = bits;
            }
            """
FILES = (
    "isolates.py",
    "bind_replay.py",
    "replay_io.py",
    "execute.py",
    "matrix.py",
    "rescore.py",
    "analyze.py",
    "test_isolate.py",
    "test_records.py",
)


def stage(parent, plan, root):
    require(sha(parent.read_bytes()) == plan["parent_app_sha256"], "v81 archive")
    runpy.run_path(str(parent))["stage"](parent, root)

    def bind(path, old, new):
        file = root / "experiments" / path
        src = file.read_text()
        require(src.count(old) == 1, "v81 binding changed " + path)
        file.write_text(src.replace(old, new))

    bind(
        "hu_timing/timing_kernel.py", "import ctypes as ct", "import replay_io\nimport ctypes as ct"
    )
    bind(
        "hu_timing/timing_kernel.py",
        "feedback.capture_half(k, delayed, a[2], applied)",
        "replay_io.capture(feedback, k, delayed, a[2], applied)",
    )
    # Independent sensor audit still reconstructs codes, speed, references, both words
    # and ownership. Only its analog inputs may come from the opposite resolution.
    bind(
        "hu_paired/verify_pairs.py",
        "        actual[f][indices] += noise[1:, i] * step",
        "        from replay_io import observation\n"
        "        other = observation(col)\n"
        "        if other is not None:\n"
        "            actual[f][indices] = other[1:]\n"
        "        actual[f][indices] += noise[1:, i] * step",
    )
    bind("hu_paired/dwell.cpp", "#include <array>", "#include <array>\n" + HOOK)
    token = "int status=integrate(map,s,rails,load,dt,row,port,port+2);"
    bind("hu_paired/dwell.cpp", token, APPLY + token)
    bind(
        "hu_motion/audit.py",
        '    close(z["edge_rails"], encode(rails), 0, "diode direction")',
        "    from replay_io import rail_check\n"
        "    rails = unpack(rail_check(z, encode(rails)))\n"
        '    close(z["edge_rails"], encode(rails), 0, "audited rails")',
    )
    # Expose the exact integer endpoints already reconstructed by the parent verifier.
    path = root / "refinement.py"
    require(path.read_text().rstrip().endswith('"partial count")'), "reconstruction changed")
    path.write_text(path.read_text().rstrip() + "\n    return end\n")
    file = root / "worker.py"
    marker = "    arrays = v77.raw_hashes(z)"
    txt = file.read_text()
    require(txt.count(marker) == 1, "source record binding")
    file.write_text(
        txt.replace(
            marker, "    from replay_io import save_aux\n    save_aux(c, z, out)\n" + marker
        )
    )


def materialize(app, root):
    """Both the repository sources and the standalone ZIP use this path."""
    import json

    def read(name):
        if app.suffix == ".zip":
            with ZipFile(app) as z:
                return z.read(name)
        if name in ("refinement.zip", "reference.json"):
            rel = name if name == "refinement.zip" else "evidence/review.json"
            return (app.parent.parent / "hu_refinement" / rel).read_bytes()
        return (app.parent / name).read_bytes()

    cfg = read("contract.json")
    plan = json.loads(cfg)
    parent = root / "refinement.zip"
    parent.write_bytes(read("refinement.zip"))
    ref = read("reference.json")
    require(sha(ref) == plan["parent_review_sha256"], "reference digest")
    stage(parent, plan, root)
    (root / "reference.json").write_bytes(ref)
    (root / "replay-plan.json").write_bytes(cfg)
    for name in FILES:
        (root / name).write_bytes(read(name))
