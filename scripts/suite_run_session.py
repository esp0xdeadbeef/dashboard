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


def _scratch_dir():
    """Disk-backed scratch for the sweep, or the caller's TMPDIR.

    The CPU hosts are not all disk-backed at /tmp: l-envil mounts a 4 GiB
    tmpfs there, and a CPM sweep writes tens of gigabytes of per-case CPM
    artifacts. Two cases running together filled it, jq started failing with
    "writing output failed: No space left on device" (exit 2, which the runner
    reports as "exited 2 without a PASS/FAIL line"), and the heavier cases then
    ran into the per-test timeout. Measured 2026-12-02 on 100.64.0.13: every
    case that had failed that way passed serially once TMPDIR was on disk.

    So the pane gets a scratch directory on the repository's own filesystem
    unless the caller already named one.
    """
    return os.environ.get("TMPDIR") or f"/var/tmp/suite-{NAME}"


def _forwarded_env():
    """The sweep knobs this dashboard was given, as `K=V` shell words.

    They used to stop at the dashboard process: the pane's shell got only
    NETWORK_REPO_DIRECT_TEST_OK, so a caller that asked for TEST_FAIL_FAST=0 to
    collect every failure still got the local fail-fast default (measured
    2026-12-02: 194 discovered, 46 cancelled after the first failure).
    """
    words = []
    for name in ("TEST_JOBS", "TEST_FAIL_FAST", "TEST_TIMEOUT_SECONDS"):
        value = os.environ.get(name)
        if value:
            words.append(f"{name}={shlex.quote(value)}")
    return (" ".join(words) + " ") if words else ""


def spawn_suite():
    session = renew_session(NAME)
    panes_from_list(
        session,
        [
            f"mkdir -p {shlex.quote(_scratch_dir())} && cd {REPO} && "
            f"TMPDIR={shlex.quote(_scratch_dir())} {_forwarded_env()}"
            f"NETWORK_REPO_DIRECT_TEST_OK=1 ./run-all-tests.sh; "
            f"printf '\\n=== suite exit=%s\\n' \"$?\""
        ],
        start_directory=REPO,
    )
