"""Protect dependency changes before importing anything installed by pip."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile


def runtime_directory():
    if sys.platform.startswith("linux"):
        runtime = Path("/run/user") / str(os.getuid())
        if runtime.is_dir():
            return runtime
    # On macOS and Windows the temporary directory is normally user-specific.
    name = f"orloj-{os.getuid()}" if hasattr(os, "getuid") else "orloj"
    runtime = Path(tempfile.gettempdir()) / name
    runtime.mkdir(mode=0o700, exist_ok=True)
    if hasattr(os, "getuid") and runtime.stat().st_uid != os.getuid():
        raise OSError("Orloj runtime directory belongs to another user")
    return runtime


def guard(updating=False):
    """Hold a shared startup lock or an exclusive update lock until exit."""
    path = runtime_directory() / "orloj-update.lock"
    fd = os.open(path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
    # Never unlink the file. A replacement inode would allow overlapping locks.
    try:
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(fd, msvcrt.LK_NBLCK if updating else msvcrt.LK_NBRLCK, 1)
        else:
            import fcntl

            mode = fcntl.LOCK_EX if updating else fcntl.LOCK_SH
            fcntl.flock(fd, mode | fcntl.LOCK_NB)
    except (BlockingIOError, PermissionError):
        os.close(fd)
        message = (
            "Close Orloj or wait for the other update to finish before updating."
            if updating
            else "An Orloj update is in progress. Try again when it finishes."
        )
        raise SystemExit("Orloj: " + message)
    if updating and sys.platform.startswith("linux"):
        # A clock started before this upgrade only owns the Qt instance lock.
        lock = path.with_name("orloj-instance.lock")
        try:
            with lock.open("rb") as source:
                pid = int(source.readline(32))
            if pid > 0:
                os.kill(pid, 0)
                raise SystemExit("Orloj: Close the running clock before updating.")
        except (FileNotFoundError, ProcessLookupError, ValueError):
            pass
    return fd


def check_updates(verbose):
    import json

    python = ".venv/bin/python"
    if not os.access(python, os.X_OK):
        sys.exit("No Orloj environment yet. Run bash run.sh --update to install it.")
    pip = [python, "-m", "pip", "--disable-pip-version-check"]
    help_text = subprocess.check_output([*pip, "install", "--help"], text=True)
    preview = "--dry-run" in help_text and "--report" in help_text
    if preview:
        cmd = [
            *pip,
            "install",
            "--dry-run",
            "--upgrade",
            "pip",
            "-r",
            "requirements.txt",
        ]
    else:
        print(
            "Older pip: checking installed packages without version constraints.",
            file=sys.stderr,
        )
        cmd = [*pip, "list", "--outdated"]
    if not verbose:
        cmd.extend(["--quiet", "--report", "-"] if preview else ["--format=json"])
    # pip can exit successfully after skipping an unreachable index. Its
    # diagnostic log records those failures even when stderr is empty.
    with tempfile.TemporaryDirectory() as folder:
        log = Path(folder) / "pip.log"
        log.touch()
        result = subprocess.run(
            [*cmd, "--log", str(log)], text=True, capture_output=not verbose
        )
        with log.open(encoding="utf-8", errors="replace") as stream:
            skipped = any("could not fetch url" in line.lower() for line in stream)
    if result.returncode or skipped or "retrying" in (result.stderr or "").lower():
        hint = (
            "Check your package index connection."
            if verbose
            else "Run bash run.sh --check-updates -v for details."
        )
        sys.exit("Orloj: Update check incomplete. " + hint)
    if verbose:
        return
    try:
        data = json.loads(result.stdout)
        packages = [entry["metadata"] for entry in data["install"]] if preview else data
        targets = sorted(
            (item["name"], item["version" if preview else "latest_version"])
            for item in packages
        )
    except (ValueError, KeyError, TypeError):
        sys.exit("Orloj: Cannot read pip's update report. Try --check-updates -v.")
    if not targets:
        print("Up to date. No updates needed.")
        return
    print(
        "Updates available: "
        + ", ".join(f"{name} {version}" for name, version in targets)
    )
    print("Run bash run.sh --update to apply compatible updates.")


def main(args):
    import argparse

    parser = argparse.ArgumentParser(
        prog="bash run.sh",
        allow_abbrev=False,
        description="Start Orloj or manage its Python dependencies.",
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--window", action="store_true", help="start in a normal window")
    modes.add_argument(
        "--desktop", action="store_true", help="start in desktop ornament mode"
    )
    modes.add_argument(
        "--check-updates", action="store_true", help="check pip and Orloj dependencies"
    )
    modes.add_argument(
        "--update", action="store_true", help="update pip and Orloj dependencies"
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="show full pip output with --check-updates",
    )
    options = parser.parse_args(args)
    if options.check_updates:
        return check_updates(options.verbose)
    if options.verbose:
        parser.error("-v/--verbose requires --check-updates")
    if len(args) > 1:
        parser.error("choose only one launch or update option")
    launch(args)


def launch(args):
    updating = args == ["--update"]
    fd = guard(updating)
    python = ".venv/bin/python"

    def run(*cmd, **kwargs):
        # If the launcher dies during pip, its child must keep the lock.
        if os.name == "posix":
            kwargs["pass_fds"] = (fd,)
        return subprocess.run(cmd, **kwargs)

    def install(*args):
        run(
            python,
            "-m",
            "pip",
            "--disable-pip-version-check",
            "install",
            *args,
            check=True,
        )

    if not os.access(python, os.X_OK):
        if not updating:
            os.close(fd)
            fd = guard(True)
        run("python3", "-m", "venv", ".venv", check=True)
        if not updating:
            os.close(fd)
            fd = guard()

    if updating:
        install("--upgrade", "pip")
        install("--upgrade", "-r", "requirements.txt")
        run(python, "-m", "pip", "check", check=True)
        return

    platlib = run(
        python,
        "-c",
        'import sysconfig; print(sysconfig.get_path("platlib"))',
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    ).stdout.strip()
    qt = str(Path(platlib) / "PySide6/Qt/lib")
    old = os.environ.get("LD_LIBRARY_PATH")
    os.environ["LD_LIBRARY_PATH"] = qt + (os.pathsep + old if old else "")
    probe = """
import ephem, PySide6.QtWidgets, sys, importlib.metadata, astronomy
if importlib.metadata.version("astronomy-engine") != "2.1.19":
    sys.exit(1)
if sys.platform == "linux":
    import Xlib
"""
    if run(python, "-c", probe, stderr=subprocess.DEVNULL).returncode:
        os.close(fd)
        fd = guard(True)
        install("-r", "requirements.txt")
        os.close(fd)
        fd = guard()

    # Cover interpreter startup too. Direct entry takes its own shared lock.
    os.set_inheritable(fd, True)
    os.execv(python, [python, "orloj.py", *args])


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
    except OSError as exc:
        sys.exit(f"Orloj: {exc}")
