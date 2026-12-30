# wp-multisite-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/wp-multisite-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/wp-multisite-doctor/issues)

A zero-dependency Python CLI that audits a WordPress
multisite users CSV export for the account problems that
pile up on a network: network accounts with no role on
any site, users who are super admin, sites with no
administrator, sites with too many administrators, users
who never logged in, users with different roles on
different sites, duplicate emails across the network, and
bad data such as malformed rows, invalid emails, invalid
roles, and bad dates. It also prints a per-site table and
a per-role table, so a network admin can see at a glance
where the admins sit and which roles are actually in use.

A multisite network account is only an identity record
until it is added to a site with a role. Guides advise
auditing roles regularly because temporary administrators
remain administrators and old accounts stay active, and
user permission problems are among the most common
multisite issues. User Role Editor manages roles live
inside WordPress and WP-CLI can list users, but no free
offline CLI audits an exported multisite users file for
role-less accounts, admin sprawl, and sites with no
admin.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install wp-multisite-doctor
```

Or run it straight from the source checkout:

```bash
python3 wp_multisite_doctor.py examples/multisite-users.csv --as-of 2026-11-18
```

## Input format

A CSV export with a header row, one row per network user.
Columns used: `username` (or `user_login`, `user`,
`login`), `email`, `sites`, `super_admin`, `last_login`,
and `registered`. Extra columns are ignored, so a full
users export works as-is. A UTF-8 BOM header is handled.
Only `username` is required; the other columns are
optional, and the checks that need a missing column are
skipped.

`email` also accepts `user_email`; `sites` also accepts
`site_roles`, `sites_and_roles`, or `roles`; `super_admin`
also accepts `is_super_admin`, `superadmin`, or
`is_superadmin`; `last_login` also accepts
`last_login_date`, `last_seen`, or `last_active`;
`registered` also accepts `registered_date`,
`user_registered`, `created`, or `created_date`.

The `sites` cell holds semicolon separated site:role
pairs, for example `main:administrator;shop:editor`. The
`super_admin` cell takes `yes`, `true`, `1`, or `y` for
yes, and `no`, `false`, `0`, or `n` for no. Dates accept
`2026-11-18`, `2026/11/18`, and ISO datetimes. Known
roles are administrator, editor, author, contributor,
subscriber, shop_manager, and customer.

```csv
username,email,sites,super_admin,last_login,registered
alice,alice@example.com,main:administrator;shop:administrator,no,2026-11-10,2023-01-15
bob,bob@example.com,main:editor;shop:author,no,2026-10-01,2022-05-20
carol,carol@example.com,main:administrator,yes,2026-11-15,2021-03-01
dave,dave@example.com,,no,2026-09-01,2024-02-10
```

## What it checks

Errors, the ones that mean an account or a site is broken
or unsafe:

* `no-role`: a network account with no valid role on any
  site, and not a super admin, so it can use nothing on
  the network. An account whose only role is invalid
  counts here too, since it effectively has no role.
* `duplicate-email`: an email already used by another
  network account, so the two rows may be the same
  person. Matching ignores case.
* `duplicate-username`: a username that appears more
  than once in the network. Matching ignores case.
* `site-no-admin`: a site with users but no
  administrator, so nobody can manage it.
* `malformed-row`: a row with the wrong number of
  fields. The row is skipped and reported, never a
  crash.
* `empty-username`: a row with no username. The row is
  skipped and reported.
* `invalid-email`: an email that is not a readable email
  address.
* `invalid-role`: a role that is not a known WordPress
  role.
* `invalid-site-entry`: a site entry that is not a
  site:role pair (use `main:administrator`).
* `duplicate-site`: the same site listed twice for one
  user, so one of the roles may be stale.
* `invalid-date`: a last login or registered date that
  matches no known form (use `2026-11-18`).
* `invalid-flag`: a super_admin value that is not yes or
  no.

Warnings, patterns worth investigating:

* `super-admin`: a user who is a super admin with full
  control over the whole network, review whether that
  access is still needed.
* `different-roles`: a user with different roles on
  different sites, so the lowest role may be the
  intended one.
* `never-logged-in`: a user who has never logged in, so
  the account may be unused.
* `stale-login`: a last login older than `--stale-days`
  (default 180), counted in plain calendar days.
* `future-login`: a last login after `--as-of` (default
  now), so the date may be wrong.
* `future-registered`: a registered date after `--as-of`,
  so the date may be wrong.
* `site-too-many-admins`: a site with more administrators
  than `--max-admins` (default 3), so admin access should
  be trimmed.

The summary reports users, sites, findings, errors,
warnings, super admins, accounts with no role, users who
never logged in, and duplicate emails, with a per-site
table (users, administrators, distinct roles) and a
per-role table (assignments, distinct users).

## Usage

```bash
python3 wp_multisite_doctor.py examples/multisite-users.csv --as-of 2026-11-18
```

Captured output:

```
ERROR [duplicate-email] uma: email alice@example.com is already used by another network account, so the two rows may be the same person
ERROR [malformed-row] row 19: row has 3 fields but the header has 6, so the row was skipped
ERROR [empty-username] row 20: row has no username, so the row was skipped
ERROR [invalid-email] sybil: email 'bad-email' is not a readable email address
ERROR [invalid-role] ted: role 'boss' on site main is not a known WordPress role
ERROR [invalid-date] niaj: last_login 'not-a-date' is not a readable date (use 2026-11-18)
WARNING [different-roles] bob: user has different roles on different sites (author, editor), so the lowest role may be the intended one
WARNING [super-admin] carol: user is a super admin with full control over the whole network, review whether that access is still needed
ERROR [no-role] dave: network account has no role on any site, so it can use nothing on the network
WARNING [never-logged-in] erin: user has never logged in, so the account may be unused
WARNING [stale-login] grace: last login was 2025-01-05, 682.0 days ago, longer than the 180 day stale limit
WARNING [different-roles] ivan: user has different roles on different sites (administrator, editor), so the lowest role may be the intended one
ERROR [no-role] ted: network account has no role on any site, so it can use nothing on the network
ERROR [site-no-admin] archive: site has 1 users but no administrator, so nobody can manage it
WARNING [site-too-many-admins] main: site has 7 administrators, above the limit of 3, so admin access should be trimmed
WARNING [site-too-many-admins] shop: site has 5 administrators, above the limit of 3, so admin access should be trimmed

Users: 23, sites: 5, findings: 16, errors: 9, warnings: 7
Super admins: 1, accounts with no role: 2, never logged in: 1, duplicate emails: 1

Per-site summary:
site          users admins  roles
archive           1      0      1
blog              3      2      2
forum             2      1      2
main             17      7      5
shop              7      5      3

Per-role summary:
role          assignments  users
administrator          15      8
author                  2      2
contributor             1      1
editor                  8      8
subscriber              4      4
```

The sample has 25 rows; the malformed row 19 and the
row with no username are skipped, so 23 users are
audited across 5 sites. The headline cases are main with
7 administrators against a limit of 3, shop with 5, the
archive site with an editor and no administrator, dave
with no role on any site, ted whose only role is the
invalid `boss`, uma sharing alice's email, carol as the
one super admin, grace whose last login was 682.0 days
ago, and erin who never logged in.

Use it as a CI gate: `--check` exits 1 when any error is
found, and 0 otherwise. On the sample above it exits 1:

```bash
python3 wp_multisite_doctor.py examples/multisite-users.csv --as-of 2026-11-18 --check
```

On `examples/clean.csv`, three clean users, it exits 0:

```
Users: 3, sites: 2, findings: 0, errors: 0, warnings: 0
Super admins: 0, accounts with no role: 0, never logged in: 0, duplicate emails: 0

Per-site summary:
site          users admins  roles
main              3      1      2
shop              2      1      2

Per-role summary:
role          assignments  users
administrator           2      1
editor                  3      2

All network accounts clean.
```

With `--strict`, `--check` also fails on warnings.
`examples/warnings-only.csv` has one super admin and one
stale login, so it passes `--check` (exit 0) and fails
`--check --strict` (exit 1). With a longer stale limit
the stale login drops out of the sample report:

```bash
python3 wp_multisite_doctor.py examples/multisite-users.csv --as-of 2026-11-18 --stale-days 2000 --check
```

That run still exits 1 on the sample's errors, but the
`stale-login` warning for grace is gone, leaving 15
findings, 9 errors, and 6 warnings. With a higher admin
limit the admin sprawl drops out instead:

```bash
python3 wp_multisite_doctor.py examples/multisite-users.csv --as-of 2026-11-18 --max-admins 10 --check
```

That run leaves 14 findings, 9 errors, and 5 warnings,
with both `site-too-many-admins` warnings gone.

`--json` emits the summary, the per-site and per-role
tables, and the findings as JSON, and `--out` writes the
report to a file.

Use `--table-out sites.csv` to also save the per-site table
(`site,users,admins,roles`) without changing the report:

```bash
python3 wp_multisite_doctor.py examples/multisite-users.csv --as-of 2026-11-18 --table-out sites.csv
```

## Options

| Flag | Meaning |
| --- | --- |
| `--stale-days` | A last login older than this many days is flagged as stale (default: 180) |
| `--max-admins` | A site with more administrators than this is flagged (default: 3) |
| `--as-of` | Date to compare logins against, for example 2026-11-18 (default: now) |
| `--json` | Emit JSON instead of text |
| `--check` | Exit 1 if any error is found |
| `--strict` | With --check, also exit 1 on warnings |
| `--out` | Write the report to a file |
| `--table-out` | Also save the per-site table to a separate CSV file |

## Edge cases

* A row with too many or too few fields is a malformed-row
  error and is skipped; the rest of the file is still
  audited.
* A row with no username is an empty-username error and
  is skipped.
* A bad email, role, or date is an error, and the row is
  still audited on the fields that did parse, so one bad
  value never hides the other problems on the row.
* An account whose only role is invalid ends up with no
  valid role, so it also gets the no-role error. In the
  sample, ted is the example: invalid role `boss`, plus
  no-role.
* A super admin counts as a network level privilege, not
  as an administrator of any site, so a site with only a
  super admin editor still gets the site-no-admin error.
* A last login exactly stale-days old passes; one day
  older is stale. Dates use plain calendar days.
* An empty last login means never logged in, not stale.
  An empty email is allowed, since a network account can
  exist without one in an export.
* Duplicate emails and usernames match ignoring case, so
  `Alice` and `alice` are the same account.
* A blank line in the file is skipped silently.
* `--as-of` makes runs reproducible: without it, the
  stale-login and future date checks compare against the
  current time.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

74 tests, all passing: date and flag parsing, sites cell
parsing, header aliases and BOM handling, extra columns,
malformed rows, empty usernames, invalid emails, roles,
site entries, dates, and flags, duplicate usernames,
emails, and sites, no-role, super-admin, different
roles, never logged in, stale logins and boundaries,
future logins and registrations, site-no-admin and
too-many-admins and boundaries, summary counts,
per-site and per-role tables, text and JSON output, and
`--check` and `--strict` exit codes. The same 74 tests
pass under pytest.

## License

MIT. See [LICENSE](LICENSE).
