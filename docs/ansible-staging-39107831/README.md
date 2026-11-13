# Current-owner staging admission: source result, not an installed route

Request `39107831-9159-40cc-aa7d-6ada5705698b` concerns deployment task
`8096dddf-62d8-4418-b0e2-6be6229942d9`, current session
`01ac46ab-9bbf-4bf1-8d59-c0bdc2cf50c5`. No production operation is authorized.

The seven selected public staging files were read without modifying the task.
They match the index at `b019a832aad09b068d41f759d93dc5a347c3d40f`.
The entry pins Co-Up to `d3792774e2fbdcf56faa65b8ec6f00fa84d7c835`, uses
`staging10`/`sflinno`/become and the inventory resolves that target to the
requested staging hostname. The deployment mutation block is guarded by literal
`not ansible_check_mode`. Private slurp/comparison tasks use literal `no_log`.
See `source-audit.json` for exact source hashes and unchanged index hash.

`scripts/kandev-ansible-staging-admission.py` is an inert pure library. It has no
CLI, executor, SSH client, credential reader, runtime loader, installer or task
writer. Its tests exercise staging-only argv, generated single-host inventory,
new session, launch-generation drift, source drift, optional setting grammar,
exact approved-reference equality and bounded stat projection. It does not
authenticate an identity record merely by validating its shape or equality.
Caller-authored copies of both arguments cannot establish authentication.

The public grammar proposed for a future reviewed transport is exactly:

```text
--contract
--discover-staging-metadata
-i inventory -l staging10 coup-docker-staging.yml --check
```

There is no installed command for this new session. These are argument schemas,
not acceptance instructions. Do not invoke a predecessor entry with these IDs,
change identity variables or use its private interpreter/context. No current-
owner acceptance, SSH login, become or remote-reference availability is proved.

The optional setting grammar accepts only the six named site inputs. Missing
inputs are not an admission failure and receive no fabricated defaults. A
future transport must additionally bind approved exact reference values to the
current target, key set, retained descriptor and hash. Path grammar alone does
not prove staging ownership. No whole legacy-vars file is imported.

The discovery proposal is deliberately metadata-only: stat the source-declared
project directory and Compose-file reference, plus explicitly approved exact
reference values. It must not read file bodies, scan directories, enumerate
Docker networks or accept shell commands. Metadata labels and stat consistency
are checked. Actual port and network status remain UNKNOWN; a declared name or
port is not a runtime observation. This proposal does not yet supply the full
requested reusable discovery operation.

The unresolved delivery boundary is fresh trusted current-launch evidence and
its provision/execution integration. The old public provisioner is hard-bound
to the predecessor's admission and runtime. It cannot establish this session's
execution/incarnation/environment/generation or supply a new runtime by changing
constants. No new namespace-history reconstruction is required or claimed.

The reviewed host diagnostic proposed using the already installed exact-root
metadata reader, with fixed task/session/workspace hints. Automatic approval
review rejected it before execution, citing retained task-metadata lookup
restrictions. A second review included the current explicit binding requirement
and excluded the SSH-reference stat; that was also rejected before execution.
Neither attempt ran. No alternate database/API/process/environment lookup was
used. Existing Human approval is acknowledged; automatic-review rejection is
the effective access boundary in this Support execution.

The canonical instance maintenance/operator route must provide a supported,
authenticated nonsecret current-launch record and retained-root provision lease
for this session, then qualify an independent pinned runtime and fixed staging
SSH/host-key references. The concrete record requires task, workspace, session,
execution, incarnation, environment, ownership generation and registered root;
the operator must recheck it at admission and completion. Its source provenance
must establish authentication, not simply list IDs supplied by this request.
The documented canonical source thread is
`01a1c739-a14c-7922-a1b7-9d92ee9b579f`; no executing person, accepted work order,
native task mapping or ETA is inferred from that thread ID.

Only after independent review of the complete transport, isolated configuration,
SSH reference bindings, source/control pins, journaling and provision transaction
can a new public executable be installed and its loaded revision read back.
Current MAIN then performs its own contract/discovery/check acceptance. The
Support result is BLOCKED, with source-only work retained; no route activation
or staging/production contact occurred.
