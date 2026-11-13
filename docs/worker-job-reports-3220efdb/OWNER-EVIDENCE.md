# Bounded original-owner evidence needed for configuration attribution

The failure cause is UNKNOWN. Support must not read application source, Maven
cache contents or private raw logs directly. Root can obtain this small sanitized
export from existing MAIN a8f5343a-d7f8-49ec-a338-d7f76af2191e and its existing QA.
No new job, test, probe, manifest, Maven goal, environment change or default is
requested. Normal guarded Docker testing of new source remains separately
authorized and must not wait for this optional worker investigation.

1. Use the reviewed `owner-capture.py.txt` source inline in the SAME MAIN's native
   shell. It calls only existing authenticated `status` and `receive` for exact
   job b66bf8d2-a1a2-4892-98ef-133a6f7ee6c2. It creates a NEW private 0700 directory
   `.kandev/worker-job-b66bf8d2-3220efdb`, retains all raw streams as 0600 and emits
   only hashes, exits and fixed profile/known-key marker counts. Existing paths
   reject; partial/failed capture is retained without replay. Root hands over the
   exact reviewed source through its normal parent relationship; do not make an
   ordinary task read the Coordinator's private evidence directory.
2. Return its nonsecret receipt only. Keep all raw stdout/stderr private. The
   marker counts establish existing-log observations, not a Spring root cause.
   In particular, unknown profile names and every property value stay redacted.
3. From the unchanged selected source already owned by MAIN/QA, supply only the
   sanitized configuration structure for the five requested test classes and
   their inherited test-configuration chain: whether `@ActiveProfiles` selects
   the known literal `test`, `@TestPropertySource` locations/config-selection
   mechanisms, and relevant `@SpringBootTest` configuration/property-key names.
   No credentials, property values, arbitrary profile names or full source files.
4. Supply POM/Surefire/test-resource structural facts: public plugin versions;
   custom resource directories/include/exclude/filtering flags; whether test
   JVM settings set `spring.profiles.active`, `spring.config.name`,
   `spring.config.location`, `spring.config.additional-location` or imports.
   Values remain redacted except a confirmed nonsecret literal `test` or explicit
   absence. No effective-POM generation or cache/plugin execution is requested.
5. Report whether the successful normal route used additional profile/config
   inputs outside the selected closure, such as native Maven RC/settings,
   project `.mvn` files or known Spring/JVM environment names. Return presence,
   structural effect and nonsecret provenance only; no opaque values or private
   settings contents. The supplied manifest contains no selected project `.mvn`
   file; that is not proof that the normal route had none.

The selected `src/test/resources/application-test.properties` has exactly3562
bytes and SHA256 `04dd73d950198fd03bcb574cd960ce71af7ca7fd888d61418928ca7ab1581e26`.
Support verified its selected metadata only. Owner's assertion that both keys
are declared is accepted; no request to invent missing defaults is made.

The fresh guest never inherited native environment values. Its public source
does not inject a Spring profile or rewrite these properties. Copying a
profile-specific resource does not establish that the corresponding profile was
active; configuration precedence/activation must be established from the actual
test context. See the [Spring profile contract](https://docs.spring.io/spring-boot/reference/features/profiles.html).
This is an investigation boundary, not a diagnosis that `test` was inactive.

Once these facts are available, attribution can distinguish an application test
configuration dependency from a demonstrated guest/resource defect. Until then,
changing profiles/defaults/environment or calling the failure an application
defect would be unsupported. No Human test consent is missing.
