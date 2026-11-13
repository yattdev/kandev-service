# Exact stopped-job execution and report investigation

Job b66bf8d2-a1a2-4892-98ef-133a6f7ee6c2 belongs to the original task/session/
execution and is recorded FAILED, cleaned=true, in_progress=false. Its retained
job directory contains only `result.json`. Support hashed that private result
without decoding stdout/stderr and projected only nonsecret journal fields.
The initial read-only diagnostic assumed root-owned journal files and failed;
fixed-path stat established backend UID1000/mode0600 custody, then the scoped
projection succeeded. No job or lifecycle operation was attempted or retried.

## Actual retention limitation

The pinned guest source 6ff0ded7 exports a response header plus stdout and stderr.
It has no Surefire XML collector or report stream. Controller Runner.run retains
the result JSON and journal, unlinks its input archive and cleans the exact owned
VM/work volume. The exact job's cleanup record and retained-file inspection agree.
Therefore the actual five XML files were not retained by this supported worker
protocol; they cannot be exported through its retained artifacts. This makes no
claim about global forensic recovery. No stale host XML, reconstructed XML or
re-execution is substituted.

The journal is 6640 bytes/SHA256
`92640ae49578a14dbeb56821618c8a3c7f2b4365c54e6ddaea5514840f8462e4`.
The private result is 1132099 bytes/SHA256
`5546b9fdccfe978bd37cfb036b8126e177a3b1f719de2ff4aad95475ce83609a`.
Source archive SHA256 `ab2152d98f5ba8f613a578658acccde4e5cbf2bbc747a8ccbf86f4a947dc6b8f`
and manifest94710b56 bind the recorded sealed inputs. Source.archive is no longer
retained; no application/cache contents were opened by Support.

## Supported original-owner export now

The installed 6a09 revision ALREADY frames status correctly. An initial reviewer
framing hypothesis was checked against that exact source and withdrawn; no such
defect is claimed. Existing owner-authenticated operations are:

```sh
docker kandev testcontainers status b66bf8d2-a1a2-4892-98ef-133a6f7ee6c2
docker kandev testcontainers receive b66bf8d2-a1a2-4892-98ef-133a6f7ee6c2
```

Status returns limited safe journal fields/source receipts. Receive returns the
actual retained process output and its worker receipt, keeping original exit 1.
It is evidence retrieval, not test execution or success. Raw output stays private.

The reusable original-owner `owner-capture.py.txt` wrapper provides bounded
capture over these existing operations, with no platform installation required.
It verifies this exact FAILED/cleaned job, writes new 0700/0600 artifacts, records
stream hashes/exits and emits only fixed safe profile/key marker counts. It
requests neither source/cache content nor a new worker run. Root hands its exact
reviewed source to the SAME existing MAIN; Support does not impersonate it.
Original-owner capture remains NOT_RUN by Support.

## Execution/resource attribution

The supplied manifest selects the test properties at SHA 04dd73d9; selected byte
verification and the eleven-resource Maven copy message are retained owner
evidence. The public guest source extracts regular archive members, passes the
exact cwd/argv and uses only synthesized public environment values. There is no
demonstrated property deletion, profile rewrite or argument substitution.
These facts do not prove actual Spring active profiles or effective classpath.
The unresolved keys do not establish absent defaults, and Support has not read
their source bodies or injected configuration.

`OWNER-EVIDENCE.md` specifies the smallest missing owner-sanitized export from
existing logs and unchanged test/POM configuration. Root cause remains UNKNOWN
until those facts distinguish application configuration from a worker defect.
Normal guarded Docker work on new source is independently authorized and must
not wait for this optional investigation. No application replay is requested.

## Tested optional metadata extension — NOT INSTALLED

The source candidate adds private journal/result byte counts and SHA256 hashes,
explicit current-runner XML retention state and a final authority recheck to
`status JOB`. It preserves owner equality, UUID grammar, execution limits and
all current output. It hashes result bytes without decoding logs. It moves
runner initialization after status/receive so those paths need no Ledger create.
This cannot recover XML never exported by the historical guest protocol.

The candidate is retained as `worker-status-evidence-candidate.py.txt` and an
exact integration patch. The canonical build-input worker source was restored
byte-for-byte to 6a09 after preserving the candidate; this prevents an unrelated
future image build from silently publishing an unqualified shared revision.
Candidate-only tests load that exact inert source, not the installed service.

The candidate is not installed. Existing `install-test-worker-combined.py`
enumerates all jobs and finite grants and performs broader live launch readback;
its idle observation is not a retained-supervisor admission fence. Shared
control replacement can invalidate in-flight registered/finite bindings. Those
checks must not be removed or treated as proof of preservation. Under this
request's no-foreign-enumeration/no-other-consumer-change/no-restart boundary,
there is no qualified preserving publication operation for this shared change.

Canonical source/operator route 01a1c739-a14c-7922-a1b7-9d92ee9b579f owns any future
retained-supervisor fence/versioned publication integration and independent
installation qualification. This is not a new assignee/work order or missing
Human consent. The existing owner capture operation above works independently;
it does not wait for this optional extension.

All new tests are synthetic owned fixtures. Historical 53/503 normal-route passes
and this exact failed worker run remain separate. No probe/capabilities/manifest/
preflight/job/Maven/application test, service restart, selected-source read or
application state change was performed by Support.
