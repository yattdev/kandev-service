# Selected-source combined-input repair

The canonical deployment maintenance owner is Codex thread
`01a1c739-a14c-7922-a1b7-9d92ee9b579f`, verified against its exported thread ID.
This repair belongs to the optional isolated worker. Normal shared Docker access
is a separate owner-authorized facility and does not satisfy this worker's
isolation contract.

## Implementation

Canonical `scripts/kandev-test-worker.py` enforces:

```
selected content bytes + actual serialized PAX archive bytes + actual control bytes <= 1073741824
```

The pre-reservation estimate includes PAX extended headers, directory headers,
512-byte file padding, tar end markers and final record padding. The writer also
enforces the same cumulative budget during serialization. Manifest admission
uses the actual control file size, including whitespace. Both the authenticated
service path and direct Runner entry reject oversized selected input before job
reservation. Existing 100000-record, 16 MiB path/control limits, selected closure
checks, private exclusions and resource quotas remain enforced.

Selected Maven runs require the selected task-owned
`.kandev-test-worker/maven-repository`. The unchanged guest maps only that cache
and rejects an occupied destination. No host home, Docker socket, other task
cache or opaque native environment is mapped into the worker guest. Existing
MySQL/Ryuk/Alpine pins, native argv and application assertions are unchanged.

## Supported read-only interface

The existing owner and its distinct QA use their own authenticated task shells:

```sh
docker kandev testcontainers capabilities
docker kandev testcontainers preflight --source-manifest selected-inputs.json -- mvn -B --no-transfer-progress -Dtest=FreshInstallMigrationTest,DatabaseUpgradeTest,LegacyUniqueIndexMigrationTest,FrenchLanguageMigrationTest,UserAuthApiTest test
```

`capabilities` reads no application files and reserves no job. It reports the
actual adapter/control and policy hashes, selected activation, exact caller
owner, immutable runner identity, effective limits/accounting, and the complete
qualified runner/JDK/Maven/settings/profiles/extensions/cache contract. These
are immutable-artifact qualifications, not claims that the product consumed its
settings or dependencies. `preflight` additionally validates only the selected
control/closure, reports combined accounting and checks selected cache presence;
it does not execute Maven, create resources or qualify the application candidate.

The complete contract is returned through the authenticated supported interface,
so it does not require an operator-private evidence directory or task-file relay.

## Durable installation and activation

The existing Dockerfile already copies the canonical worker, operations,
broker and client sources. No upstream Kandev patch or Dockerfile edit is needed.
The broker captures exact trusted source bytes and checks their hash against
bootstrap qualification before constructing the service. Mixed source/policy
fails closed for the worker; the rest of the broker remains available.

The operations loader uses bounded revision-specific adapter slots over the
same retained registrar/supervisor. It does not delete old caches, manufacture
a lease, reset the caller or restart an agent. Old finite native grants retain
their existing fail-closed revision checks; they are not silently renewed.
A matching selected policy includes the `input_accounting` predicate, so the
old supervisor's selected-policy parser cannot admit the new mode as old code.

`install-test-worker-combined.py` is the reviewed operator procedure. It requires
exact committed `main` bytes, a reviewed source/test manifest and a validation
receipt. It holds the normal deployment lock, checks the exact existing caller,
rejects active/uncleaned jobs and other live finite consumers, saves durable
backups, disables admission, installs exact root-owned controls and matching
persistent policy, and checks the preserved runtime before enabling policy.
Failure/uncertainty retains a disabled gate when confirmable and journals the
exact operation; it never rolls back code, retries a job or cleans other resources.

```sh
python3 scripts/install-test-worker-combined.py \
  --reviewed-manifest docs/test-worker-combined-reviewed.json \
  --validation-receipt docs/test-worker-combined-validation.json \
  --preserve-owner docs/test-worker-combined-preserve-owner.json \
  --evidence /private/new-operation-receipt.json --install
```

Policy enablement is not loaded-adapter qualification. The original MAIN must
then call `capabilities` and `preflight`, verify the expected hashes and owner,
and use the normal `run --source-manifest ... --image ... -- <unchanged command>`
interface with the approved images. The existing distinct QA qualifies source,
cache and applicability independently. No new administrator approval for an
already-authorized test run is required.

A live service restart, loaded-adapter readback and application results must be
reported only when actually performed. Neither synthetic bootstrap checks nor a
public smoke test prove those outcomes. This change adds no new mechanism for
persisting grants across a broker process restart; that trust mechanism would
need its own review before any such restart of this retained caller.

## Publication gate

`CLAUDE.md` requires all mandatory tests green before commit. A validation receipt
cannot create approval; an exception must cite an actual explicit instruction
from the instance owner for this exact reviewed revision. Tests must never be
weakened, environment values spoofed or the application execution retired merely
to bypass that gate. Installation remains unavailable until source publication
and this gate are satisfied. See the consolidated result for actual states.

## Delivered instance state

Implementation commit: `83ee6abf791faeb8d3cd1bd09780fd05ab55342e`.
The reviewed procedure installed the control/policy pair without restarting the
original caller. A verified full deployment image now carries the repair for
future no-build starts, while preserving the already-installed platform scripts
byte-for-byte. `kandev-local:latest` selects
`sha256:8638e80e872b7cc951e435760721bd152bf6584448487c51994ce7768fb133c2`.
The running container remains on its original image and retains the installed
controls; no recreation was performed.

All nine image hashes/modes and two isolated bootstrap starts under the real
backend user passed. These fixtures reused only a newly created public policy
volume, then removed it. The real host data mount was never supplied. The
existing persistent selected policy was separately verified. This is not a
cross-install default grant or proof of original-caller qualification.

The owner explicitly granted the narrow publication/install exception for only
the two preserved `USER`/`LOGNAME` failures. Final broad checks are 140/142;
233 focused checks and three isolated public MySQL/Ryuk tests pass. Complete
operator, image and public-runtime evidence is in `test-worker-combined-evidence/`.
The original MAIN/QA still must produce the loaded-capability and private
application results. Use `test-worker-combined-coordinator-prompt.txt`.
