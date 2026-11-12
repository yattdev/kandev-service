# TC_INPUTS_PRIVATE — exact control-path recovery

The denial is the **control operand**, not a selected source or Maven-cache
entry. The recorded preflight used:

```text
.kandev/worker-c87351d-qualification-20261112T233000Z/source-manifest.json
```

Installed worker `6a09ebeb...` calls `selected_path(relative, control=True)`
before opening that control. The reserved `.kandev` private-state component is
rejected even for a manifest control. The generic public error deliberately
does not name the entry. All 6154 declared file paths, 2572 directory paths and
5 ancestor records pass the appropriate selected-path classification; the cwd
also passes. No selected source or cache content was read by Support.

This is correct private-state rejection. No platform fix, policy exemption,
runner replacement, new activation, new approval or service lifecycle action is
needed. The passing probe/capabilities/manifest and old failed preflight remain
historical results and are not repeated here.

## Original MAIN's changed staging recipe

SAME original MAIN `a8f5343a-d7f8-49ec-a338-d7f76af2191e` remains in this cwd:

```text
/data/tasks/8353-establish-the-i_lmgwxk88/.kandev-release-candidates/fr-auth-20261112T213130Z/inatrace-backend
```

1. Root hands the exact reviewed `owner-control-stage.py.txt` source in this
   packet to that existing MAIN through its normal parent relationship. MAIN
   executes it inline in its native shell, with no argument or environment
   substitution. Do not direct an ordinary task to read the Coordinator's
   private evidence directory. The helper is also versioned at
   `scripts/kandev-worker-control-recovery.py` in the canonical deployment source.
2. The helper reads only the identified nonsecret control and creates a NEW
   regular 0400 control at this supported task-root-relative path:

   ```text
   .kandev-test-worker/source-manifest-d7e96a06.json
   ```

   It requires original task/session/cwd/root ownership, exact 2444684 bytes and
   SHA256 `94710b5669ea0742d015756c4548d374fc5cd29e93a352e392a5536fa30ab7ec`,
   exact command and provenance binding. It rejects existing targets, symlinks,
   wrong callers, drift and a control inside any selected directory. It neither
   creates/chmods an existing parent nor touches any selected source/cache file.
   Preserve its stdout as the actual owner staging receipt. Partial/failed
   staging is not automatically replayed or overwritten.
3. Require the receipt state `BYTE_EXACT_CONTROL_STAGED_NOT_PREFLIGHTED`, the
   exact digest/byte count, 6154 unchanged file rows and 2572 unchanged directory
   rows. Original control/evidence stays in place. This is a byte-for-byte
   control copy, not regeneration, source/cache relocation or capability
   activation. Every source/untracked/cache row, identity, owner, cwd, command
   and policy binding is unchanged. The new control is outside all selected
   directories, including the selected cache.
4. Execute exactly ONE changed supported preflight, from the same cwd:

   ```sh
   docker kandev testcontainers preflight --source-manifest .kandev-test-worker/source-manifest-d7e96a06.json -- mvn -B --no-transfer-progress -Dtest=FreshInstallMigrationTest,DatabaseUpgradeTest,LegacyUniqueIndexMigrationTest,FrenchLanguageMigrationTest,UserAuthApiTest test
   ```

   Require actual exit 0, empty/error-free stderr, authenticated original owner,
   `loaded_matches_installed=true`, `runner_contract_qualified=true`,
   `selected_maven_cache=true`, `ready=true` and the expected actual input budget.
   This remains admission, not semantic coverage, dependency completeness or
   successful product tests. Do not repeat the already-passing probe or manifest.
   Drift/failure is retained as a new actual result, not silently omitted or
   automatically retried. Support has not invoked this preflight.
5. Once the existing Root/owner/QA technical predicates pass, SAME MAIN alone
   performs the already-conditionally-approved job, retaining the unchanged
   image pins and Maven command:

   ```sh
   docker kandev testcontainers run --source-manifest .kandev-test-worker/source-manifest-d7e96a06.json --image mysql:8.4.11 --image mysql:8.4.11@sha256:0744ee5ef89ce6ccfa13de3e579fe6b9e27f93dd70da9c06d2c908b1b193fb8d --image testcontainers/ryuk:0.12.0 --image alpine:3.17 -- mvn -B --no-transfer-progress -Dtest=FreshInstallMigrationTest,DatabaseUpgradeTest,LegacyUniqueIndexMigrationTest,FrenchLanguageMigrationTest,UserAuthApiTest test
   ```

   Retain real job/exit/stdout/stderr/XML/per-class totals and exact owned cleanup
   receipts. No new Human approval is missing. There is no Support product job,
   project execution or cleanup result in this packet.

## Exact unchanged assurance and budgets

The raw control stays 2444684 bytes. Exact PAX calculation from its unchanged
metadata gives 425908157 content + 436592640 archive + 2444684 control = 864945481
bytes, below 1073741824. The new control closure is 8732 records / 875753 path bytes,
below 100000 / 16777216. These are pure metadata calculations, not an archive build,
manifest generation or project preflight. Actual admission rechecks everything.

The `.kandev` private-state rejection remains intact. Only the existing explicit
own Maven-cache exception is used. Source+nonprivate-untracked coverage is
equivalent because no manifest byte changes; this does not secretly establish
semantic coverage or absence of embedded secrets. Existing MAIN/QA certification
still owns those facts. Omitted metadata stays UNKNOWN and
`whole_task_metadata_verified=false`; v4/legacy behavior and runtime 1800s budgets,
JDK/Maven/guest, images, network and cleanup rules remain unchanged.

`installed-readback.json` verifies unchanged installed worker/transport/client and
policy pins. `diagnosis.json` identifies the exact rule without private names or
content. `policy-rules.py.txt` contains the exact pure functions extracted from
that public worker revision. Independent synthetic tests use their own temporary
fixtures only. Their success is not original-MAIN or application acceptance.
