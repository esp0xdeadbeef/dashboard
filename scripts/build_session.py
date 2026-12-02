#!/usr/bin/env python3
"""Start a long nix build in a pane and return immediately.

A build can outlive any caller, so the command runs detached under `setsid`
with its output on a log file, and the pane is free at once. The caller blocks
with `wait_pane_idle` on the *pane* only if it wants to; the exit status is
recovered from the log's BUILDEXIT marker, which is why the build must be
started through this file rather than typed into a pane.

Environment:
    BUILD_CMD   shell command to run (required)
    BUILD_CWD   checkout to run it in (default ~/github/nixos)
    BUILD_LOG   log file on this host (default /var/tmp/dashboard-build.log)

The default log is /var/tmp and NOT /tmp: this host's /tmp is a tmpfs that a
build can fill, and the log is the only evidence a failed build produces.
"""

import os

CMD = os.environ["BUILD_CMD"]
LOG = os.environ.get("BUILD_LOG", "/var/tmp/dashboard-build.log")
CWD = os.environ.get("BUILD_CWD", os.path.expanduser("~/github/nixos"))


def spawn_build():
    session = renew_session("build", start_directory=CWD)
    pane = compat.active_pane(session)

    inner = (
        "cd " + CWD + " && { " + CMD + " ; } >" + LOG + " 2>&1; "
        "printf 'BUILDEXIT=%s\\n' $? >> " + LOG
    )
    compat.send_keys(
        pane, "nohup bash -c '" + inner.replace("'", "'\\''") + "' >/dev/null 2>&1 &")
    compat.send_keys(pane, "C-m")
    print("build started; log on target: " + LOG)
