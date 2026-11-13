# Exact stopped-job escalation audit

Broker `3220efdb-8914-4ffd-9dcb-9e0b1d2ebeb4`, escalation pass 1.
The historical packet remains unchanged. Both deployment and canonical platform
source checkouts were inspected. This is deployment-local worker/report code;
no upstream-only attribution or application failure attribution is made.

The authorized host diagnostic read only the exact job's nonsecret journal,
hashed its retained result without decoding private output, and hashed three
fixed installed controls. Job `b66bf8d2-a1a2-4892-98ef-133a6f7ee6c2` remains
FAILED/cleaned/not-in-progress. The journal and result hashes match the first
packet. Its retained directory still contains only result.json. Installed
worker6a09, operations e5c86b82 and client fc18ec0f are unchanged. This is file
and recorded-job evidence, not a fresh loaded-process/caller attestation.

The guest response contains only header/stdout/stderr. The controller unlinks
the input archive and cleans its exact owned work volume. No supported retained
XML route was missed. These findings do not assert global forensic impossibility
or authorize resource discovery, volume recovery or job replay.

## Corrected owner-side reporting helper

The previous helper hashed both streams but scanned markers only in stdout.
Consequently zero stdout counts could miss relevant stderr evidence. The
correction aggregates fixed known marker counts from BOTH verified streams and
also reports per-stream counts. Raw lines, unknown profile names and property
values remain private. Marker counts never establish Spring root cause.

The new explicit `--summarize-existing` operation is for an already completed
private capture. It checks the same task/session/root/cwd ceiling, retained
directory identities, private regular-file modes, exact failed/cleaned job,
old receipt and all four stream lengths/hashes. It performs no broker request,
does not write files or replace the historical receipt, and does not claim a
fresh broker binding. Unexpected/missing/drifted evidence denies without retry.

This is an original-owner helper correction over existing status/receive,
not a shared worker installation. Review grants source/owner-recipe GO only.
No platform policy, image, guest, broker or service was replaced. The inert
shared metadata-extension candidate in the first packet remains uninstalled.

## Original-owner acceptance recipe

Root supplies the complete exact `owner-capture-v2.py.txt` bytes from this
packet to SAME original MAIN's native shell through the existing parent route.
Support performs neither branch. Verify source SHA256
`a99cb2f670afaba54d744c21af9db558863fb235e79bcb5bdee6fb8cb4d09e31`.

If `.kandev/worker-job-b66bf8d2-3220efdb` already contains the prior successful
capture, run that exact source inline with:

```text
python3 -I -B - --summarize-existing
```

The source is supplied on standard input; the command does not refer to another
task's private path. Return only its sanitized JSON receipt. Keep all existing
raw streams private. No status/receive is reissued by this branch.

Only if capture has never been attempted and the NEW output path is absent,
the same source may run inline as `python3 -I -B -` without arguments. This calls
existing authenticated status/receive once for this exact historical failed job,
retains raw streams0700/0600 and preserves original exit1 in the receipt.
Existing or partial paths reject. Do not automatically try the other branch,
remove a path, repeat a request or substitute host XML after a failure.

The first packet's OWNER-EVIDENCE.md remains the bounded configuration export
request: known-test profile markers, inherited test annotations and POM/Surefire/
resource/config-selection structure, sanitized by existing MAIN/QA. No property
values, raw logs or full source are requested. The asynchronous request for
those facts remains unanswered at this audit's delivery. Until supplied, the
Spring cause remains UNKNOWN; no profile/default/environment injection is
justified. Separately authorized new-source normal Docker testing proceeds
without waiting for this optional investigation.
