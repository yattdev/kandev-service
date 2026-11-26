# Stale deployment-session dispatch diagnosis

Request `45c4aa61-ca64-4469-be35-2f081b54918e`. Diagnosis and private synthetic validation only. **Recovery remains BLOCKED; no live repair, installation, restart, launch, interruption or queue mutation occurred.**

## Exact observed ownership

Workspace `25f53734-5aea-490e-b7ba-d5da6fe821dd`; task `8096dddf-62d8-4418-b0e2-6be6229942d9`; original primary session `713ffaf0-0a21-41bc-a3f6-6bfd023b102c`; profile `c06ad00e-0da1-429a-8174-54f97164a289`. Host Support verified workspace/task/profile before exact-target read-only SQLite projections. These are Support diagnostics, not a SQL or hidden-API recipe for Root.

At `2026-11-26T03:23:45Z` and `03:33:45Z`:

- Session remains RUNNING, updated `2026-11-25T23:35:44.146110173Z`.
- Executor `cd570b33-e004-42cd-b42a-b6d2ea126f78` remains ready, last seen `23:35:51.125750661Z`, standalone runtime. Linked environment `4d067edc-439b-49ee-802a-ecf75a98e216` remains ready.
- Exactly the submitted compaction entry `bf551a7f-1ff0-4729-a334-10f4a0af3b07` remains at position121, queued `02:15:39.692377416Z`, 3338 characters, sender task/session match Root. Its body was not exported. Incarnation `c7e81a06-157e-4ec6-a169-11e92c223eb1`, Auto-run true, send-now generation7 and status generation590 are unchanged. No pending move exists for this exact target.
- Wakeup turn `1ec7817c-eba7-49db-b92e-bbe9d151f718`, started `23:35:19.830038402Z`, remains open. The older captured turn `dc06a11e-7895-42c2-8ff1-dcce491b1324` was completed at `23:35:14.790109506Z`.

The kernel independently confirms the retained native runtime exists. Controller PID359 and agent-group leader PID545749 match their recorded birth tokens, not just reused PID numbers. The exact descendant tree includes the sandbox, adapter/node processes, Codex PID548829 and code-mode helper PID559434. All were sleeping at the snapshot. **Sleeping, retained process presence, CPU counters and missing recent messages do not prove absence of active or detached host work.** No process was stopped or probed with signals. Public evidence hashes boot-containing birth tokens; no argv, environment or payload is exported.

## Confirmed completion mismatch

Finite exact-target native/backend event windows show:

1. Execution became ready at `23:35:14.783Z` after the first turn.
2. A wakeup-driven turn flipped it back to Running at `23:35:19.295Z`.
3. Native completion was processed at `23:35:51.125Z`.
4. Orchestrator settlement at `23:35:51.138Z` rejected captured turn `dc06…` because active turn `1ec7…` superseded it. The exact private error was matched against the public source's fixed format and exported only as `CAPTURED_TURN_SUPERSEDED` plus known IDs.
5. At `02:15:39.692Z`, Root's entry was queued. At `02:15:39.696Z`, prompt admission rejected the still-RUNNING session as busy. No delivery of that compaction operation was observed.

The durable binding is generation1/submission `prompt:internal:4c07f7a7-319c-4b06-bcb4-48fe9f749cba`, stream `c7e81a06-157e-4ec6-a169-11e92c223eb1:g2`, and still carries `dc06…`. This proves an actual captured-turn mismatch, not an inference from an old row. It does not attest current in-memory prompt quiescence.

## Source and installed qualification

Both checkouts were inspected. Deployment main began at `f646550908c7397e60c5531038ffb0f858c5b483`; primary source checkout at `cfd6bdf65ae6f631d7701c105791a099c0325cc3` was preserved with unrelated changes. No platform or product code was edited.

Fresh installed public hashes:

- Backend `6d234280b9f0b757e6a2f12ab7d1708ba79cb3440faed9f0e28a1e6db855bf8b`.
- Agentctl `933d38c1551698c7bd761710d91d00dd2c30f2adaf992858a771609435aa0917`.

Official upstream `v0.101.0` was remotely verified: tag object `f4484e17d99b805cd980ade543dbd4e2c5d6c4f8`, peeled source `3c2f7e98689aab4e7bc97ece277c4f5abe04e951`. Version/tag association is **not** independent build attestation for those binary hashes. The exact source guard/error matches the observed event; characterization is source proof, not a rebuilt or installed candidate.

`source-fixture` runs three selected real source methods with dependency fakes, changing only package/import type qualification. Six offline cases pass: old captured completion preserves wakeup successor; correct capture can settle its exact turn; accepted successor remains protected; unavailable turn lookup fails closed; stale generation does not sweep a successor; no-active-turn is harmless. This is not a full backend suite, live runtime test, proposed guard weakening or affected-owner acceptance.

Relevant official source:

- `event_handlers_streaming.go`: `completeTurnForStreamEvent` captures one turn and uses checked settlement.
- `service.go`: `verifyExpectedTurnOwnership` rejects a different active turn.
- `task_operations.go`: `checkSessionPromptable` rejects RUNNING before queue dispatch.
- `manager_events.go`: native completion and lifecycle ready ownership are distinct from task-session/turn settlement.

## Exhausted read route and exact remaining dependency

The documented local instance `GET /api/v1/status`, framed with the exact `X-Instance-ID`, requires existing controller authentication (HTTP401). This exact executor and linked environment do not contain a persisted controller-auth reference. No credential or master key was read or changed; no new handshake, token or caller was created. Status alone would establish process health, not absence of a pending prompt.

The documented read-only native delivery/submission endpoints exist in release source, but require that same existing authenticated controller context. Source-derived session/environment journal paths and the birth-verified controller's bounded open-descriptor index supplied no exact-owner journal handle. This does not establish journal loss or absence elsewhere. No guessed root, foreign journal scan, raw replay, process-memory extraction or alternate credential was used.

**Missing dependency:** a read-only observation from the existing Kandev lifecycle/runtime owner, through its existing cached controller client, binding current prompt/submission generation and foreground/background/cancel/accepted-dispatch ownership to this exact execution and kernel birth identity. There is no exposed supported host/Root lookup that supplies that attestation from this request's available context. Host permissions are not the blocker; extracting credentials or inventing a replacement context is not a preserving substitute.

The existing **Kandev orchestrator/lifecycle maintainer** owns this observation and any separately scoped preserving settlement. This is not a request to the Human to reapprove compaction, and no target relay has been sent.

## Smallest separately bound continuation and acceptance

Do not interrupt, resume/relaunch, force-drain, duplicate the prompt or manually rewrite RUNNING. No repair/acceptance operation is authorized by this diagnosis.

A follow-up maintenance contract should first obtain the exact original-runtime observation above. If active prompt or host work exists, preserve it and identify its own terminal trigger. If quiescence and the retained native completion are independently attested, qualify a domain-owned, idempotent compare-and-set settlement of **only wakeup turn `1ec7…`** and its exact session/execution generation. It must preserve the original runtime/profile/incarnation, background registrations, pending move guards and all queue entry bytes/identity/order; stop on any changed ownership. It must not replay host, Git, deploy, Ansible, source or provider operations, or use the old captured turn to sweep a successor. Direct SQL mutation is not the repair route.

Only after that separately authorized settlement may Root bind one existing-owner compaction delivery of the original entry `bf551…`, with no new prompt or actor. Finite acceptance: one native original-session receipt linked to that entry/turn, one bounded supported plan read verifying the requested compaction and preserved facts, plus exact entry consumed once and no unrelated queue/workflow/resource changes. Any uncertainty or new owner stops the operation; no automatic retry. No runnable owner acceptance command can be certified before the ownership observation and maintenance qualification.

The staging/prod checkouts, dirty roles, ten local commits, APP_KEY, storage/data and task plan were never accessed or changed by Support. Container identity/start/restart count and session/queue projections are preserved in the evidence.
