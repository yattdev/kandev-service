# Effective generation6 runner contract

This packet supplies the missing immutable public contract for runner
`sha256:3dcc2d64d2a657220ffd341b02fbf286539c6b30d64a88b607f56b39bcdf0397`.
It does not qualify application inputs or replay readiness. The current
source-defined defaults are established by complete extracted public files,
source-bound offline tests and a distinct independent review. A separate
installed combined-budget predicate is unsupported, as described below.

`contract.json` is the complete machine-readable contract. `public/guest/`
contains the exact guest agent, boot initialization, Maven launcher, settings,
toolchains, classworlds configuration, Maven RC and Java release. The XML
comments contain Apache's fictitious examples, not actual credentials. Complete
OCI/config/manifests/package-lock evidence and the exact inspection sources are
included. The original application's filesystem/cache was never read.

## Exact artifact chain

The retained public archive is782154240bytes, SHA256
`3ca1c163d670341ac0ddf61178b564b4d9174637f6bef38615473376e10eb863`.
Its OCI index is the runner ID3dcc, AMD64 manifest is
`c939c6280791e40b64af75282db7b5bec17f729ba52ea54b3d28f98626d7f1a2`,
and image config is
`d8b6905c2ef484e4c267366b2f2f30609fe0814cda490ea5f17bec7cfabd6350`.
All six layer hashes were verified. The appliance base.qcow2 is
`b48909a8a006a1e55d26198f834c579d0bf920ef8a859a4cbdf197ae4ddc246b`;
its read-only offline conversion matches the original root.ext4 SHA256
`6981712eab14f816e580d98eb7c9021e3d42041bb9746db58ba7b2a1d0b4ba43`.
No disk was mounted or booted. No Docker/VM/engine operation was performed.

OCI entrypoint is `python3 /usr/local/bin/kandev-test-worker-entry.py`, cwd `/`.
Entry29dd verifies runner manifestefa4 and appliance assets, creates a fresh
fixed-capacity private raw disk, and boots the supplied kernel/initramfs.
Guest6ff initializes only its own filesystem and engine. Current Runneraa sends
server-derived root/cwd, unchanged argv, source length/digest and timeout; it
sends NO environment map. The selected PAX archive is extracted to a new root
at the same absolute task path inside the guest, and execution uses the same
root-contained cwd. There is no host source/home/socket mount or guest NIC.

## Actual toolchain and Maven inputs

| Input | Exact default |
| --- | --- |
| JDK | `/usr/lib/jvm/java-21-openjdk`, Alpine21.0.11+10-alpine-r0, musl |
| Java executable | `$JAVA_HOME/bin/java`, public appliance regular0755/root-owned file |
| Maven | `/usr/bin/mvn` symlink to `/usr/share/java/maven-3/bin/mvn`, version3.9.9 |
| Maven home | `/usr/share/java/maven-3` |
| Worker identity/home | Guestuid1000/gid1000, passwd home `/home/worker` |
| Global settings | `/usr/share/java/maven-3/conf/settings.xml` |
| User settings/toolchains/RC | Absent from the pristine worker home |
| Global profiles/servers/proxies/localRepository override | None; default HTTP blocker mirror remains |
| Global extension directories | `lib/ext`, `redisson`, `hazelcast` absent; optional classworlds patterns remain |
| Global toolchains | Public XML contains no active toolchain |
| System RC | `/etc/mavenrc` sets only `M2_HOME`; `/usr/local/etc/mavenrc` absent |

Fixed public-image stats prove no earlier `mvn` shadow exists in
`/usr/local/sbin`, `/usr/local/bin` or `/usr/sbin`. The JDK is not copied native
Temurin. Matching Java21/Maven3.9.9 does not establish vendor, libc, JNI/classifier
or application profile equivalence. `user.home`/default repository evidence is
source-derived; no product JVM was run or measured here.

The guest synthesizes PATH, HOME, USER, LOGNAME, LANG, JAVA_HOME and guest-only
Docker/Testcontainers variables. Native Maven options, Java options, proxy,
credential/context, home and settings values are not forwarded. The complete
public constants and precedence are visible in guest6ff. Ryuk is explicitly
enabled (`TESTCONTAINERS_RYUK_DISABLED=false`); no selector or image is replaced.

Only `<registered-root>/.kandev-test-worker/maven-repository` from the sealed
selected archive is linked at `/home/worker/.m2/repository`. No native settings
or cache outside that selected subtree are copied. An existing guest repository,
including an asset-preloaded repository, is an explicit ambiguity rejection;
there is no merge/fallback. A missing task cache does not claim completeness.
The standard Maven default repository is under Java `user.home`; this default
is also documented in the complete extracted global settings.

The installed denylist rejects known private source components, `.env` variants,
links/special inputs and private worker state. Cache POM/JAR/metadata files are
repository data, not user/global settings. The denylist is not a content-secret
scanner: original owner and distinct QA must qualify every selected project and
cache byte as nonprivate. Support did not inspect those bytes.

Project POMs/profiles, `.mvn/jvm.config`, `.mvn/maven.config`, `.mvn/extensions.xml`,
settings/toolchain references and selected resources remain effective inputs.
They can change JVM properties, repository choice, profiles or extensions.
The owner/QA must positively establish their frozen project's effective closure,
including no `user.home`/repository/settings redirection away from the declared
mapping. No platform claim of zero application profiles is made. Maven3.9.9's
[versioned CLI source](https://maven.apache.org/ref/3.9.9/maven-embedder/xref/org/apache/maven/cli/MavenCli.html)
and [settings processor](https://maven.apache.org/ref/3.9.9/maven-embedder/xref/org/apache/maven/cli/configuration/SettingsXmlConfigurationProcessor.html)
identify those project/settings inputs. Offline Surefire/JUnit provider and
platform-specific dependency completeness remain owner responsibilities.

## Installed limit gap and uninstalled tightening candidate

The actual installed aa worker enforces content<=1GiB and archive<=1GiB+64MiB
SEPARATELY. It has no combined content+archive+control guard. This is a static
unsupported predicate, not a failed product job or evidence that this private
candidate exceeds any bound. Owner/QA's reported estimates were not remeasured
and do not replace an atomic admission snapshot.

`combined-budget.patch.txt` and `combined-budget-candidate.py.txt` propose an
exact tightening against aa, retaining the same runner and guest:

- Compute exact tar/PAX headers, padded payload, terminal records and actual
  manifest-control bytes in one cumulative1GiB budget during manifest loading,
  before reservation/resources. Recheck when sealing.
- Enforce the same sum on every archive write; an underestimated/new oversized
  archive fails within existing own-partial-archive cleanup.
- Return explicit combined accounting in selected-source receipts. No quota
  reset or cap increase, source relocation, omission or input truncation.
- Preserve v4 whole-root behavior, selected-only100000record/16MiBpath budgets,
  ownership/private/link/TOCTOU checks, omitted assurance UNKNOWN and
  `whole_task_metadata_verified=false`.

Candidate source is129022bytes, SHA256
`1e2cd6996ec33a80615b23549357da41c3dbf66a948184bb8545288686f9ea1d`.
It is NOT installed/activated. Installation is outside this request's grant.
`proposed-operation.json` describes the exact preserving operator gates for
Root's decision through existing canonical maintenance thread01a1c739.
No new platform task, authority, fallback executor or installation is created.

## Finite evidence and original-owner acceptance

Run source regressions from the canonical checkout with:

```sh
python3 -B -m unittest discover -s tests -p test_effective_runner_contract.py
```

These tests perform actual sentinel filesystem resolution through the exact
guest cache mapper, validate extracted settings/profile baseline, reject private
or ambiguous mapping, verify no native environment forwarding, preserve the
five-class Popen argv and Ryuk, and exercise the uninstalled combined-budget
candidate at/above limits, actual UTF8/PAX/control accounting and streaming
failure cleanup. They do not launch Java, Maven, a VM, a worker job or application
classes. They are not proof of Maven provider consumption or product success.
All test-created temporary fixtures are scoped and removed; no Docker resource
is created. The independently verified public inspection artifacts remain
retained as evidence, not task resources.

The only unchanged product argv after `--` remains:

```text
mvn -B --no-transfer-progress -Dtest=FreshInstallMigrationTest,DatabaseUpgradeTest,LegacyUniqueIndexMigrationTest,FrenchLanguageMigrationTest,UserAuthApiTest test
```

The existing owner supplies its own qualified include paths, actual manifest and
fresh exact HEAD/index/tracked/untracked binding. Root owns resolution of the
explicit installed-budget predicate and conditional admission; original MAIN
alone regenerates its manifest and runs. No `-Dmaven.repo.local`, settings flag,
profile injection, extra test flag or argv rewriting is proposed. Required
MySQL8.4.11 tag and digest0744ee5e..., Ryuk0.12.0 and Alpine3.17 are unchanged.
No readiness replay, product job, image pull, registrar change, lifecycle action
or residual-fe41 namespace/LF operation occurred. All five application classes
remain NOT_EXECUTED by Support; counts UNKNOWN.
