#!/usr/bin/env python3
"""Validate pull-request metadata that becomes Semantic Release input."""

from __future__ import annotations

import os
import re
import sys


TITLE_PATTERN = re.compile(
    r"^[a-z][a-z0-9-]*(\([a-z0-9][a-z0-9._/-]*\))?(!)?: .+"
)
CROSS_REPOSITORY_SHORTHAND = re.compile(
    r"(?<![\w/])([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)#([1-9][0-9]*)"
)
# Types the conventionalcommits release-notes preset renders; it hides every
# other type (chore, ci, build, docs, ...) unless the commit is breaking. Body
# references of a hidden, non-breaking commit never reach the release notes,
# so Dependabot's upstream changelog excerpts need no rewriting.
RELEASE_NOTE_TYPES = frozenset({"feat", "feature", "fix", "perf", "revert"})
TITLE_TYPE = re.compile(r"^([a-z][a-z0-9-]*)(?:\([^)]*\))?(!)?:")
BREAKING_FOOTER = re.compile(r"^BREAKING[ -]CHANGE:", re.MULTILINE)
CLOSING_LINE = re.compile(
    r"^[ \t]*(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?[ \t]+",
    re.IGNORECASE,
)


def reaches_release_notes(title: str, body: str) -> bool:
    """Return whether the squash commit's body can appear in release notes."""

    match = TITLE_TYPE.match(title)
    if match is None:
        return True
    return (
        match.group(1) in RELEASE_NOTE_TYPES
        or match.group(2) == "!"
        or BREAKING_FOOTER.search(body) is not None
    )


def validation_errors(title: str, body: str) -> list[str]:
    """Return deterministic policy errors for a pull-request title and body."""

    errors: list[str] = []
    if not TITLE_PATTERN.fullmatch(title):
        errors.append(
            "PR title must use Conventional Commits style: "
            "type(scope)!: concise description"
        )

    for match in CROSS_REPOSITORY_SHORTHAND.finditer(title):
        errors.append(
            "PR title uses ambiguous cross-repository reference {}; use a full "
            "issue URL in the PR body instead".format(match.group(0))
        )

    if not reaches_release_notes(title, body):
        return errors

    for line_number, line in enumerate(body.splitlines(), start=1):
        closing_line = CLOSING_LINE.match(line) is not None
        for match in CROSS_REPOSITORY_SHORTHAND.finditer(line):
            if closing_line:
                continue
            reference = match.group(0)
            errors.append(
                "PR body line {} uses ambiguous nonclosing reference {}; "
                "use a full https://github.com/OWNER/REPOSITORY/issues/NUMBER "
                "URL instead".format(line_number, reference)
            )
    return errors


def main() -> int:
    errors = validation_errors(
        os.environ.get("PR_TITLE", ""),
        os.environ.get("PR_BODY", ""),
    )
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
