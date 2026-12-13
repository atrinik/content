"""Regression tests for pull-request metadata release policy."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".github" / "scripts" / "check_pr_metadata.py"
SPEC = importlib.util.spec_from_file_location("check_pr_metadata", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
POLICY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(POLICY)


class PullRequestMetadataTests(unittest.TestCase):
    def test_accepts_full_url_for_nonclosing_cross_repository_link(self) -> None:
        body = "Part of https://github.com/atrinik/atrinik/issues/357"
        self.assertEqual([], POLICY.validation_errors("fix: keep links honest", body))

    def test_rejects_v3_release_reference_regression(self) -> None:
        for prefix in ("Part of", "Refs", "Related:"):
            with self.subTest(prefix=prefix):
                errors = POLICY.validation_errors(
                    "fix: keep links honest",
                    "{} atrinik/atrinik#357".format(prefix),
                )
                self.assertEqual(1, len(errors))
                self.assertIn("ambiguous nonclosing reference", errors[0])

    def test_allows_explicit_closing_shorthand_and_local_references(self) -> None:
        body = "Closes atrinik/content#191, atrinik/atrinik#357\nRefs #191"
        self.assertEqual([], POLICY.validation_errors("fix: keep links honest", body))

    def test_allows_shorthand_in_hidden_type_body(self) -> None:
        body = 'in <a href="https://redirect.github.com/actions/setup-node/pull/1627">actions/setup-node#1627</a>'
        for title in (
            'chore(deps): Bump the "monthly" group with 2 updates across multiple ecosystems',
            "ci: move to Node 26",
            "build(deps): bump sha2",
        ):
            with self.subTest(title=title):
                self.assertEqual([], POLICY.validation_errors(title, body))

    def test_rejects_shorthand_when_hidden_commit_reaches_notes(self) -> None:
        ref = "Part of atrinik/atrinik#357"
        for title, body in (
            ("chore!: drop the old format", ref),
            ("chore(deps)!: drop the old format", ref),
            ("chore(a): x(b)!: y", ref),
            ("chore: drop the old format", ref + "\n\nBREAKING CHANGE: gone"),
            ("chore: drop the old format", ref + "\n\nBREAKING-CHANGE: gone"),
            ("chore: drop the old format", ref + "\n* breaking change: gone"),
            ("chore: drop the old format", ref + "\r\nRelease-As: 2.0.0"),
        ):
            with self.subTest(title=title, body=body):
                errors = POLICY.validation_errors(title, body)
                self.assertEqual(1, len(errors))
                self.assertIn("ambiguous nonclosing reference", errors[0])

    def test_rejects_shorthand_for_every_rendered_type(self) -> None:
        for kind in ("feat", "feature", "fix", "perf", "revert"):
            with self.subTest(kind=kind):
                errors = POLICY.validation_errors(
                    "{}: keep links honest".format(kind), "Refs atrinik/atrinik#357"
                )
                self.assertEqual(1, len(errors))

    def test_dependabot_breaking_heading_without_colon_stays_hidden(self) -> None:
        body = "<h3>BREAKING CHANGES</h3>\n<li>see actions/setup-node#1627</li>"
        self.assertEqual(
            [], POLICY.validation_errors("chore(deps): bump the monthly group", body)
        )

    def test_title_shorthand_is_rejected_for_hidden_types(self) -> None:
        errors = POLICY.validation_errors("chore: follow atrinik/atrinik#357", "")
        self.assertEqual(1, len(errors))
        self.assertIn("PR title uses ambiguous", errors[0])

    def test_rejects_nonconventional_title(self) -> None:
        errors = POLICY.validation_errors("Keep links honest", "")
        self.assertEqual(1, len(errors))
        self.assertIn("Conventional Commits", errors[0])

    def test_rejects_cross_repository_shorthand_in_squash_subject(self) -> None:
        errors = POLICY.validation_errors("fix: follow atrinik/atrinik#357", "")
        self.assertEqual(1, len(errors))
        self.assertIn("PR title uses ambiguous", errors[0])

    def test_workflow_uses_trusted_policy_and_aggregate_runs_tests(self) -> None:
        policy_workflow = (ROOT / ".github" / "workflows" / "pr-title.yml").read_text(
            encoding="utf-8"
        )
        check_workflow = (ROOT / ".github" / "workflows" / "check.yml").read_text(
            encoding="utf-8"
        )
        aggregate = (ROOT / "tools" / "validate.py").read_text(encoding="utf-8")
        self.assertIn("github.event.repository.default_branch", policy_workflow)
        self.assertIn("persist-credentials: false", policy_workflow)
        self.assertIn("lfs: false", policy_workflow)
        self.assertNotIn("lfs: true", policy_workflow)
        self.assertIn("PR_BODY", policy_workflow)
        self.assertIn(".github/scripts/check_pr_metadata.py", policy_workflow)
        self.assertIn("python3 tools/validate.py", check_workflow)
        self.assertIn("tools.tests.test_pr_metadata", aggregate)


if __name__ == "__main__":
    unittest.main()
