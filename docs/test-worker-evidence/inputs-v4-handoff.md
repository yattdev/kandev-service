# Local Testcontainers inputs and required images, revision 4

Status: installed and activated by operation
`04fb575d-2611-40f3-8184-0a2193544fb5`; record `inputs-v4-installed.json`.
Source review, synthetic/public runtime QA, installation/activation and the
original native owner's product qualification are separate records. A missing
installation record means preparation only. No Kandev core patch is included.
The exact existing-MAIN acceptance expires at 2026-11-13T04:45:00.324615Z;
callers cannot renew it. Expiry is a truthful revocation, not permission to
override the guard.

## Coordinator handoff

Use the established parent chain and original INATrace MAIN
`a8f5343a-d7f8-49ec-a338-d7f76af2191e`, task
`63034467-16d2-40bf-8bf4-404e06a60297`, workspace
`25f53734-5aea-490e-b7ba-d5da6fe821dd`. Keep Review and QA separate. The earlier
successful probe from 2026-11-12T00:28:13Z remains valid historical revision-3
evidence; `caller_qualified=false` never meant the probe failed.

After a verified installed/activated revision-4 record, the original MAIN
qualifies that genuinely changed control/policy once with:

```sh
docker kandev testcontainers probe
```

Require `caller_authenticated`, `launch_bound` and `ready` all true. Do not
restart/reset/recycle MAIN or repeat an unchanged failed/unknown job. No host
operator or Support process may impersonate MAIN to manufacture that result.

Then the owner refreshes its exact dirty-candidate custody, including untracked
deliverables; verifies Java 21/Maven 3.9.9 compatibility; prepares dependencies
in its own root's `.kandev-test-worker/maven-repository`; and independently
qualifies every required parent POM, `.mvn` setting, build file, source/resource
and untracked test in the selected inventory. No private worktree was inspected
by maintenance. No global cache, credentials, test edits or image substitutions
were used to prepare this delivery.

Run manifest and job from the SAME native backend working directory. Build the
manifest with repeated `--include` paths relative to the registered task root,
covering the complete required build graph and own Maven cache. Keep its JSON
outside all selected directories, for example
`.kandev-test-worker/source-manifest.json`. The full command after `--` must be
identical in manifest and run:

```sh
mvn -B --no-transfer-progress -Dtest=FreshInstallMigrationTest,DatabaseUpgradeTest,LegacyUniqueIndexMigrationTest,FrenchLanguageMigrationTest,UserAuthApiTest test
```

The native run is:

```sh
docker kandev testcontainers run \
  --source-manifest .kandev-test-worker/source-manifest.json \
  --image mysql:8.4.11 \
  --image mysql:8.4.11@sha256:0744ee5ef89ce6ccfa13de3e579fe6b9e27f93dd70da9c06d2c908b1b193fb8d \
  --image testcontainers/ryuk:0.12.0 --image alpine:3.17 \
  -- mvn -B --no-transfer-progress -Dtest=FreshInstallMigrationTest,DatabaseUpgradeTest,LegacyUniqueIndexMigrationTest,FrenchLanguageMigrationTest,UserAuthApiTest test
```

Both MySQL spellings resolve to the exact required `0744ee…` index, not the
current mutable Docker Hub tag. The older three policy entries are retained.
Selection does not raise the 1 GiB copied-byte quota or guest network authority.
The metadata census still has a 100000-entry/16 MiB path budget. Do not select
unrelated generated trees simply to make them part of the worker input.

Retain exact source/index/untracked custody, command and image/runner/control/
policy receipts; all five Surefire class counts, failures/errors/skips and exit;
`selected_bytes_verified`, `whole_task_metadata_unchanged`, and exact
`cleanup_verified`. `candidate_coverage_qualified=false` requires the owner and
independent product QA to assess coverage; it is not an image/runner denial.
Missing dependencies, tests, nonzero/78 exits, unknown completion, drift or
unverified cleanup are not a pass. Status/receive are exact-owner readback, not
replay. No broad resource cleanup is authorized.

## Provenance and roles

The exact source bundle is `inputs-v4-reviewed-manifest.json`; source/security
review is `inputs-v4-independent-review.json`. These are local host maintenance
records. The persistent host source/operator thread is
`01a1c739-a14c-7922-a1b7-9d92ee9b579f`, UID1000. Independent advisory reviewer is
`/root/native_admission_review`, public runtime QA is
`/root/required_images_runtime_qa`. They are not invented native Kandev role
assignments. Native maintenance owner/reviewer/operator IDs and native plan
versions were not verified and are not fabricated.

Public runtime evidence and reproducible fixture are in
`required-images-v4-public/`; raw immutable image chain metadata and summaries
are retained next to this document. Public fixture execution is not the private
product's native test pass.
