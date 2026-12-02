#!/usr/bin/env python3
"""Run the repository suite in one pane, with its exit status recorded.

Unlike a CI watcher this pane runs the suite itself, so the exit status is
available in the pane (`=== suite exit=<n>`) without depending on gh.
"""

import os
import shlex

REPO = os.environ.get("SUITE_REPO", os.path.expanduser("~/github/network-labs"))
# Several repositories are swept at once while one dashboard drives them, so the
# session name must not be a constant: renewing "suite" for the second repo
# killed the first repo's pane (and with it the ssh that was running its sweep)
# -- measured 2026-12-02 on the CPM and realization-schema runs.
NAME = os.environ.get("SUITE_SESSION", "suite")


def _forwarded_env():
    """The sweep knobs this dashboard was given, as `K=V` shell words.

    They used to stop at the dashboard process: the pane's shell got only
    NETWORK_REPO_DIRECT_TEST_OK, so a caller that asked for TEST_FAIL_FAST=0 to
    collect every failure still got the local fail-fast default (measured
    2026-12-02: 194 discovered, 46 cancelled after the first failure).
    """
    words = []
    for name in ("TEST_JOBS", "TEST_FAIL_FAST", "TEST_TIMEOUT_SECONDS", "TMPDIR"):
        value = os.environ.get(name)
        if value:
            words.append(f"{name}={shlex.quote(value)}")
    return (" ".join(words) + " ") if words else ""


def spawn_suite():
    session = renew_session(NAME)
    panes_from_list(
        session,
        [
            f"cd {REPO} && "
            f"{_forwarded_env()}NETWORK_REPO_DIRECT_TEST_OK=1 ./run-all-tests.sh; "
            f"printf '\\n=== suite exit=%s\\n' \"$?\""
        ],
        start_directory=REPO,
    )
