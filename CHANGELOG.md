# Changelog

## 1.0.0 - 2026-11-26

Initial release.

* WordPress multisite users audit over a network users
  CSV export: network accounts with no role on any site,
  users who are super admin, sites with no administrator,
  sites with too many administrators, users who never
  logged in, users with different roles on different
  sites, and duplicate emails across the network.
* Data quality checks: duplicate usernames, emails, and
  site entries, malformed rows, empty usernames, invalid
  emails, invalid roles, invalid site entries, invalid
  dates, and invalid super admin flags.
* Per-site summary table (users, administrators, distinct
  roles) and per-role summary table (assignments,
  distinct users), plus network totals for super admins,
  role-less accounts, never logged in users, and duplicate
  emails.
* A super admin counts as network level privilege, not as
  an administrator of any site; an account whose only role
  is invalid also counts as having no role. Dates use
  plain calendar days, so a last login exactly stale-days
  old passes.
* Defensive date parsing (ISO dates, slash dates, ISO
  datetimes) and sites cell parsing (semicolon separated
  site:role pairs); a bad row is reported as a finding
  and never crashes the run. UTF-8 BOM headers and extra
  columns handled.
* Findings carry a user (or site, or network), a rule
  name, a severity (error or warning), and a message;
  errors and warnings are counted in the summary.
* Text and --json output, --out file output, --stale-days,
  --max-admins, and --as-of thresholds, and a --check CI
  gate that exits 1 on errors (and on warnings with
  --strict).
* Zero dependencies, Python 3.9 or newer.
