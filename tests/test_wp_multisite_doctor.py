"""Tests for wp-multisite-doctor."""

import csv
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import wp_multisite_doctor as wmd

EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "examples")

AS_OF = datetime(2026, 11, 18, tzinfo=timezone.utc)

HEADER = ("username,email,sites,super_admin,last_login,"
          "registered\n")


def write_file(content, suffix=".csv"):
    """Write content to a temp file and return its path."""
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=suffix, delete=False, encoding="utf-8")
    handle.write(content)
    handle.close()
    return handle.name


def row(username="alice", email="alice@example.com",
        sites="main:administrator", super_admin="no",
        last_login="2026-11-10", registered="2023-01-15"):
    """Build one CSV row with the standard columns."""
    return ",".join([username, email, sites, super_admin,
                     last_login, registered]) + "\n"


def parse(content, as_of=AS_OF):
    """Parse CSV content and return (users, findings)."""
    return wmd.parse_csv(write_file(content), as_of)


def audit(content, as_of=AS_OF, **kwargs):
    """Parse CSV content and audit it, returning all findings."""
    users, findings = parse(content, as_of)
    findings.extend(wmd.audit(users, as_of, **kwargs))
    return users, findings


def rules(findings):
    """Return the sorted rule names of a findings list."""
    return sorted(item.rule for item in findings)


def by_rule(findings, rule):
    """Return the findings with one rule name."""
    return [item for item in findings if item.rule == rule]


def run_cli(argv):
    """Run main with argv, capturing stdout, returning (code, text)."""
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = wmd.main(argv)
    return code, buffer.getvalue()


class TestDateParsing(unittest.TestCase):
    """Date string parsing."""

    def test_iso_date(self):
        self.assertEqual(wmd.parse_date("2026-11-18"),
                         date(2026, 11, 18))

    def test_slash_date(self):
        self.assertEqual(wmd.parse_date("2026/11/18"),
                         date(2026, 11, 18))

    def test_iso_datetime(self):
        self.assertEqual(wmd.parse_date("2026-11-18T09:30:00"),
                         date(2026, 11, 18))

    def test_empty_is_none(self):
        self.assertIsNone(wmd.parse_date(""))
        self.assertIsNone(wmd.parse_date(None))

    def test_bad_date_is_none(self):
        self.assertIsNone(wmd.parse_date("not-a-date"))
        self.assertIsNone(wmd.parse_date("2026-13-01"))


class TestBoolParsing(unittest.TestCase):
    """Yes/no flag parsing."""

    def test_true_values(self):
        for text in ("yes", "true", "1", "y", "YES", " True "):
            self.assertTrue(wmd.parse_bool(text))

    def test_false_values(self):
        for text in ("no", "false", "0", "n", "NO"):
            self.assertFalse(wmd.parse_bool(text))

    def test_empty_and_invalid_are_none(self):
        self.assertIsNone(wmd.parse_bool(""))
        self.assertIsNone(wmd.parse_bool("maybe"))
        self.assertIsNone(wmd.parse_bool(None))


class TestSiteParsing(unittest.TestCase):
    """Sites cell parsing."""

    def test_two_pairs(self):
        pairs, bad = wmd.parse_sites(
            "main:administrator;shop:editor")
        self.assertEqual(pairs, [("main", "administrator"),
                                 ("shop", "editor")])
        self.assertEqual(bad, [])

    def test_empty_cell(self):
        self.assertEqual(wmd.parse_sites(""), ([], []))
        self.assertEqual(wmd.parse_sites(None), ([], []))

    def test_role_is_lowercased(self):
        pairs, _bad = wmd.parse_sites("main:Administrator")
        self.assertEqual(pairs, [("main", "administrator")])

    def test_bad_entries_reported(self):
        pairs, bad = wmd.parse_sites("main:editor;nosuchpair;shop:")
        self.assertEqual(pairs, [("main", "editor")])
        self.assertEqual(bad, ["nosuchpair", "shop:"])

    def test_spaces_around_pairs(self):
        pairs, bad = wmd.parse_sites(" main:editor ; shop:author ")
        self.assertEqual(pairs, [("main", "editor"),
                                 ("shop", "author")])
        self.assertEqual(bad, [])


class TestHeaderAndParsing(unittest.TestCase):
    """CSV header handling and row parsing."""

    def test_missing_username_column_errors(self):
        with self.assertRaises(ValueError) as caught:
            parse("email,sites\nx@y.z,main:editor\n")
        self.assertIn("no username column", str(caught.exception))

    def test_empty_file_errors(self):
        with self.assertRaises(ValueError):
            parse("")

    def test_bom_header_handled(self):
        users, findings = parse("\ufeff" + HEADER + row())
        self.assertEqual(len(users), 1)
        self.assertEqual(findings, [])

    def test_extra_columns_ignored(self):
        content = ("username,email,sites,super_admin,last_login,"
                   "registered,notes\n"
                   + row().rstrip("\n") + ",hello\n")
        users, findings = parse(content)
        self.assertEqual(len(users), 1)
        self.assertEqual(findings, [])

    def test_column_aliases(self):
        content = ("user_login,user_email,site_roles,"
                   "is_super_admin,last_login_date,user_registered\n"
                   "alice,alice@example.com,main:editor,no,"
                   "2026-11-10,2023-01-15\n")
        users, findings = parse(content)
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["sites"], [("main", "editor")])
        self.assertEqual(findings, [])

    def test_missing_optional_columns_skipped(self):
        users, findings = parse("username\n" + "alice\n")
        self.assertEqual(len(users), 1)
        self.assertEqual(users[0]["sites"], [])
        self.assertEqual(findings, [])

    def test_malformed_row_skipped(self):
        users, findings = parse(HEADER + row() + "BADROW,111\n")
        self.assertEqual(len(users), 1)
        self.assertEqual(rules(findings), ["malformed-row"])

    def test_empty_username_skipped(self):
        content = HEADER + row() + row(username="")
        users, findings = parse(content)
        self.assertEqual(len(users), 1)
        self.assertEqual(rules(findings), ["empty-username"])

    def test_blank_lines_skipped(self):
        users, findings = parse(HEADER + "\n" + row() + "\n")
        self.assertEqual(len(users), 1)
        self.assertEqual(findings, [])


class TestBadData(unittest.TestCase):
    """Bad data findings."""

    def test_invalid_email(self):
        _users, findings = parse(HEADER
                                 + row(email="bad-email"))
        self.assertEqual(rules(findings), ["invalid-email"])

    def test_empty_email_is_fine(self):
        _users, findings = parse(HEADER + row(email=""))
        self.assertEqual(findings, [])

    def test_invalid_role(self):
        _users, findings = parse(HEADER
                                 + row(sites="main:boss"))
        self.assertEqual(rules(findings), ["invalid-role"])

    def test_invalid_site_entry(self):
        _users, findings = parse(HEADER
                                 + row(sites="maineditor"))
        self.assertEqual(rules(findings), ["invalid-site-entry"])

    def test_invalid_last_login_date(self):
        _users, findings = parse(HEADER
                                 + row(last_login="not-a-date"))
        self.assertEqual(rules(findings), ["invalid-date"])

    def test_invalid_registered_date(self):
        _users, findings = parse(HEADER
                                 + row(registered="32/13/2024"))
        self.assertEqual(rules(findings), ["invalid-date"])

    def test_invalid_super_admin_flag(self):
        _users, findings = parse(HEADER
                                 + row(super_admin="maybe"))
        self.assertEqual(rules(findings), ["invalid-flag"])

    def test_duplicate_username(self):
        _users, findings = parse(HEADER + row()
                                 + row(email="other@example.com"))
        self.assertEqual(rules(findings), ["duplicate-username"])

    def test_duplicate_username_case_insensitive(self):
        _users, findings = parse(HEADER + row() + row(
            username="Alice", email="other@example.com"))
        self.assertEqual(rules(findings), ["duplicate-username"])

    def test_duplicate_email(self):
        content = HEADER + row() + row(username="bob")
        _users, findings = parse(content)
        self.assertEqual(rules(findings), ["duplicate-email"])

    def test_duplicate_email_case_insensitive(self):
        content = HEADER + row() + row(
            username="bob", email="ALICE@example.com")
        _users, findings = parse(content)
        self.assertEqual(rules(findings), ["duplicate-email"])

    def test_duplicate_site_in_one_user(self):
        _users, findings = parse(
            HEADER + row(sites="main:editor;main:author"))
        self.assertEqual(rules(findings), ["duplicate-site"])

    def test_bad_row_still_audited_on_other_fields(self):
        _users, findings = parse(
            HEADER + row(email="bad-email", sites="main:boss"))
        self.assertEqual(rules(findings),
                         ["invalid-email", "invalid-role"])


class TestUserRules(unittest.TestCase):
    """User level audit rules."""

    def test_clean_user_has_no_findings(self):
        _users, findings = audit(HEADER + row())
        self.assertEqual(findings, [])

    def test_no_role_error(self):
        _users, findings = audit(HEADER + row(sites=""))
        self.assertEqual(rules(findings), ["no-role"])

    def test_super_admin_with_no_role_is_not_no_role(self):
        _users, findings = audit(HEADER + row(
            sites="", super_admin="yes"))
        self.assertEqual(rules(findings), ["super-admin"])

    def test_super_admin_warning(self):
        _users, findings = audit(HEADER + row(super_admin="yes"))
        self.assertEqual(rules(findings), ["super-admin"])

    def test_different_roles_warning(self):
        content = HEADER + row(
            username="admin", email="admin@example.com",
            sites="main:administrator;shop:administrator")
        content += row(sites="main:editor;shop:author")
        _users, findings = audit(content)
        self.assertEqual(rules(findings), ["different-roles"])

    def test_same_role_everywhere_is_fine(self):
        content = HEADER + row(
            username="admin", email="admin@example.com",
            sites="main:administrator;shop:administrator")
        content += row(sites="main:editor;shop:editor")
        _users, findings = audit(content)
        self.assertEqual(findings, [])

    def test_never_logged_in_warning(self):
        _users, findings = audit(HEADER + row(last_login=""))
        self.assertEqual(rules(findings), ["never-logged-in"])

    def test_stale_login_warning(self):
        _users, findings = audit(HEADER + row(
            last_login="2025-01-05"))
        self.assertEqual(rules(findings), ["stale-login"])
        self.assertIn("682.0 days", findings[0].message)

    def test_login_exactly_at_stale_limit_passes(self):
        _users, findings = audit(HEADER + row(
            last_login="2026-05-22"), stale_days=180)
        self.assertEqual(findings, [])

    def test_login_one_day_past_stale_limit_fails(self):
        _users, findings = audit(HEADER + row(
            last_login="2026-05-21"), stale_days=180)
        self.assertEqual(rules(findings), ["stale-login"])

    def test_stale_days_flag_changes_result(self):
        _users, findings = audit(HEADER + row(
            last_login="2025-01-05"), stale_days=2000)
        self.assertEqual(findings, [])

    def test_future_login_warning(self):
        _users, findings = audit(HEADER + row(
            last_login="2026-12-01"))
        self.assertEqual(rules(findings), ["future-login"])

    def test_future_registered_warning(self):
        _users, findings = audit(HEADER + row(
            registered="2027-01-01"))
        self.assertEqual(rules(findings), ["future-registered"])

    def test_invalid_role_leaves_user_with_no_role(self):
        _users, findings = audit(HEADER + row(sites="main:boss"))
        self.assertEqual(rules(findings),
                         ["invalid-role", "no-role"])


class TestSiteRules(unittest.TestCase):
    """Per-site audit rules."""

    def test_site_with_no_admin_error(self):
        _users, findings = audit(
            HEADER + row(sites="archive:editor"))
        self.assertEqual(rules(findings), ["site-no-admin"])

    def test_site_with_one_admin_is_fine(self):
        _users, findings = audit(
            HEADER + row(sites="main:administrator"))
        self.assertEqual(findings, [])

    def test_site_too_many_admins_warning(self):
        content = HEADER
        for name in ("a", "b", "c", "d"):
            content += row(username=name,
                           email="%s@example.com" % name)
        _users, findings = audit(content)
        self.assertEqual(rules(findings), ["site-too-many-admins"])
        self.assertIn("4 administrators", findings[0].message)

    def test_site_exactly_at_max_admins_passes(self):
        content = HEADER
        for name in ("a", "b", "c"):
            content += row(username=name,
                           email="%s@example.com" % name)
        _users, findings = audit(content)
        self.assertEqual(findings, [])

    def test_max_admins_flag_changes_result(self):
        content = HEADER
        for name in ("a", "b", "c", "d"):
            content += row(username=name,
                           email="%s@example.com" % name)
        _users, findings = audit(content, max_admins=10)
        self.assertEqual(findings, [])

    def test_super_admin_does_not_count_as_site_admin(self):
        _users, findings = audit(
            HEADER + row(sites="main:editor", super_admin="yes"))
        self.assertEqual(rules(findings),
                         ["site-no-admin", "super-admin"])


class TestSummaryAndTables(unittest.TestCase):
    """Summary counts and per-site and per-role tables."""

    def test_sample_summary(self):
        path = os.path.join(EXAMPLES, "multisite-users.csv")
        users, findings = wmd.parse_csv(path, AS_OF)
        findings.extend(wmd.audit(users, AS_OF))
        summary = wmd.summarize(users, findings)
        self.assertEqual(summary["users"], 23)
        self.assertEqual(summary["sites"], 5)
        self.assertEqual(summary["findings"], 16)
        self.assertEqual(summary["errors"], 9)
        self.assertEqual(summary["warnings"], 7)
        self.assertEqual(summary["super_admins"], 1)
        self.assertEqual(summary["no_role"], 2)
        self.assertEqual(summary["never_logged_in"], 1)
        self.assertEqual(summary["duplicate_emails"], 1)

    def test_sample_per_site_table(self):
        path = os.path.join(EXAMPLES, "multisite-users.csv")
        users, findings = wmd.parse_csv(path, AS_OF)
        findings.extend(wmd.audit(users, AS_OF))
        summary = wmd.summarize(users, findings)
        table = {entry["site"]: entry
                 for entry in summary["per_site"]}
        self.assertEqual(table["main"]["users"], 17)
        self.assertEqual(table["main"]["admins"], 7)
        self.assertEqual(table["shop"]["admins"], 5)
        self.assertEqual(table["archive"]["admins"], 0)
        self.assertEqual(table["blog"]["users"], 3)

    def test_sample_per_role_table(self):
        path = os.path.join(EXAMPLES, "multisite-users.csv")
        users, findings = wmd.parse_csv(path, AS_OF)
        findings.extend(wmd.audit(users, AS_OF))
        summary = wmd.summarize(users, findings)
        table = {entry["role"]: entry
                 for entry in summary["per_role"]}
        self.assertEqual(table["administrator"]["assignments"], 15)
        self.assertEqual(table["administrator"]["users"], 8)
        self.assertEqual(table["editor"]["assignments"], 8)
        self.assertEqual(table["subscriber"]["users"], 4)

    def test_clean_summary(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        users, findings = wmd.parse_csv(path, AS_OF)
        findings.extend(wmd.audit(users, AS_OF))
        summary = wmd.summarize(users, findings)
        self.assertEqual(summary["findings"], 0)
        self.assertEqual(summary["users"], 3)
        self.assertEqual(summary["sites"], 2)


class TestOutput(unittest.TestCase):
    """Text and JSON output, --check, --strict, --out."""

    def test_text_output_sample(self):
        path = os.path.join(EXAMPLES, "multisite-users.csv")
        code, text = run_cli([path, "--as-of", "2026-11-18"])
        self.assertEqual(code, 0)
        self.assertIn("Users: 23, sites: 5, findings: 16, "
                      "errors: 9, warnings: 7", text)
        self.assertIn("Super admins: 1, accounts with no role: 2, "
                      "never logged in: 1, duplicate emails: 1",
                      text)
        self.assertIn("main             17      7      5", text)

    def test_json_output(self):
        path = os.path.join(EXAMPLES, "multisite-users.csv")
        code, text = run_cli([path, "--as-of", "2026-11-18",
                              "--json"])
        self.assertEqual(code, 0)
        report = json.loads(text)
        self.assertEqual(report["users"], 23)
        self.assertEqual(len(report["findings"]), 16)
        self.assertEqual(report["errors"], 9)
        self.assertEqual(len(report["per_site"]), 5)
        self.assertEqual(len(report["per_role"]), 5)
        first = report["findings"][0]
        self.assertEqual(set(first), {"subject", "rule",
                                      "severity", "message"})

    def test_clean_text_output(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, text = run_cli([path, "--as-of", "2026-11-18"])
        self.assertEqual(code, 0)
        self.assertIn("All network accounts clean.", text)
        self.assertIn("Users: 3, sites: 2, findings: 0, "
                      "errors: 0, warnings: 0", text)

    def test_check_exits_1_on_error(self):
        path = os.path.join(EXAMPLES, "multisite-users.csv")
        code, _text = run_cli([path, "--as-of", "2026-11-18",
                               "--check"])
        self.assertEqual(code, 1)

    def test_check_exits_0_on_clean(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, _text = run_cli([path, "--as-of", "2026-11-18",
                               "--check"])
        self.assertEqual(code, 0)

    def test_warnings_only_passes_check_fails_strict(self):
        path = os.path.join(EXAMPLES, "warnings-only.csv")
        code, text = run_cli([path, "--as-of", "2026-11-18",
                              "--check"])
        self.assertEqual(code, 0)
        self.assertIn("errors: 0, warnings: 2", text)
        code, _text = run_cli([path, "--as-of", "2026-11-18",
                               "--check", "--strict"])
        self.assertEqual(code, 1)

    def test_stale_days_flag_drops_stale_finding(self):
        path = os.path.join(EXAMPLES, "multisite-users.csv")
        code, text = run_cli([path, "--as-of", "2026-11-18",
                              "--stale-days", "2000", "--check"])
        self.assertEqual(code, 1)
        self.assertIn("findings: 15, errors: 9, warnings: 6", text)

    def test_max_admins_flag_drops_admin_warnings(self):
        path = os.path.join(EXAMPLES, "multisite-users.csv")
        code, text = run_cli([path, "--as-of", "2026-11-18",
                              "--max-admins", "10", "--check"])
        self.assertEqual(code, 1)
        self.assertIn("findings: 14, errors: 9, warnings: 5", text)

    def test_out_writes_file(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        out = write_file("", suffix=".txt")
        code, text = run_cli([path, "--as-of", "2026-11-18",
                              "--out", out])
        self.assertEqual(code, 0)
        self.assertEqual(text, "")
        with open(out, encoding="utf-8") as handle:
            self.assertIn("All network accounts clean.",
                          handle.read())

    def test_table_out_preserves_report(self):
        path = os.path.join(EXAMPLES, "multisite-users.csv")
        args = [path, "--as-of", "2026-11-18"]
        expected = run_cli(args)
        with tempfile.TemporaryDirectory() as directory:
            table = os.path.join(directory, "sites.csv")
            self.assertEqual(run_cli(args + ["--table-out", table]),
                             expected)
            with open(table, newline="", encoding="utf-8") as handle:
                rows = list(csv.reader(handle))
        self.assertEqual(rows[0], ["site", "users", "admins", "roles"])
        self.assertEqual(len(rows[1:]), 5)
        self.assertIn(["main", "17", "7", "5"], rows[1:])

    def test_table_out_does_not_overwrite_input_or_report(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "input.csv")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(HEADER)
            report = os.path.join(directory, "report.json")
            for table in (path, report):
                code, _ = run_cli([path, "--json", "--out", report,
                                   "--table-out", table])
                self.assertEqual(code, 2)
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), HEADER)
            self.assertFalse(os.path.exists(report))

    def test_missing_file_exits_2(self):
        code, _text = run_cli(["no-such-file.csv"])
        self.assertEqual(code, 2)

    def test_bad_as_of_exits_2(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, _text = run_cli([path, "--as-of", "not-a-date"])
        self.assertEqual(code, 2)

    def test_negative_stale_days_exits_2(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, _text = run_cli([path, "--stale-days", "-1"])
        self.assertEqual(code, 2)

    def test_negative_max_admins_exits_2(self):
        path = os.path.join(EXAMPLES, "clean.csv")
        code, _text = run_cli([path, "--max-admins", "-1"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
