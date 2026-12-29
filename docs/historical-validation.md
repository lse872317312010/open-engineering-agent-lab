# Current native validation and immutable Track E/F validation

The native FOC projector and StudyTools recomputation now cross-check the recorded
average bridge duties with the dq voltage expressed at the claimed electrical
angle epoch. This protects new native simulation evidence only; it does not
identify actual hardware actuation or establish paper-level acceptance.

The existing Track E/F proof/receipt validators remain unchanged. They pin old
source bytes and must reject the improved core. The original source-dependent
test suites at revision `6e5247f0914b468192044b80c56b49ba6027d1d5` are not re-run
against the evolving source tree. The current versions of those test modules
instead test the rejection boundary. Synthetic gate-contract tests remain in
ordinary test discovery. Run both lanes when changing either boundary:

```sh
# Current source and semantic regression (ordinary editable package install).
python -m unittest discover -s tests -v
python -m pytest

# Historical source gate and original test suite, no implicit network.
python -I benchmarks/verify_historical_lanes.py
```

The historical runner requires the exact commit and its required pinned ancestry
to exist locally. It makes one disposable detached Git worktree, selects that
checkout's own modules in a fresh interpreter with an empty private bytecode-cache
prefix and disabled cache writes, runs the unchanged original E/F
preflight gates and original E/F tests, then checks that the historical gates
reject the changed core bytes in the disposable worktree. It restores the old
files and removes only that temporary checkout. Missing history fails clearly.
Before execution the runner verifies every actual source/fixture blob against the
pinned Git tree (including files hidden from Git status), rejects extra or linked
files/directories even if ignored, and checks again after execution. This also
protects historical nested processes whose original environment helper strips
Python cache variables. Each direct child also receives empty private home/user
cache directories so nested Python helpers do not fall back to the caller's
user site. A provided checkout with any old caches or generated
products fails closed; no user file is deleted. Use the default disposable
checkout to preserve those products in place. A trusted Python installation and
dependencies, and no concurrent external modification of the checkout, are
required.
For an intentionally provisioned separate clean checkout, use the following
instead (no writes to that provided checkout):

```sh
python -I benchmarks/verify_historical_lanes.py --checkout /absolute/old-checkout
```

For a shallow clone, obtain the pinned history explicitly before running the
historical lane, for example:

```sh
git fetch --no-tags --depth=100 origin 6e5247f0914b468192044b80c56b49ba6027d1d5
python -I benchmarks/verify_historical_lanes.py
```

The existing main CI workflow runs this historical lane once on Python 3.12 for
relevant changes, or when its base diff cannot be established. It fetches only
the pinned history if necessary; the tests do not download anything. It does
not rebuild original external ZIP archives, rerun Lean proofs, or imply
complete historical experiment or scientific acceptance. Full retrospective
artifact verification still requires the original archives and original
receipt-specific source/proof tools in their documented identity.

AB source manifests for *new* runs are updated only to exact reviewed source
hashes. Historical AB ledgers are verified using their recorded source revision;
no old manifest is relabelled. Track E/F historical evidence and archive pins
are never refreshed to make improved source pass.
