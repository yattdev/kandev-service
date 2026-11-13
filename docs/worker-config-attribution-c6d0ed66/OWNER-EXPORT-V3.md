# Closed follow-up from existing owner evidence only

This refines the now-consumed V2 evidence. Do not repeat V2, capture, receive,
probe, preflight, manifest, run, tests or Maven. No private file/log access by
Support is requested. Same existing MAIN/QA interprets its own unchanged source
and existing private capture, then returns only the following categories.

## Two exception-association rows

One row for each known key, using its **first** unresolved-placeholder occurrence:

```json
{
  "key": "INATrace.agstack.email OR INATrace.auth.accessTokenCookieName",
  "class": "FreshInstallMigrationTest OR DatabaseUpgradeTest OR LegacyUniqueIndexMigrationTest OR FrenchLanguageMigrationTest OR UserAuthApiTest OR UNKNOWN",
  "process_kind": "CHILD_JVM OR SPRING_MANAGED_TEST OR UNKNOWN",
  "literal_test_marker_in_same_context": "YES OR NO OR UNKNOWN"
}
```

Do not infer context association from aggregate counts, nearby interleaved output
or an unassociated cached-context failure. Return UNKNOWN if it is not provable
from existing evidence. No exception text, timestamp/PID, path or profile value.
This field describes a log observation: NO must not be treated as proof that the
profile was inactive; absence of a correlated observation normally means UNKNOWN.

## Two child-selector rows

One row each for FreshInstallMigrationTest and DatabaseUpgradeTest:

```json
{
  "class": "FreshInstallMigrationTest OR DatabaseUpgradeTest",
  "selector_delivery": "JVM_D_BEFORE_MAIN OR BOOT_DOUBLE_DASH_ARGUMENT OR OTHER_OR_UNKNOWN",
  "active_profile_selector_is_literal_test": "YES OR NO_OR_UNKNOWN",
  "effective_locations_include_selected_application_test_resource": "YES OR NO OR UNKNOWN"
}
```

The last field can be established structurally only if the selector is effective
and the selected classpath root/profile sibling or explicit selected test file
is included. Do not disclose the actual location, argument values or other
profile names. If construction is dynamic or historical classpath is unknown,
return UNKNOWN rather than treating source presence as runtime consumption.

These four rows distinguish a child configuration-selection effect from the
Spring-managed contexts without a blanket log/settings/source dump. If unknown
from retained evidence, say so: the no-replay boundary then limits attribution.
