# Same four rows; existing owned evidence only

This refines the prior OWNER-EXPORT-V3.md without requesting its repeat if already
provided. No new capture/receive/probe/preflight/manifest/job/Maven/tests, values,
paths, full logs/settings/effective POM or arbitrary profile names are requested.
Return UNKNOWN where existing evidence cannot support an association. This is
source-owned interpretation by SAME original MAIN/QA, not Support private access.

Two rows, one for the first unresolved occurrence of each already known key:

```json
{
  "key": "INATrace.agstack.email OR INATrace.auth.accessTokenCookieName",
  "class": "FreshInstallMigrationTest OR DatabaseUpgradeTest OR LegacyUniqueIndexMigrationTest OR FrenchLanguageMigrationTest OR UserAuthApiTest OR UNKNOWN",
  "process_kind": "CHILD_JVM OR SPRING_MANAGED_TEST OR UNKNOWN",
  "correlated_boot_test_profile_startup_observation": "YES OR NO OR UNKNOWN"
}
```

YES requires an actual startup observation correlated with that same JVM/context,
not a V2 regex hit, echoed configuration or nearby/interleaved output. NO is only
a qualified contrary observation; absence of a correlated line means UNKNOWN.
A banner alone still does not prove test-resource consumption. Attribute the
first actual failure, rather than an unassociated cached-context error.

Two rows, one each for FreshInstallMigrationTest and DatabaseUpgradeTest:

```json
{
  "class": "FreshInstallMigrationTest OR DatabaseUpgradeTest",
  "selector_delivery": "JVM_D_BEFORE_MAIN OR BOOT_DOUBLE_DASH_ARGUMENT OR OTHER_OR_UNKNOWN",
  "active_profile_selector_is_literal_test": "YES OR NO_OR_UNKNOWN",
  "effective_locations_include_selected_application_test_resource": "YES OR NO OR UNKNOWN"
}
```

The last field covers the effective selected location PLUS applicable imports,
additional locations and historical classpath. A location that excludes the file
is insufficient for NO when another contributor might import it. Source names
alone are not effective binding; dynamic/unobserved coverage means UNKNOWN.
No new broad inventory is requested to fill an unknown field.

## Optional reporting candidate: not an acceptance requirement

banner-parser-candidate.py.txt is an inert pure-function proposal. Root may first
verify its reviewed hash and synthetic receipt. Only the existing owner may
supply its already-owned captured byte strings to project(stdout, stderr), then
return that function's closed JSON. No source/default/profile change, additional
broker request, file write or application execution is involved. Support does
not read those strings. The existing V2 private-read/hash/mode/custody guards must
remain the access boundary; this pure parser adds no file-reader or authority.
No standalone executable or installed acceptance argv is certified. It is safe to
omit this optional recount: it cannot fill missing historical context facts.
