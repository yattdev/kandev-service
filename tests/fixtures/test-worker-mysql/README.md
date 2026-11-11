# Public MySQL and Ryuk qualification fixture

This standalone fixture contains no product source, dependency cache, stored
credentials or test reports. It pins JUnit 5.11.3, Testcontainers 1.20.4,
Surefire 3.5.2 and MySQL Connector/J 8.0.33. MySQL credentials are generated
inside each disposable test runtime.

Its two tests exercise real MySQL 8.0.41 SQL, authentication, mapped ports,
AlwaysPull and explicit lifecycle cleanup; and an abruptly halted child JVM
whose exact container, network and volume must be removed by Ryuk 0.11.0.
Testcontainers 1.20.4 also requires its unchanged default `alpine:3.17` startup
check image. Preserve those defaults, assertions and Ryuk.

Copy these sources into the assigned task root for operator qualification.
Prepare dependencies only in that task's cache, using a trusted Maven/JDK
provisioner without a host Docker socket or global/private cache. Dependency
preparation requires approved public repository access; it is **not a test
pass**:

```sh
cache="$PWD/.kandev-test-worker/maven-repository"
mvn -B --no-transfer-progress -Dmaven.repo.local="$cache" dependency:go-offline
mvn -B --no-transfer-progress -Dmaven.repo.local="$cache" dependency:get -Dartifact=org.apache.maven.surefire:surefire-junit-platform:3.5.2 -Dtransitive=true
mvn -B --no-transfer-progress -Dmaven.repo.local="$cache" dependency:get -Dartifact=org.junit.platform:junit-platform-launcher:1.10.3 -Dtransitive=true
mvn -B --no-transfer-progress -Dmaven.repo.local="$cache" dependency:get -Dartifact=org.junit.platform:junit-platform-engine:1.10.3 -Dtransitive=true
mvn -B --no-transfer-progress -Dmaven.repo.local="$cache" dependency:get -Dartifact=org.junit.platform:junit-platform-commons:1.10.3 -Dtransitive=true
```

Surefire uses a separate provider dependency realm: `dependency:go-offline`
alone omitted that provider, and project JUnit 1.11.3 dependency mediation did
not populate the provider's 1.10.3 realm. Instantiate Surefire once in the
trusted public provisioner, which has no Docker engine/socket, to resolve any
remaining dynamic dependencies. That staging run must fail and must never be
reported as qualification. Remove only its generated `target` directory before
sealing the fixture source/cache.

Supply reviewed, hash-bound MySQL/Ryuk/Alpine assets to the isolated worker.
Keep its NIC absent. The source snapshot hash includes the task-owned Maven
cache; the guest links it to its fixed `/home/worker/.m2/repository`. A preloaded
asset Maven cache and this task-owned cache cannot be combined.

The actual command in the disposable worker remains unchanged:

```sh
mvn -B --no-transfer-progress test
```

Acceptance requires `Tests run: 2, Failures: 0, Errors: 0, Skipped: 0`, the
`RYUK_CRASH_CLEANUP_PASS exact_container_network_volume` marker, verified
containment and exact outer-resource cleanup. This public fixture does not
qualify any private product candidate or authenticate a native Kandev caller.
