# Public required-image runtime QA

This packet contains public synthetic fixtures and an operator-only reproducer.
It contains no product source, private task/session data, credentials or Maven
cache contents. These results establish image/runtime behavior; they do not
qualify the native product caller or its dirty candidate and do not authorize
installation or activation.

The fixture runs three JUnit cases: real MySQL SQL and container/port cleanup
using `mysql:8.4.11`, the same operations using the literal combined
`mysql:8.4.11@sha256:0744ee5ef89ce6ccfa13de3e579fe6b9e27f93dd70da9c06d2c908b1b193fb8d`,
and exact container/network/volume cleanup after an abruptly halted child JVM.
Assertions verify JDK 21, MySQL `VERSION()` 8.4.11, actual MySQL image config
`ee241324a55f4651d8601d3dcd4a294c5d6c363c46263f7e8d542bbc9c0deacc`,
actual Ryuk 0.12.0 config
`a926383422af308b62b39b3c3527fb4af09cb99fcae506e07c6b6429b513792d`,
and enabled Ryuk. The selected-source fixture also asserts that its untracked
Java deliverable arrived and an omitted synthetic file did not.

The retained public fixture depends on Testcontainers 1.20.4. Its older parser
requires explicit MySQL compatibility metadata for the combined tag/digest
spelling, and its Ryuk container hardcodes 0.11.0. The fixture uses the supported
`ImageNameSubstitutor` extension to request exactly Ryuk 0.12.0 in both JVMs.
This wiring changes only this public fixture. Product assertions, dependencies,
image pins, configuration and source were not read or changed.

`image-runtime-qa.json` records the known first failed run (3 tests, 1 failure,
2 errors, 0 skips) and the separately authorized corrected run (3 tests,
0 failures/errors/skips, Maven exit 0). The first run cleaned completely.
`selected-acquisition-failure.json` preserves a later UNKNOWN journal from a
helper acquisition failure: no VM or application dispatch occurred and all
exact helpers/volumes were proven absent. It was not replayed. A separate
explicit diagnostic decision is recorded there. `helper-diagnostic.json` records
the next acquisition success with bounded public output and empty stderr.
`selected-harness-root-failure.json` preserves its subsequent UNKNOWN result:
the public harness supplied a `/tmp` guest root, which the pinned guest rejects.
Its exact resources were removed; no application completion was claimed. A
separate new qualification decision corrects only this public wire binding.
`selected-header-preflight.json` records the pinned guest validator accepting
the corrected root and rejecting the old one. Selected-source runtime results
are recorded separately in `selected-runtime-qa.json`: Maven exit 0, three tests,
zero failures/errors/skips, with exact cleanup. Both earlier UNKNOWN journals
remain unchanged. `final-helper-diagnostic.json` records the successful final
acquisition. `selected-proof-output.txt` retains bounded positive output.

## Reproduce with public inputs

This is for a trusted installation/QA operator with Docker/KVM access, never a
replacement for guarded task authentication. Preparation is the default;
`--run` explicitly creates one new isolated public fixture job. Use only the
retained public fixture cache whose inventory hash is checked by the harness.
The global `.m2` cache and product caches are forbidden. The cache is copied to
the new source's private `.kandev-test-worker/maven-repository`; no shared cache
or source is mounted in the networked acquisition helper.

The original manager is commit
`fc5a086625dc06de3869fb5053293dd61941d29b`, SHA256
`29e55aba79a6675e1bf869932790ba41d6e9bbf841702f2a05c00a3811630498`.
The selected-source candidate captured for this QA has SHA256
`c9e2658198b2b51b892be6767de293b2d888d42ea844b9d4a1c0f72b4b001f82`.
Use hash-verified files at the two explicitly supplied control paths. The
runner remains pinned to
`sha256:9fd22b5b94371c2f7ea0346bf4ce51e4c1b5d8581b98e3e963d889190e5039ba`.

```bash
python3 docs/test-worker-evidence/required-images-v4-public/reproduce.py \
  --original-control /tmp/verified-original-worker.py \
  --public-cache /tmp/kandev-public-mysql-java-fixture-v1/.kandev-test-worker/maven-repository

# Separate operator decision: run the image/runtime fixture.
python3 docs/test-worker-evidence/required-images-v4-public/reproduce.py \
  --original-control /tmp/verified-original-worker.py \
  --public-cache /tmp/kandev-public-mysql-java-fixture-v1/.kandev-test-worker/maven-repository \
  --run

# Separate operator decision: selected source, same original Runner instance.
python3 docs/test-worker-evidence/required-images-v4-public/reproduce.py \
  --original-control /tmp/verified-original-worker.py \
  --extension-control /tmp/verified-selected-worker.py \
  --extension-sha256 c9e2658198b2b51b892be6767de293b2d888d42ea844b9d4a1c0f72b4b001f82 \
  --public-cache /tmp/kandev-public-mysql-java-fixture-v1/.kandev-test-worker/maven-repository \
  --selected --run
```

The guest command is unchanged: `mvn -B --no-transfer-progress test`.
The host copy remains below a fresh `/tmp` directory. The wire root and cwd map
to `/data/tasks/required-images-public-reproduction`, as required by the pinned
guest schema; no host path is mounted. For selected mode, the archive includes only `pom.xml`, `src` and the explicit
private public cache. A sparse synthetic file of 1,073,741,825 bytes remains
outside those inputs. Both MySQL request spellings are supplied to preparation
and must resolve to one immutable acquisition recipe entry.

Original commands retained in the temporary evidence packet:

```text
python3 /tmp/kandev-required-images-qa-9aacc04f8ac14a49a3cad9279dd5bc1e/runtime-qa.py
python3 /tmp/kandev-required-images-qa-9aacc04f8ac14a49a3cad9279dd5bc1e/corrected-runtime-qa.py
python3 /tmp/kandev-required-images-qa-9aacc04f8ac14a49a3cad9279dd5bc1e/selected-runtime-qa.py
python3 /tmp/kandev-required-images-qa-9aacc04f8ac14a49a3cad9279dd5bc1e/selected-diagnostic-runtime-qa.py
python3 /tmp/kandev-required-images-qa-9aacc04f8ac14a49a3cad9279dd5bc1e/selected-final-runtime-qa.py
```

The independent image/runtime full qualification packet is
`/tmp/kandev-required-images-qa-9aacc04f8ac14a49a3cad9279dd5bc1e/qualification.json`,
SHA256 `f080bb8fed75689327c8352dc8ba74525d51aa1d449305432e70fad867202859`.
Its bounded summary is copied here. The first failed logs, exact source
inventory and cache inventory are retained in that temporary packet by
reference, rather than copying the cache or large inventories into Git.

Every worker has external network denied, no host socket/mounts or published
ports, a read-only root, dropped capabilities, and only `/dev/kvm`. Its private
networked image helper has no task source, host socket or device. Exact
instance/job/nonce ownership governs cleanup; no unrelated resource cleanup
occurs. A selected-files pass reports `candidate_coverage_qualified=false`:
selection coverage remains the native product owner's separate responsibility.
