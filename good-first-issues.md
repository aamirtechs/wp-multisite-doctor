# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Report the site with the most administrators in the summary

Title: Print the site with the most administrators

Description: Add one line to the text summary naming the site
with the most administrators (site, administrator count, user
count), so a network admin can act on the worst case without
reading every finding. When every site has at most one
administrator, the line is omitted.

Difficulty: Easy

Acceptance criteria: the line appears for the sample file
naming main with 7 administrators and 17 users; it is absent
for the clean file; JSON output is unchanged; a test checks
both cases.

## 2. Treat super admins as errors with a flag

Title: Add a --super-admin-error flag

Description: Super admins are warnings today, so a network
with an unreviewed super admin still passes --check. Add a
--super-admin-error flag that reports super-admin findings
as errors instead of warnings. The default stays warnings.

Difficulty: Easy

Acceptance criteria: with --super-admin-error the sample
report has 10 errors and 6 warnings instead of 9 errors and
7 warnings, and --check exits 1 on the warnings-only file;
without the flag the sample is unchanged; a test covers the
flag; README documents the flag.

## 3. Export the per-site table as CSV

Title: Write the per-site summary to a CSV file

Description: Add a --table-out flag that writes the per-site
summary table (site, users, admins, roles) to a CSV file, so
the numbers can go straight into a spreadsheet or a network
audit report. The text report is unchanged.

Difficulty: Easy

Acceptance criteria: with --table-out table.csv the file has
the header above and 5 rows for the sample file, and the main
row reads 17, 7, 5; a test checks the file contents.

## 4. Let teams audit one site at a time

Title: Add a --site flag to audit a single site

Description: On a large network the full report is long. Add
a --site flag that limits the audit to one site: only users
with a role on that site are audited, the per-site table has
one row, and the site level rules run for that site only.
Users with no role on the named site are left out entirely.

Difficulty: Easy

Acceptance criteria: with --site archive the sample report
has 1 user, 1 site, 1 finding (the site-no-admin error for
archive), and 0 warnings; with --site main the report has 17
users and the site-too-many-admins warning for main; a test
covers both cases; README documents the flag.
