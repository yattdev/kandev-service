# Runner-contract escalation: actual Maven bytecode evidence

The original36-file runner contract and source-repair packet remains unchanged.
This addendum strengthens its static proof using four exact class files from
three Maven3.9.9 JARs in public appliance root6981712e..., itself bound through
base.qcow2b489... and OCI index3dcc.... Complete class bytes are supplied as
bounded base64 text alongside complete disassembly, byte counts and SHA256.
The original packet supplies guest initialization, launcher, settings, image
config, package locks, exclusion policy and the reviewed budget candidate.

The inspector reverified the12GiB public raw-image digest before extracting only
fixed Maven JAR paths. It checked their embedded3.9.9 version metadata. Host
`javap` inspected class files with only PATH/LANG/LC_ALL in its environment;
no opaque native Java/Maven options were inherited. Javap is a host JVM tool.
It did not initialize the inspected Maven classes, start a Maven resolver,
boot a guest VM, execute application code or access task/cache inputs.

The exact bytecode shows:

- RepositorySystem's static initializer constructs `user.home/.m2/repository`.
- DefaultMavenExecutionRequestPopulator chooses that repository when no explicit
  local repository path is supplied, then passes it to repository creation.
- SettingsXmlConfigurationProcessor constructs user settings under
  `user.home/.m2/settings.xml` and global settings under `maven.conf`.
- MavenCli explicitly recognizes `maven.repo.local`, project `.mvn/maven.config`,
  `.mvn/extensions.xml` and `maven.ext.class.path`.

Combined with the exact guest worker passwd home, synthesized environment,
actual launcher/global settings and actual task-cache mapper already delivered,
this establishes the public DEFAULT mapping without assuming native Temurin or
native settings were copied. It remains conditional on the owner/QA confirming
that their selected project configuration does not redirect those inputs.
No application profile, provider cache completeness or product JVM consumption
is inferred. No default is silently made into a general secret-scanning claim.

All four inspected classes have class-file version52.0. This is within Java21's
supported45..65 class-file range in the
[Java21 VM specification](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-4.html#jvms-4.1).
This proves format compatibility for these Maven classes, not general JNI,
vendor/libc/classifier or private-application compatibility.

## Request scope and retained runtime gate

This request explicitly permits complete contract and independently reviewed
UNINSTALLED source-repair delivery when a predicate is unsupported, while
reserving changed control/runner installation for Root's decision. Completion
of that source-only delivery does not mean installed runtime admission passed.
The earlier BLOCKED result correctly reported the missing installed sum guard;
that runtime fact is unchanged and does not authorize a job or installation.

The installed aa worker still enforces content<=1GiB and archive<=1GiB+64MiB
separately. The requested combined content+archive+control<=1GiB predicate is
UNSUPPORTED. Candidate1e2cd699... and the original19-case contract/candidate suite remain reviewed
and uninstalled; its preserving-operation proposal remains for Root to decide.
No new caller, task, permission, installer switch or executor is invented here.

No callable authenticated Kandev synthetic-job tool was found in this Support
context. An old public harness with a made-up owner and `valid=lambda:None`
was not substituted. Additional tests are offline bytecode/metadata checks;
actual sentinel filesystem mapping, unchanged selectors and Ryuk tests retain
their original source-only meaning. Original MAIN and distinct QA own frozen
selection/profile/cache qualification and any separately admitted manifest/run.

The existing canonical source/operator route remains thread01a1c739-a14c-7922-
a1b7-9d92ee9b579f. No native Kandev assignment or message relay is implied.
Worker6, caller/execution, image pins, quotas, source and existing resources
remain unchanged. No readiness replay, product job, registration, activation,
image pull or residual-fe41 namespace/LF operation occurred.
