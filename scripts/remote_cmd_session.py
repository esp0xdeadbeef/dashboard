#!/usr/bin/env python3
"""Run one command on the dashboard's target and print its output.

Why this exists instead of typing into a pane by hand: a long test or build
outlives the caller's attention, and the pane is the only place its status is
recorded. This session file starts the command detached, follows its log in the
pane, waits for a completion marker, and prints the last screens of the log so
the caller reads the *result* rather than whatever happened to be on screen.

The command must be a shell command line; it runs with `CWD` as its working
directory. Its stdout and stderr both go to `LOG` on the target.

Environment:
    REMOTE_CMD      shell command to run (required)
    REMOTE_CWD      directory to run it in (default ~/github)
    REMOTE_LOG      log file on the target (default /var/tmp/dashboard-cmd.log)
    REMOTE_TIMEOUT  seconds to wait for the command's marker (default 7200)

The default log is /var/tmp and NOT /tmp: on the CPU hosts /tmp may be a tmpfs
small enough that a test sweep fills it, and the log is then the only evidence a
failed run would have produced.

Usage (remote target, unattended):

    REMOTE_CMD='./tests/run-one.sh tests/FS-370-HDS-010-SDS-010-SMS-120.sh' \\
    tmux-dashboard --target 100.64.0.16 scripts \\
        --session-file scripts/remote_cmd_session.py

The session name is `cmd` (the suffix of `spawn_cmd`): the runner binds the pane
by that name afterwards, so it must not be made configurable.
"""

import os
import shlex

CMD = os.environ["REMOTE_CMD"]
CWD = os.environ.get("REMOTE_CWD", os.path.expanduser("~/github"))
LOG = os.environ.get("REMOTE_LOG", "/var/tmp/dashboard-cmd.log")
TIMEOUT = int(os.environ.get("REMOTE_TIMEOUT", "7200"))

NAME = "cmd"
# The marker must be a line of its own and no longer than the message we look
# for: `_message_in_output` treats "message plus other text" as the echo of the
# command that was typed, and an exact line as the program's output. A marker
# like `CMDEXIT=0` therefore has to be waited for by its exact text, and its
# value varies -- so print a fixed line and keep the status beside it.
MARKER = "===REMOTE_CMD_DONE==="


def spawn_cmd():
    session = renew_session(NAME, start_directory=CWD)
    pane = compat.active_pane(session)

    # Truncate the log before the run: a stale `CMDEXIT=0` from the previous run
    # would make the wait below return immediately, and the caller would read the
    # previous run's verdict as this one's. `: >` is the portable truncation, and
    # it runs in the same shell line as the command so nothing can interleave.
    inner = (
        f": > {shlex.quote(LOG)}; "
        f"cd {shlex.quote(CWD)} && {{ {CMD} ; }} "
        f">> {shlex.quote(LOG)} 2>&1; "
        f"printf 'REMOTE_CMD_EXIT=%s\\n{MARKER}\\n' \"$?\" >> {shlex.quote(LOG)}"
    )
    compat.send_keys(
        pane,
        "nohup bash -c '" + inner.replace("'", "'\\''") + "' >/dev/null 2>&1 &",
    )
    compat.send_keys(pane, "C-m")

    # Follow the log in the pane. `tail -n +1` prints the lines written before the
    # follower started, so a command that finished before this line ran is still
    # shown; `-f` keeps the pane alive until the marker appears.
    compat.send_keys(pane, f"tail -n +1 -f {shlex.quote(LOG)}")
    compat.send_keys(pane, "C-m")

    if not wait_untill_msg(pane, MARKER, timeout=TIMEOUT):
        print(f"remote_cmd: no {MARKER} within {TIMEOUT}s; the log is {LOG}")
    # Stop the follower, then read the log through the pane so the printed
    # evidence is the pane's own, not a second connection's transcript.
    compat.send_keys(pane, "C-c")
    at_end(pane, time_out=0.5)
    print("=== remote_cmd log (last screen) ===")
    print("".join(pane_capture(pane, size=60)))
    compat.send_keys(
        pane,
        f"printf '=== result ===\\n'; tail -n 4 {shlex.quote(LOG)}",
    )
    compat.send_keys(pane, "C-m")
    at_end(pane, time_out=0.5)
    print("".join(pane_capture(pane, size=10)))
