#!/usr/bin/env python3
"""NOVA autopilot: run roadmap tasks with OpenCode and merge them without manual steps.

For each task: fresh git worktree -> agent -> deterministic gates -> tests and
conformance -> review by other models -> CI -> merge. No step asks a human.
--ci checks (local machine) merges through a pull request. --ci dispatch (GitHub
Actions) runs tests.yml on the branch, then fast-forwards main to the tested commit.
A green run is evidence, not proof that the code has no errors.

On GitHub Actions, each task's agent and test commands run under a separate,
unprivileged OS identity so they cannot read the runner process environment through
same-UID process inspection. This is a defense-in-depth boundary, not a container or VM: local runs still
execute as the invoking user. CI task identities do not inherit the runner's process
environment, but this does not provide complete filesystem, network, or resource
isolation; OpenCode permissions remain an additional, separate restriction.

    python tools/autopilot.py            # run until every task is done or blocked
    python tools/autopilot.py --dry-run  # show tasks and models, change nothing
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

AGENT_MESSAGE = "Read the file .autopilot-task.md in this folder and do exactly what it says."
REVIEW_MESSAGE = "Read the file .autopilot-review.md in this folder and do exactly what it says."
PROBE_TASK = ("Create a file named probe.txt in this folder containing the single word ready. "
              "Do not change anything else.\n")
SCRATCH = (".autopilot-task.md", ".autopilot-review.md", ".autopilot-diff.patch", ".autopilot-ref/", ".autopilot-home/", ".autopilot-tmp/")
FORBIDDEN = (".github/*", "spec/*", "docs/spec/*", "tools/autopilot*", "tests/test_autopilot.py")
# Only explicitly free API endpoints are eligible. Codex CLI models use the
# existing ChatGPT-plan auth file and do not use metered API keys.
PREFERRED = ("openrouter/cohere/north-mini-code:free",)
SECRET_NAME = re.compile(r"(_API_KEY|_TOKEN)$")
MODEL_API_KEYS = (
    "OPENROUTER_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY",
    "GOOGLE_GENERATIVE_AI_API_KEY", "DEEPSEEK_API_KEY",
    "MISTRAL_API_KEY", "OPENCODE_API_KEY", "OPENAI_API_KEY",
)
QUOTA = re.compile(r"rate.?limit|quota|\b429\b|too many requests|usage limit|"
                   r"insufficient (balance|credit)|resource.?exhausted", re.I)
STATUS = re.compile(r"^STATUS:\s*(complete|partial)\s*$", re.M)


def final_status(text):
    """Return the record status only when the final line is exactly a status line."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    if not lines:
        return None
    match = re.fullmatch(r"STATUS: (complete|partial)", lines[-1])
    return match.group(1) if match else None
VERDICT = re.compile(r"^\W*VERDICT:\s*(APPROVE|REJECT)\b(.*)$", re.M)
ANSI = re.compile(r"\x1b\[[0-9;]*m")
PROVIDER_ERROR = re.compile(r'\berror\.error="([^"\n]{1,200})')
TEST_LINE = r"^[[:space:]]*(async )?def test_|^[[:space:]]*test\("
SKIP_LINE = r"skipTest|unittest\.skip|\.skip\("
ASSERT_LINE = r"assert|self\.fail"
CODE_PREFIXES = ("src/", "web/", "tools/", "native/", "kernel/", "bootstrap/", "targets/", "implementations/", "hardware/", "templates/", "examples/")
MAX_AUTOPILOT_TASKS = 256
MAX_TASK_ID_LENGTH = 64
TASK_ID_PATTERN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]{0,62}[A-Za-z0-9])?\Z")
WINDOWS_RESERVED_TASK_ID_PATTERN = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?\Z", re.IGNORECASE)
MAX_TASK_REGISTRY_BYTES = 16 * 1024 * 1024
MAX_TASK_REGISTRY_TOKENS = 500_000
MAX_TASK_PATHS = 4096
MAX_TASK_DEPENDENCIES = 8192
MAX_TASK_REFS = 64
MAX_REF_PATH_LENGTH = 1024
MAX_REF_FILE_BYTES = 2 * 1024 * 1024
SHARED_DOCS = ("README.md", "FINDINGS.md", "docs/ROADMAP-PROGRESS.md", "docs/roadmap.md", "docs/ROADMAP-UNIVERSAL.md", "docs/ROADMAP-UNIVERSAL.ar.md")
NOTHING = "no files changed"
CONFLICT = "rebase conflict with main; start again from the new main"
MOVED = "main moved while CI ran"
AUTHOR_TIMEOUT, REVIEW_TIMEOUT = 1800, 600  # seconds; a hung model must not hold a worker
MODEL_PROBE_TIMEOUT = 120  # seconds; startup must not spend five hours waiting on providers
MODEL_PROBE_MAX_ROUNDS = 2  # one initial check and one transient-failure retry
NO_REVIEWER = "no independent reviewer is available; nothing is merged without one"

# Authoring agents can edit/read files, but cannot execute arbitrary commands.
# Provider credentials are present for model requests; denying Bash prevents
# repository-controlled prompts from launching subprocesses to read or exfiltrate them.
AUTHOR_PERMISSION = {"permission": {
    "edit": "allow", "external_directory": "deny", "webfetch": "deny", "bash": "deny"}}
REVIEW_PERMISSION = {"permission": {
    "edit": "deny", "bash": "deny", "external_directory": "deny", "webfetch": "deny"}}


def run(cmd, cwd, env=None, timeout=3600, input_text=None):
    """Run a command and return (exit code, output). A timeout kills the process tree."""
    options = {} if os.name == "nt" else {"start_new_session": True}
    proc = subprocess.Popen(cmd, cwd=str(cwd), env=env,
                            stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            encoding="utf-8", errors="replace", **options)
    try:
        out, _ = proc.communicate(input=input_text, timeout=timeout)
        return proc.returncode, out
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (PermissionError, ProcessLookupError):
                proc.kill()
        try:
            out, _ = proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:  # a process we may not kill still holds the pipe
            proc.stdout.close()
            out = ""
        return 124, out + "\n[autopilot] timed out"


def procfs_isolation_probe():
    """Return a Python program that checks cross-UID /proc environment access."""
    return (
        "import os\n"
        "pid = int(os.environ['PROBE_PARENT_PID'])\n"
        "try:\n"
        "    with open(f'/proc/{pid}/environ', 'rb') as stream:\n"
        "        stream.read(1)\n"
        "except (PermissionError, FileNotFoundError):\n"
        "    print('runner process environment is not readable')\n"
        "else:\n"
        "    raise SystemExit('isolated user can read runner process environment')\n"
    )


def kill_user_processes(user):
    """Stop everything a task identity left behind; only root can signal another user."""
    sudo, pkill = shutil.which("sudo"), shutil.which("pkill")
    if sudo and pkill and user.startswith("nova"):  # never a shared account
        subprocess.run([sudo, "-n", pkill, "-KILL", "-u", user], capture_output=True, timeout=60)


def run_as_user(cmd, cwd, env, user, timeout=3600):
    """Run untrusted code as a distinct OS user on GitHub-hosted Linux runners.

    Secrets travel to the target process over stdin, never through sudo's environment
    or argv. The sudo process itself therefore has no access to the parent credentials.
    """
    if os.name == "nt" or os.environ.get("GITHUB_ACTIONS") != "true":
        return run(cmd, cwd, env, timeout)
    sudo = shutil.which("sudo")
    if not sudo or not user:
        raise RuntimeError("CI untrusted-process isolation is unavailable; refusing to run")

    launcher = (
        "import json, os, sys\n"
        "payload = json.load(sys.stdin)\n"
        "os.environ.clear()\n"
        "os.environ.update(payload['env'])\n"
        "os.chdir(payload['cwd'])\n"
        "os.execvpe(payload['cmd'][0], payload['cmd'], os.environ)\n"
    )
    payload = json.dumps({
        "cmd": [str(part) for part in cmd],
        "cwd": str(Path(cwd).resolve()),
        "env": env or {},
    }, ensure_ascii=False)
    # Never place model or GitHub credentials in the sudo process environment.
    sudo_env = {"PATH": os.environ.get("PATH", os.defpath), "LANG": "C.UTF-8"}
    # The limit is enforced as the task user: the runner cannot kill that user's
    # processes, so a hung model once held a run for an hour past its timeout.
    try:
        return run(
            [sudo, "-n", "-u", user, "--", "timeout", "--kill-after=10", str(int(timeout)),
             sys.executable, "-c", launcher],
            Path(cwd).parent,
            env=sudo_env,
            timeout=timeout + 60,
            input_text=payload,
        )
    finally:
        kill_user_processes(user)


def git(cwd, *args, check=True):
    """Run git. Return stdout, or (exit code, stdout) when check is False."""
    done = subprocess.run(["git", "-c", f"core.hooksPath={os.devnull}", *args],
                          cwd=str(cwd), capture_output=True,
                          encoding="utf-8", errors="replace", timeout=900)
    if not check:
        return done.returncode, done.stdout.strip()
    if done.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout.strip()


def fork_point(worktree):
    return git(worktree, "merge-base", "HEAD", "origin/main")


def count_lines(worktree, pattern, revision=None):
    args = ["grep", "-hE", pattern, revision] if revision else ["grep", "--cached", "-hE", pattern]
    code, out = git(worktree, *args, "--", "tests", check=False)
    return len(out.splitlines()) if code == 0 else 0


def secret_values():
    values = []
    for name, value in os.environ.items():
        if SECRET_NAME.search(name) and len(value) >= 8:
            values.append(value)
        elif name == "CODEX_AUTH_JSON" and value:
            values.append(value)
            try:
                document = json.loads(value)
            except (TypeError, ValueError):
                continue
            pending = [document]
            while pending:
                current = pending.pop()
                if isinstance(current, dict):
                    pending.extend(current.values())
                elif isinstance(current, list):
                    pending.extend(current)
                elif isinstance(current, str) and len(current) >= 8:
                    values.append(current)
    return list(dict.fromkeys(values))


def redact(text):
    for value in secret_values():
        text = text.replace(value, "***")
    return text


def codex_config(home, worktree):
    """Restrict Codex tools to the task worktree and keep its credential home private."""
    home, worktree = Path(home).resolve(), Path(worktree).resolve()
    quote = lambda value: json.dumps(str(value), ensure_ascii=True)
    return "\n".join((
        'default_permissions = "nova_autopilot"',
        "",
        "[shell_environment_policy]",
        "ignore_default_excludes = false",
        'exclude = ["CODEX_HOME", "CODEX_AUTH_JSON"]',
        "set = { HOME = " + quote(worktree / ".autopilot-home")
        + ", TMPDIR = " + quote(worktree / ".autopilot-tmp") + " }",
        "",
        "[permissions.nova_autopilot.filesystem]",
        '":minimal" = "read"',
        quote(worktree) + ' = "write"',
        quote(home) + ' = "deny"',
        "",
        "[permissions.nova_autopilot.network]",
        "enabled = false",
        "",
    ))


def write_codex_home(home, worktree, auth_json):
    """Write Codex config/auth without following attacker-controlled symlinks."""
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise RuntimeError("safe Codex credential storage requires POSIX no-follow file APIs")
    try:
        auth = json.loads(auth_json)
    except (TypeError, ValueError, RecursionError):
        raise RuntimeError("CODEX_AUTH_JSON must contain a valid JSON object") from None
    if not isinstance(auth, dict):
        raise RuntimeError("CODEX_AUTH_JSON must contain a JSON object")

    home, worktree = Path(home), Path(worktree)
    if home.is_symlink():
        raise RuntimeError("refusing a symlinked Codex credential home")
    for name in (".autopilot-home", ".autopilot-tmp"):
        path = worktree / name
        if path.is_symlink():
            raise RuntimeError(f"refusing a symlinked Codex scratch directory: {name}")
        path.mkdir(mode=0o700, exist_ok=True)

    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        home_fd = os.open(home, directory_flags)
    except OSError:
        raise RuntimeError("refusing an unsafe Codex credential home") from None
    try:
        try:
            os.mkdir(".codex", mode=0o700, dir_fd=home_fd)
        except FileExistsError:
            pass
        try:
            codex_fd = os.open(".codex", directory_flags, dir_fd=home_fd)
        except OSError:
            raise RuntimeError("refusing a symlinked or non-directory Codex home") from None
        try:
            os.fchmod(codex_fd, 0o700)
            files = {
                "config.toml": codex_config(home, worktree),
                "auth.json": auth_json,
            }
            for name, content in files.items():
                flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW
                try:
                    fd = os.open(name, flags, 0o600, dir_fd=codex_fd)
                except OSError:
                    raise RuntimeError(f"refusing an unsafe Codex credential file: {name}") from None
                with os.fdopen(fd, "w", encoding="utf-8") as stream:
                    os.fchmod(stream.fileno(), 0o600)
                    stream.write(content)
        finally:
            os.close(codex_fd)
    finally:
        os.close(home_fd)


PERMANENT = re.compile(r"not found for account|model.{0,30}not found|does not exist|"
                       r"unknown model|invalid api key|unauthorized|\b401\b|\b404\b", re.I)


def permanent_failure(reason):
    """An error that waiting will not fix (wrong model name, bad key)."""
    return bool(PERMANENT.search(reason or ""))


KEY_CHECKS = (
    ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1/auth/key", "Authorization"),
    ("GROQ_API_KEY", "https://api.groq.com/openai/v1/models", "Authorization"),
    ("MISTRAL_API_KEY", "https://api.mistral.ai/v1/models", "Authorization"),
    ("OPENCODE_API_KEY", "https://opencode.ai/zen/v1/models", "Authorization"),
    ("GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta/models", "x-goog-api-key"),
)


def key_report(environ=None, opener=None):
    """One line per provider: key present? does the provider accept it? Never prints a key."""
    import urllib.error
    import urllib.request
    environ = os.environ if environ is None else environ
    opener = opener or (lambda request: urllib.request.urlopen(request, timeout=20).status)
    lines = []
    for name, url, header in KEY_CHECKS:
        key = environ.get(name)
        if not key:
            lines.append(f"{name}: MISSING in this run (secret not passed to the workflow)")
            continue
        value = f"Bearer {key}" if header == "Authorization" else key
        try:
            status = opener(urllib.request.Request(url, headers={header: value, "User-Agent": "nova-autopilot"}))
            lines.append(f"{name}: present, provider answered {status}")
        except urllib.error.HTTPError as error:
            lines.append(f"{name}: present, provider answered {error.code}")
        except Exception as error:  # network trouble must not stop the run
            lines.append(f"{name}: present, check failed ({type(error).__name__})")
    return lines


def tail(text, lines=4):
    """The provider's error if there is one, else the last lines; safe for a public log."""
    clean = redact(ANSI.sub("", text))
    errors = PROVIDER_ERROR.findall(clean)
    if errors:
        return errors[-1]
    kept = [line.strip()[:200] for line in clean.splitlines() if line.strip()]
    return " | ".join(kept[-lines:]) or "no output"


def staged(worktree, base):
    """(status, path) for every staged difference from base."""
    fields = git(worktree, "diff", "--cached", "--name-status", "--no-renames", "-z", base).split("\0")
    return list(zip(fields[::2], fields[1::2]))


def violation(status, path, task):
    """Why this changed file may not be merged for this task, or None."""
    allowed = [*task["owns"], f"docs/changes/{task['id']}.md"]
    if any(fnmatch.fnmatchcase(path, pattern) for pattern in FORBIDDEN):
        return f"forbidden path: {path}"
    # Security invariants take precedence over the generic task-scope diagnostic.
    # A pre-existing conformance fixture is immutable even when it is also out of scope.
    if status != "A" and path.startswith("conformance/"):
        return f"existing conformance file changed: {path}"
    if status == "D" and path.startswith("tests/"):
        return f"test file deleted: {path}"
    if not any(fnmatch.fnmatchcase(path, pattern) for pattern in allowed):
        return f"outside this task's files: {path}"
    return None


def restore(worktree, base, paths):
    if paths:
        git(worktree, "restore", f"--source={base}", "--staged", "--worktree", "--",
            *[f":(literal){path}" for path in paths])


def discard_rejected(worktree, task):
    """Put rejected files back, so a later attempt does not inherit them."""
    base = fork_point(worktree)
    rows = staged(worktree, base)
    violating = [path for status, path in rows if violation(status, path, task)]
    # Policy violations: drop only the violating paths (keep salvageable in-scope work).
    # Non-policy rejection (checks/review): drop all staged changes so the next attempt starts clean.
    selected = violating if violating else [path for _, path in rows]
    if not selected:
        return
    by_path = {path: status for status, path in rows}
    added = [path for path in selected if by_path.get(path) == "A"]
    tracked = [path for path in selected if by_path.get(path) != "A"]
    if tracked:
        restore(worktree, base, tracked)
    if added:
        # New files have no base version to restore; unstage and remove them.
        git(worktree, "reset", "-q", "HEAD", "--", *[f":(literal){path}" for path in added], check=False)
        for path in added:
            full = Path(worktree) / path
            if full.exists() and full.is_file():
                full.unlink()


def gate_changes(worktree, task):
    """Stage everything and return the rule violations (empty list means accepted)."""
    worktree = Path(worktree)
    base = fork_point(worktree)
    git(worktree, "add", "-A")
    # Agents like to tick the shared ledger. The DOCS task owns it, so drop the edit.
    restore(worktree, base, [path for status, path in staged(worktree, base)
                             if path in SHARED_DOCS and violation(status, path, task)])
    rows = staged(worktree, base)
    if not rows:
        return [NOTHING]
    note = f"docs/changes/{task['id']}.md"
    problems = [p for p in (violation(status, path, task) for status, path in rows) if p]
    note_file = worktree / note
    text = note_file.read_text("utf-8", errors="replace") if note_file.is_file() else ""
    if final_status(text) is None:
        problems.append(f"{note} must end with final line 'STATUS: complete' or 'STATUS: partial'")
    before, after = count_lines(worktree, TEST_LINE, base), count_lines(worktree, TEST_LINE)
    if after < before:
        problems.append("the number of tests went down")
    elif after == before:
        code_changed = any(path.startswith(CODE_PREFIXES) for _, path in rows)
        code_task = any(p.startswith(CODE_PREFIXES) for p in task["owns"])
        if code_changed or code_task:  # a note alone is not progress on a code task
            problems.append("a new test is required to prove this change")
    if count_lines(worktree, ASSERT_LINE) < count_lines(worktree, ASSERT_LINE, base):
        problems.append("assertions were removed from tests")
    patch = git(worktree, "diff", "--cached", base)
    if any(value in patch for value in secret_values()):
        problems.append("a secret value appears in the change")
    if count_lines(worktree, SKIP_LINE) > count_lines(worktree, SKIP_LINE, base):
        problems.append("new skipped tests")
    return problems


def default_checks(ci="checks"):
    """With --ci dispatch the full matrix runs on GitHub before any merge, so the local
    gate only has to catch most mistakes cheaply: six workers share two CPU cores."""
    python = sys.executable
    conformance = [python, "-m", "nova.conformance", "conformance"]
    local = [[python, "-m", "unittest", "discover", "-s", "tests"], conformance]
    if ci == "dispatch":
        return local
    return [*local, [*conformance, "--backend", "python"], [*conformance, "--backend", "wasm"]]


def _make_shared_tree_read_only(root):
    """Make a staged toolchain traversable/readable, executable where required, and immutable."""
    root = Path(root)
    for current, directories, files in os.walk(root, topdown=False, followlinks=False):
        current_path = Path(current)
        for name in files:
            path = current_path / name
            if path.is_symlink():
                continue
            mode = stat.S_IMODE(path.stat().st_mode)
            path.chmod(0o555 if mode & 0o111 else 0o444)
        for name in directories:
            path = current_path / name
            if not path.is_symlink():
                path.chmod(0o755)
        current_path.chmod(0o755)


def stage_shared_rust_toolchain(runner_home, destination):
    """Copy only Rust executables and installed toolchains to a task-user-readable tree.

    The runner's HOME/.cargo and HOME/.rustup may be inaccessible to the dedicated
    task UIDs. Copying the executable shims and installed toolchains to a shared,
    read-only directory makes them usable without granting access to the host home.
    Cargo configuration, registry caches, credentials, downloads, and temporary
    rustup state are deliberately not copied.
    """
    runner_home = Path(runner_home).expanduser()
    cargo_home = Path(os.environ.get("CARGO_HOME") or runner_home / ".cargo").expanduser()
    cargo_candidates = [cargo_home / "bin" / "cargo", runner_home / ".cargo" / "bin" / "cargo"]
    discovered = shutil.which("cargo")
    if discovered:
        cargo_candidates.append(Path(discovered))
    cargo_source = next(
        (candidate for candidate in cargo_candidates
         if candidate.is_file() and os.access(candidate, os.X_OK)),
        None,
    )
    if cargo_source is None:
        raise RuntimeError("Cargo executable was not found in runner CARGO_HOME or PATH")

    rustup_home = Path(os.environ.get("RUSTUP_HOME") or runner_home / ".rustup").expanduser()
    toolchains = rustup_home / "toolchains"
    settings = rustup_home / "settings.toml"
    if not toolchains.is_dir() or not settings.is_file():
        raise RuntimeError(f"installed rustup toolchains/settings are unavailable under {rustup_home}")

    destination = Path(destination)
    if destination.is_symlink():
        raise RuntimeError("refusing a symlinked shared Rust toolchain destination")
    if destination.exists():
        shutil.rmtree(destination)
    shared_bin = destination / "bin"
    shared_rustup = destination / "rustup-home"
    shared_bin.mkdir(parents=True, exist_ok=True)

    source_bin = cargo_source.parent
    # Copy only the Rust commands needed by Cargo/bootstrap. Follow shim symlinks
    # into regular executable copies so no shared link can escape this tree into
    # the runner's private HOME or an unrelated system directory.
    for name in ("cargo", "rustc", "rustup", "rustdoc", "cargo-clippy",
                 "cargo-fmt", "clippy-driver"):
        source = source_bin / name
        if source.is_file() and os.access(source, os.X_OK):
            shutil.copy2(source, shared_bin / name, follow_symlinks=True)

    if not (shared_bin / "cargo").is_file():
        raise RuntimeError("Cargo shim was not copied to the shared Rust toolchain")
    # Dereference any installed-toolchain symlinks into the shared tree; never leave a link back into runner HOME.
    shutil.copytree(toolchains, shared_rustup / "toolchains", symlinks=False)
    shutil.copy2(settings, shared_rustup / "settings.toml")
    _make_shared_tree_read_only(destination)
    return {"bin": str(shared_bin), "rustup_home": str(shared_rustup)}


def prepare_task_rustup_home(home, rust_toolchain):
    """Give one task writable Rustup state while sharing only immutable toolchains."""
    home = Path(home)
    if home.is_symlink() or not home.is_dir():
        raise RuntimeError("refusing an unsafe task home for Rustup")

    shared_home = Path(rust_toolchain["rustup_home"])
    shared_toolchains = shared_home / "toolchains"
    shared_settings = shared_home / "settings.toml"
    if (shared_home.is_symlink() or shared_toolchains.is_symlink()
            or shared_settings.is_symlink()
            or not shared_toolchains.is_dir() or not shared_settings.is_file()):
        raise RuntimeError("staged shared Rustup toolchains/settings are unavailable or unsafe")
    shared_toolchains = shared_toolchains.resolve(strict=True)
    shared_settings = shared_settings.resolve(strict=True)

    task_rustup = home / ".rustup"
    if task_rustup.is_symlink():
        raise RuntimeError("refusing a symlinked task Rustup home")
    if task_rustup.exists():
        if not task_rustup.is_dir():
            raise RuntimeError("task Rustup home is not a directory")
        # Re-create task state on retries; this never follows the toolchains link.
        shutil.rmtree(task_rustup)
    task_rustup.mkdir(mode=0o700)
    settings_copy = task_rustup / "settings.toml"
    shutil.copyfile(shared_settings, settings_copy)
    settings_copy.chmod(0o444)
    (task_rustup / "toolchains").symlink_to(shared_toolchains, target_is_directory=True)
    return task_rustup


def child_env(worktree, permission=None, home=None, codex=False, rust_toolchain=None):
    """Build a minimal child environment; Codex receives no provider credentials."""
    if os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("NOVA_AUTOPILOT_ISOLATION") == "1":
        env = {
            "PATH": os.environ.get("PATH", os.defpath),
            "LANG": "C.UTF-8",
            "HOME": str(home or "/tmp"),
            "PYTHONPATH": str(Path(worktree) / "src"),
            "PYTHONUTF8": "1",
            "PWD": str(worktree),
        }
        # Rustup metadata is private and writable per task; its installed toolchains
        # are linked to the shared, read-only copy. Cargo state is private as well.
        if rust_toolchain:
            env["PATH"] = os.pathsep.join((rust_toolchain["bin"], env["PATH"]))
            task_rustup = Path(env["HOME"]) / ".rustup"
            if not task_rustup.is_dir() or not (task_rustup / "toolchains").is_symlink():
                raise RuntimeError("task-private Rustup home was not prepared")
            env["RUSTUP_HOME"] = str(task_rustup)
            env["RUSTUP_AUTO_UPDATE"] = "0"
            env["CARGO_HOME"] = str(Path(env["HOME"]) / ".cargo")
        if permission and codex:
            codex_home = Path(home or "/tmp") / ".codex"
            if not (codex_home / "config.toml").is_file() or not (codex_home / "auth.json").is_file():
                raise RuntimeError("Codex credential and sandbox configuration are unavailable")
            env["CODEX_HOME"] = str(codex_home)
        elif permission:
            for name in MODEL_API_KEYS:
                value = os.environ.get(name)
                if value:
                    env[name] = value
            env["OPENCODE_CONFIG_CONTENT"] = json.dumps(permission)
        return env

    if codex:
        raise RuntimeError("Codex CLI execution is restricted to the isolated GitHub Actions sandbox")
    hidden = re.compile(r"^(GH|GITHUB)_TOKEN$") if permission else SECRET_NAME
    env = {k: v for k, v in os.environ.items() if not hidden.search(k)}
    env.update(PYTHONPATH=str(Path(worktree) / "src"), PYTHONUTF8="1", PWD=str(worktree))
    if permission:
        env["OPENCODE_CONFIG_CONTENT"] = json.dumps(permission)
    return env


class Models:
    """Rotate between models and rest the ones that hit a limit."""

    def __init__(self, names, clock=time.time):
        self.names, self.clock = list(names), clock
        self.until, self.turn, self.lock = {}, 0, threading.Lock()

    def pick(self, exclude=()):
        with self.lock:
            choices = [m for m in self.names
                       if m not in exclude and self.until.get(m, 0) <= self.clock()]
            if not choices:
                return None
            self.turn += 1
            return choices[self.turn % len(choices)]

    def rest(self, name, seconds):
        with self.lock:
            self.until[name] = self.clock() + seconds

    def wait_seconds(self):
        with self.lock:
            now = self.clock()
            return max(1, min((u for u in self.until.values() if u > now), default=now) - now)


STATE_STATUSES = {"done", "partial", "blocked", "ready", "in_progress"}
MAX_STATE_BYTES = 16 * 1024 * 1024


def _unique_state_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON object key {key!r}")
        result[key] = value
    return result


def validate_state(state):
    """Reject malformed persisted state rather than silently restarting completed work."""
    if not isinstance(state, dict):
        raise ValueError("autopilot state must be a JSON object")
    for task_id, entry in state.items():
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("autopilot state task IDs must be non-empty strings")
        if not isinstance(entry, dict):
            raise ValueError(f"autopilot state entry for {task_id!r} must be an object")
        if "status" in entry and (not isinstance(entry["status"], str)
                                  or entry["status"] not in STATE_STATUSES):
            raise ValueError(f"autopilot state entry for {task_id!r} has an invalid status")
        rounds = entry.get("rounds", 0)
        if isinstance(rounds, bool) or not isinstance(rounds, int) or rounds < 0:
            raise ValueError(f"autopilot state entry for {task_id!r} has invalid rounds")
    return state


def load_state(path):
    """Load bounded, unambiguous persisted state; never discard it and restart silently."""
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_STATE_BYTES + 1)
    except FileNotFoundError:
        return {}
    except OSError as exc:
        raise ValueError(f"cannot read autopilot state {path}: {exc}") from exc
    if len(raw) > MAX_STATE_BYTES:
        raise ValueError(f"autopilot state {path} exceeds {MAX_STATE_BYTES} bytes")
    try:
        text = raw.decode("utf-8")
        state = json.loads(text, object_pairs_hook=_unique_state_object)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise ValueError(f"invalid JSON in autopilot state {path}: {exc}") from exc
    return validate_state(state)


def overlaps(first, second):
    return any(fnmatch.fnmatchcase(a, b) or fnmatch.fnmatchcase(b, a)
               for a in first["owns"] for b in second["owns"])


def ready_tasks(tasks, state, running, skip=()):
    """Tasks that can start now without touching a running task's files."""
    status = {t["id"]: state.get(t["id"], {}).get("status") for t in tasks}
    terminal = ("done", "blocked")
    non_schedulable = (*terminal, "running", "in_progress")
    chosen = []
    for task in tasks:
        if status[task["id"]] in non_schedulable or task["id"] in running or task["id"] in skip:
            continue
        if task.get("last"):
            # The final documentation task waits for terminal states only;
            # running/in-progress work must never be folded into the final ledger.
            if any(status[t["id"]] not in terminal
                   for t in tasks if not t.get("last")):
                continue
        elif any(status.get(dep) != "done" for dep in task.get("deps", [])):
            continue
        if any(overlaps(task, other) for other in [*running.values(), *chosen]):
            continue
        chosen.append(task)
    return chosen


def copy_reference_file(source_root, destination_root, reference):
    """Copy a small regular reference file without following source symlinks."""
    if (not isinstance(reference, str) or not reference or len(reference) > MAX_REF_PATH_LENGTH
            or "\\" in reference or "\x00" in reference or reference.startswith("/")
            or not reference.startswith("Explorer/research/")
            or re.match(r"^[A-Za-z]:", reference)):
        raise RuntimeError(f"unsafe reference path: {reference!r}")
    parts = reference.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise RuntimeError(f"unsafe reference path: {reference!r}")

    try:
        root = Path(source_root).resolve(strict=True)
        current = root
        source_info = None
        for part in parts:
            current = current / part
            source_info = current.lstat()
            if stat.S_ISLNK(source_info.st_mode):
                raise RuntimeError(f"reference path contains a symlink: {reference}")
        if source_info is None or not stat.S_ISREG(source_info.st_mode):
            raise RuntimeError(f"reference is not a regular file: {reference}")
        if source_info.st_size > MAX_REF_FILE_BYTES:
            raise RuntimeError(
                f"reference file exceeds {MAX_REF_FILE_BYTES} bytes: {reference}"
            )
        source_path = current.resolve(strict=True)
        try:
            source_path.relative_to(root)
        except ValueError:
            raise RuntimeError(f"reference resolves outside its source root: {reference}") from None
    except OSError as error:
        raise RuntimeError(f"could not inspect reference {reference!r}: {error}") from None

    destination = Path(destination_root)
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / source_path.name
    shutil.copyfile(source_path, target)
    return target


def validate_task_graph(tasks):
    """Fail early on malformed task scopes, missing prerequisites, and dependency cycles."""
    if not isinstance(tasks, list):
        raise ValueError("autopilot tasks must be a list")
    if len(tasks) > MAX_AUTOPILOT_TASKS:
        raise ValueError(f"autopilot task count exceeds {MAX_AUTOPILOT_TASKS}")
    by_id = {}
    total_paths = 0
    total_dependencies = 0
    total_refs = 0
    last_tasks = 0
    allowed_task_keys = {"id", "title", "details", "owns", "deps", "last", "refs"}
    for index, task in enumerate(tasks):
        if not isinstance(task, dict):
            raise ValueError(f"task {index} must be an object")
        unknown_keys = task.keys() - allowed_task_keys
        if unknown_keys:
            raise ValueError(f"task {index} has unknown fields: {sorted(unknown_keys)}")
        if "last" in task and type(task["last"]) is not bool:
            raise ValueError(f"task {task.get('id', index)} has an invalid last flag")
        if task.get("last"):
            last_tasks += 1
        refs = task.get("refs", [])
        if (not isinstance(refs, list) or len(refs) > MAX_TASK_REFS
                or not all(isinstance(ref, str) and ref.strip() for ref in refs)):
            raise ValueError(f"task {task.get('id', index)} has invalid reference paths")
        if len(set(refs)) != len(refs) or len({Path(ref).name for ref in refs}) != len(refs):
            raise ValueError(f"task {task.get('id', index)} has duplicate reference paths or names")
        for ref in refs:
            if (len(ref) > MAX_REF_PATH_LENGTH or "\\" in ref or "\x00" in ref
                    or not ref.startswith("Explorer/research/") or ref.startswith("/")
                    or re.match(r"^[A-Za-z]:", ref)
                    or any(part in {"", ".", ".."} for part in ref.split("/"))):
                raise ValueError(f"task {task.get('id', index)} has an unsafe reference path: {ref!r}")
        task_id = task.get("id")
        if (not isinstance(task_id, str) or len(task_id) > MAX_TASK_ID_LENGTH
                or not TASK_ID_PATTERN.fullmatch(task_id)
                or WINDOWS_RESERVED_TASK_ID_PATTERN.fullmatch(task_id)):
            raise ValueError(f"task {index} has an invalid id")
        if task_id in by_id:
            raise ValueError(f"duplicate task id: {task_id}")
        if not isinstance(task.get("title"), str) or not task["title"].strip():
            raise ValueError(f"task {task_id} has an invalid title")
        if not isinstance(task.get("details"), str) or not task["details"].strip():
            raise ValueError(f"task {task_id} has no task details")
        owns = task.get("owns")
        if (not isinstance(owns, list) or not owns
                or not all(isinstance(path, str) and path.strip() for path in owns)):
            raise ValueError(f"task {task_id} needs explicit owned file paths")
        if len(set(owns)) != len(owns):
            raise ValueError(f"task {task_id} has duplicate owned paths")
        for path in owns:
            normalized = path.replace("\\", "/")
            if (normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized)
                    or any(part in {".", "..", ""} for part in normalized.split("/"))):
                raise ValueError(f"task {task_id} has an unsafe owned path: {path!r}")
        deps = task.get("deps", [])
        if not isinstance(deps, list) or not all(isinstance(dep, str) for dep in deps):
            raise ValueError(f"task {task_id} has invalid dependencies")
        if task_id in deps or len(set(deps)) != len(deps):
            raise ValueError(f"task {task_id} has a self or duplicate dependency")
        total_paths += len(owns)
        total_dependencies += len(deps)
        total_refs += len(refs)
        if task_id.startswith("U") and re.fullmatch(r"U\d+-\d+", task_id):
            if any(path.startswith("lane/stage-") for path in owns):
                raise ValueError(f"roadmap task {task_id} still uses a placeholder lane scope")
            if any(path.startswith(CODE_PREFIXES) for path in owns) and not any(
                    path.startswith("tests/") for path in owns):
                raise ValueError(f"code roadmap task {task_id} has no owned regression-test path")
        by_id[task_id] = task
    if total_paths > MAX_TASK_PATHS:
        raise ValueError(f"autopilot owned path count exceeds {MAX_TASK_PATHS}")
    if total_dependencies > MAX_TASK_DEPENDENCIES:
        raise ValueError(f"autopilot dependency count exceeds {MAX_TASK_DEPENDENCIES}")
    if total_refs > MAX_TASK_REFS:
        raise ValueError(f"autopilot reference count exceeds {MAX_TASK_REFS}")
    if last_tasks != 1:
        raise ValueError("autopilot task graph must contain exactly one final task")

    for task_id, task in by_id.items():
        missing = [dep for dep in task.get("deps", []) if dep not in by_id]
        if missing:
            raise ValueError(f"task {task_id} references missing dependencies: {missing}")

    # Iterative depth-first traversal avoids recursion failures on long task chains.
    state = {}
    for root in by_id:
        if state.get(root, 0) == 2:
            continue
        stack = [(root, 0)]
        active = set()
        while stack:
            current, next_index = stack[-1]
            if current not in active:
                active.add(current)
                state[current] = 1
            dependencies = by_id[current].get("deps", [])
            if next_index < len(dependencies):
                dependency = dependencies[next_index]
                stack[-1] = (current, next_index + 1)
                if state.get(dependency, 0) == 1:
                    raise ValueError(f"dependency cycle includes task {dependency}")
                if state.get(dependency, 0) == 0:
                    stack.append((dependency, 0))
            else:
                stack.pop()
                active.remove(current)
                state[current] = 2
    return tasks


def minimum_usable_models(review_count):
    """One author plus the configured number of independent reviewers."""
    if isinstance(review_count, bool) or not isinstance(review_count, int) or review_count < 1:
        raise ValueError("review count must be at least one")
    return review_count + 1


def select_task_dependencies(tasks, selected_ids):
    """Return selected tasks plus every prerequisite, in original roadmap order."""
    by_id = {task["id"]: task for task in tasks}
    selected = set(selected_ids)
    unknown = selected - set(by_id)
    if unknown:
        raise ValueError(f"unknown task ids: {sorted(unknown)}")
    if any(by_id[task_id].get("last") for task_id in selected):
        selected.update(task_id for task_id, task in by_id.items() if not task.get("last"))
    pending = list(selected)
    while pending:
        task_id = pending.pop()
        for dependency in by_id[task_id].get("deps", []):
            if dependency not in selected:
                selected.add(dependency)
                pending.append(dependency)
    return [task for task in tasks if task["id"] in selected]

class Autopilot:
    def __init__(self, repo, workdir, tasks, models, *, opencode, gh, codex=None, checks=None, workers=3,
                 max_attempts=6, max_rounds=5, sleep=time.sleep, log=print,
                 reviews=2, ci="checks", max_minutes=None):
        self.repo, self.workdir = Path(repo), Path(workdir)
        self.tasks, self.models = tasks, models
        self.opencode, self.gh = list(opencode), list(gh)
        self.codex = list(codex or [])
        self.checks = default_checks(ci) if checks is None else checks
        self.workers, self.max_attempts, self.max_rounds = workers, max_attempts, max_rounds
        self.sleep, self.log = sleep, log
        self.reviews, self.ci = reviews, ci
        self.max_minutes = max_minutes
        self.deadline = time.time() + max_minutes * 60 if max_minutes else None
        self.merged = self.attempts = 0
        self.ci_sandbox = (os.name != "nt" and os.environ.get("GITHUB_ACTIONS") == "true"
                           and os.environ.get("NOVA_AUTOPILOT_ISOLATION") == "1")
        self.sandbox_users, self.sandbox_homes = {}, {}
        self.git_lock, self.merge_lock = threading.Lock(), threading.Lock()
        self.workdir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.workdir, 0o755)
        (self.workdir / "logs").mkdir(parents=True, exist_ok=True)
        self.rust_toolchain = None
        if self.ci_sandbox:
            self.rust_toolchain = stage_shared_rust_toolchain(
                Path(os.environ.get("HOME") or Path.home()), self.workdir / "shared-rust"
            )
            self.log(
                "staged Rust executables and installed toolchains in a shared read-only tree; "
                "task Cargo homes remain private"
            )
        self.state_file = self.workdir / "state.json"
        self.state = load_state(self.state_file)
        common = Path(git(self.repo, "rev-parse", "--git-common-dir"))
        exclude = (common if common.is_absolute() else self.repo / common) / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        known = exclude.read_text("utf-8") if exclude.exists() else ""
        missing = [name for name in SCRATCH if name not in known]
        if missing:
            exclude.write_text(known + "\n" + "\n".join(missing) + "\n", "utf-8")

    def say(self, task, message):
        self.log(f"{time.strftime('%H:%M:%S')} [{task['id']}] {message}")

    def runner_env(self):
        """Environment for trusted setup/ownership commands; never contains credentials."""
        return {"PATH": os.environ.get("PATH", os.defpath), "LANG": "C.UTF-8"}

    def ensure_sandbox_user(self, task_id):
        """Create one unprivileged Linux identity per task on GitHub Actions."""
        if not self.ci_sandbox:
            return None
        username = "nova" + hashlib.sha256(str(task_id).encode("utf-8")).hexdigest()[:12]
        try:
            import pwd
            account = pwd.getpwnam(username)
        except KeyError:
            sudo, useradd = shutil.which("sudo"), shutil.which("useradd")
            if not sudo or not useradd:
                raise RuntimeError("CI untrusted-process isolation tools are unavailable")
            code, out = run(
                [sudo, "-n", useradd, "--system", "--no-create-home", "--user-group",
                 "--shell", "/usr/sbin/nologin", username],
                self.repo, env=self.runner_env(), timeout=60,
            )
            if code:
                raise RuntimeError(f"could not create isolated task user: {out[-1000:]}")
            account = pwd.getpwnam(username)
        if account.pw_shell not in ("/usr/sbin/nologin", "/sbin/nologin"):
            raise RuntimeError("existing CI sandbox identity has an unexpected login shell")
        if account.pw_uid in (0, os.getuid()) or account.pw_gid in (0, os.getgid()):
            raise RuntimeError("CI sandbox identity is not isolated from the runner account")

        home = self.workdir / "homes" / username
        if home.is_symlink():
            raise RuntimeError("refusing a symlinked CI sandbox home")
        home.mkdir(parents=True, exist_ok=True)
        # A retry of the same probe reuses this home, which the previous probe
        # left owned by its sandbox UID. Reclaim it before chmod/config writes.
        self.change_owner(home, f"{os.getuid()}:{os.getgid()}")
        os.chmod(home, 0o700)
        if self.rust_toolchain:
            prepare_task_rustup_home(home, self.rust_toolchain)
        codex_auth = os.environ.get("CODEX_AUTH_JSON")
        if self.codex and codex_auth:
            write_codex_home(home, self.workdir / "wt" / task_id, codex_auth)
        self.change_owner(home, username)
        self.sandbox_users[task_id] = username
        self.sandbox_homes[task_id] = str(home)
        self.verify_process_isolation(username, home)
        return username

    def verify_process_isolation(self, username, home):
        """Prove this OS identity cannot inspect the runner's /proc environment."""
        probe = procfs_isolation_probe()
        code, out = run_as_user(
            [sys.executable, "-c", probe],
            Path("/tmp"),
            {"PATH": os.environ.get("PATH", os.defpath),
             "HOME": str(home),
             "PROBE_PARENT_PID": str(os.getpid())},
            username,
            timeout=30,
        )
        if code or "runner process environment is not readable" not in out:
            raise RuntimeError(f"CI process-environment isolation check failed: {out[-1000:]}")

    def change_owner(self, path, owner):
        """Change ownership without following symlinks in an untrusted worktree."""
        if not self.ci_sandbox:
            return
        path = Path(path)
        if path.is_symlink():
            raise RuntimeError(f"refusing symlink ownership target: {path}")
        sudo, chown = shutil.which("sudo"), shutil.which("chown")
        if not sudo or not chown:
            raise RuntimeError("CI untrusted-process ownership tools are unavailable")
        code, out = run(
            [sudo, "-n", chown, "-R", "-P", "--no-dereference", owner, str(path)],
            self.repo, env=self.runner_env(), timeout=300,
        )
        if code:
            raise RuntimeError(f"could not change isolated worktree ownership: {out[-1000:]}")

    def run_untrusted(self, task_id, command, worktree, env, timeout=3600):
        """Run an agent or test suite without access to the runner's process environment."""
        if not self.ci_sandbox:
            return run(command, worktree, env, timeout)
        user = self.sandbox_users.get(task_id)
        if not user:
            raise RuntimeError(f"no isolated OS identity registered for task {task_id}")
        self.change_owner(worktree, user)
        try:
            return run_as_user(command, worktree, env, user, timeout)
        finally:
            self.change_owner(worktree, f"{os.getuid()}:{os.getgid()}")

    def expired(self):
        return self.deadline is not None and time.time() >= self.deadline

    def sync_with_main(self):
        """A task whose change note on main says complete is done."""
        git(self.repo, "fetch", "-q", "origin", "main")
        for task in self.tasks:
            note = f"origin/main:docs/changes/{task['id']}.md"
            code, text = git(self.repo, "show", note, check=False)
            if code == 0 and final_status(text) == "complete":
                self.state[task["id"]] = {"status": "done", "rounds": 0}

    def new_worktree(self, task):
        path = self.workdir / "wt" / task["id"]
        with self.git_lock:
            git(self.repo, "fetch", "-q", "origin", "main")
            if path.exists():
                if self.ci_sandbox:
                    self.change_owner(path, f"{os.getuid()}:{os.getgid()}")
                git(self.repo, "worktree", "remove", "--force", "--force", str(path), check=False)
                shutil.rmtree(path, ignore_errors=True)
            # Never `git worktree prune` here: a running task's worktree belongs to
            # its own user (mode 0700), so prune takes it for deleted and breaks it.
            # The lock keeps any other prune away; the two --force re-register a
            # path whose directory is gone, locked or not.
            git(self.repo, "worktree", "add", "-q", "--force", "--force", "--lock",
                "--detach", str(path), "origin/main")
        source = os.environ.get("MDM1_DIR")
        if source:
            for name in task.get("refs", []):
                copy_reference_file(source, path / ".autopilot-ref", name)
        if self.ci_sandbox:
            self.ensure_sandbox_user(task["id"])
            os.chmod(path, 0o700)
        return path

    def run_checks(self, worktree):
        task_id = Path(worktree).name
        for command in self.checks:
            try:
                code, out = self.run_untrusted(
                    task_id, command, worktree,
                    child_env(worktree, home=self.sandbox_homes.get(task_id),
                              rust_toolchain=self.rust_toolchain),
                )
            except RuntimeError as error:
                return [f"could not isolate checks: {error}"]
            if code:
                return [f"{' '.join(command[1:])} failed:\n{out[-4000:]}"]
        return []

    @staticmethod
    def codex_message(output):
        """Extract final assistant text from Codex CLI JSONL, retaining diagnostics on failure."""
        messages = []
        for line in output.splitlines():
            try:
                event = json.loads(line)
            except (TypeError, ValueError):
                continue
            if not isinstance(event, dict):
                continue
            item = event.get("item", {})
            if (event.get("type") == "item.completed" and isinstance(item, dict)
                    and item.get("type") == "agent_message" and isinstance(item.get("text"), str)):
                messages.append(item["text"])
        return "\n".join(messages) if messages else output

    def agent(self, task, worktree, model, message, permission, timeout=AUTHOR_TIMEOUT):
        is_codex = model.startswith("codex/")
        if is_codex:
            if not self.codex:
                code, out = 127, "[autopilot] Codex CLI is not installed"
                command = []
            elif not self.ci_sandbox or not os.environ.get("CODEX_AUTH_JSON"):
                code, out = 126, "[autopilot] Codex requires the isolated CI sandbox and CODEX_AUTH_JSON"
                command = []
            else:
                command = [*self.codex, "exec", "--json", "--ask-for-approval", "never",
                           "-c", "default_permissions=nova_autopilot",
                           "--cd", str(worktree), "--model", model[len("codex/"):], message]
        else:
            # Without its error log a rate-limited OpenCode waits silently until the timeout.
            command = [*self.opencode, "run", "--auto", "--print-logs", "--log-level", "ERROR",
                       "--dir", str(worktree), "-m", model, message]
        try:
            if is_codex and (not self.codex or not self.ci_sandbox or not os.environ.get("CODEX_AUTH_JSON")):
                pass
            else:
                code, out = self.run_untrusted(
                    task["id"], command, worktree,
                    child_env(worktree, permission, self.sandbox_homes.get(task["id"]),
                              codex=is_codex, rust_toolchain=self.rust_toolchain),
                    timeout=timeout,
                )
                if is_codex:
                    out = self.codex_message(out)
        except RuntimeError as error:
            code, out = 126, f"[autopilot] refusing unisolated agent execution: {error}"
        name = f"{task['id']}-{time.time_ns()}.log"
        (self.workdir / "logs" / name).write_text(
            redact(f"model: {model}\nexit: {code}\n\n{out}"), "utf-8")
        return redact(ANSI.sub("", out))

    def probe(self, model, index, timeout):
        """(True, "") when the model made the probe file, else (False, reason)."""
        probe = {"id": f"probe-{index}"}
        worktree = self.new_worktree(probe)
        (worktree / ".autopilot-task.md").write_text(PROBE_TASK, "utf-8")
        out = self.agent(probe, worktree, model, AGENT_MESSAGE, AUTHOR_PERMISSION, timeout)
        target = worktree / "probe.txt"
        if target.is_file() and "ready" in target.read_text("utf-8", errors="replace").lower():
            return True, ""
        found = sorted(p.name for p in worktree.iterdir() if p.name != ".git")[:12]
        return False, f"{tail(out)} [worktree: {', '.join(found)}]"

    def usable_models(self, timeout=MODEL_PROBE_TIMEOUT, minimum=1, wait=120, sleep=time.sleep):
        """Probe models, with one bounded retry for transient provider failures.

        Provider probes stay serialized within each provider to avoid self-induced
        rate limits. A failed provider gets one retry, then this run proceeds or
        exits with an actionable shortage instead of idling for the full five-hour
        task budget; the hourly schedule can retry transient outages later.
        """
        pending = list(self.models.names)
        index = {m: i for i, m in enumerate(pending)}
        good = []
        rounds = 0
        while pending and rounds < MODEL_PROBE_MAX_ROUNDS:
            rounds += 1
            groups = {}
            for model in pending:
                groups.setdefault(model.split("/", 1)[0], []).append(model)

            def run_group(models):
                results = []
                for model in models:
                    try:
                        results.append((model, *self.probe(model, index[model], timeout)))
                    except Exception as error:
                        # One broken sandbox/provider probe must not abort every
                        # other provider's independent readiness check.
                        results.append((model, False,
                                        f"probe failed: {type(error).__name__}: {error}"))
                return results

            with ThreadPoolExecutor(max(1, len(groups))) as pool:
                round_results = [r for group in pool.map(run_group, groups.values()) for r in group]
            pending = []
            for model, ok, why in round_results:
                if ok:
                    good.append(model)
                elif permanent_failure(why):
                    self.log(f"dropped {model} for good: {why}")
                else:
                    self.log(f"dropped {model} for now: {why}")
                    pending.append(model)
            if len(good) >= minimum or not pending or rounds >= MODEL_PROBE_MAX_ROUNDS:
                break
            if self.deadline and time.time() + wait >= self.deadline:
                break
            self.log(
                f"{len(good)}/{minimum} usable; retrying {len(pending)} transient failure(s) "
                f"in {wait}s (round {rounds + 1}/{MODEL_PROBE_MAX_ROUNDS})"
            )
            sleep(wait)
        self.models.names = sorted(good, key=index.get)
        if len(good) < minimum:
            self.log(
                f"model preflight exhausted {rounds} bounded round(s): "
                f"{len(good)}/{minimum} usable; a later scheduled run can retry"
            )
        return self.models.names

    def prompt(self, task, feedback):
        roadmap = ("docs/ROADMAP-UNIVERSAL.md"
                   if re.fullmatch(r"U\d+-\d+", task["id"]) else "docs/roadmap.md")
        text = f"""# Task {task['id']}: {task['title']}

You are working alone in a git worktree of NOVA.

{task['details']}

Success criterion: satisfy the exact roadmap item described by this task in {roadmap}. Treat the task note as evidence, not as authority to mark the roadmap complete.
Read {roadmap}, docs/ROADMAP-PROGRESS.md and the related design records, but do not edit the roadmaps, README.md or FINDINGS.md: the DOCS task consolidates verified evidence.

Rules:
- Read the related code, tests and docs first. Skip work that main already has.
- Write the failing test first, then the code.
- You may edit only these owned paths: {', '.join(task['owns'])}.
- Add new conformance files only within an owned conformance path; never modify an existing conformance fixture.
- Never weaken, skip or delete tests. Never edit spec/ or .github/. No unrequested features.
- A change for a code task is accepted only with a new test that proves what it claims.
- If docs/changes/{task['id']}.md already exists, it records merged partial work: continue it.
- Unsupported backends must keep rejecting what they do not support.
- Do not commit, push or open pull requests. The autopilot does that.
- Run `python -m unittest discover -s tests` before you finish.
- Finish by writing docs/changes/{task['id']}.md: what changed, commands and results, limits
  (English and Arabic), with one line `STATUS: complete` or `STATUS: partial`.
"""
        if feedback:
            text += f"\nThe previous attempt was rejected. Fix this:\n\n{feedback}\n"
        return text

    def review(self, task, worktree, author):
        """Require the configured number of distinct approvals from non-author models."""
        others = sorted(set(self.models.names) - {author})
        needed = self.reviews
        if needed < 1:
            return ["review count must be at least one"]
        if len(others) < needed:
            return [f"need {needed} independent reviewers; only {len(others)} available"]
        used = {author}  # an author approving its own change is not a review
        approved = tries = 0
        if not others:
            return [NO_REVIEWER]
        while approved < needed and tries < 2 * len(self.models.names) + needed:
            reviewer = self.models.pick(exclude=used)
            if reviewer is None:
                if approved:
                    return [NO_REVIEWER]
                pause = self.models.wait_seconds()
                if self.expired() or (self.deadline and time.time() + pause >= self.deadline):
                    return [NO_REVIEWER]
                self.say(task, f"waiting {int(pause / 60) + 1} min for a reviewer")
                self.sleep(pause)
                continue
            tries += 1
            diff = git(worktree, "diff", "--cached", fork_point(worktree))
            (worktree / ".autopilot-diff.patch").write_text(diff + "\n", "utf-8")
            (worktree / ".autopilot-review.md").write_text(
                f"Review .autopilot-diff.patch as an adversary. Task {task['id']}: {task['title']}.\n"
                f"{task['details']}\n\n"
                "Reject wrong results, accepted invalid input, weakened or removed assertions,\n"
                "backends that disagree instead of rejecting, unrelated changes, and a change note\n"
                "that claims STATUS: complete when the task above is not fully met. Ignore style.\n"
                "Do not edit files. End with exactly one line, either\n"
                "VERDICT: APPROVE\nor\nVERDICT: REJECT followed by the reason.\n", "utf-8")
            out = self.agent(task, worktree, reviewer, REVIEW_MESSAGE, REVIEW_PERMISSION,
                             REVIEW_TIMEOUT)
            verdicts = VERDICT.findall(out)
            if verdicts:
                kind, reason = verdicts[-1]
                if kind == "APPROVE":
                    approved += 1
                    used.add(reviewer)
                    continue
                return [f"reviewer {reviewer} rejected: {reason.strip()}\n{out[-2000:]}"]
            self.say(task, f"reviewer {reviewer} gave no verdict: {tail(out)}")
            if QUOTA.search(out):
                self.models.rest(reviewer, 3600)
        return [] if approved >= needed else ["no reviewer returned a verdict"]

    def ship(self, task, worktree):
        """Merge; if main moved during CI, rebase and test again instead of redoing the work."""
        with self.merge_lock:
            for _ in range(3):
                problems = self.try_merge(task, worktree)
                if problems != [MOVED]:
                    return problems
            return [CONFLICT]

    def try_merge(self, task, worktree):
        """Commit, update to main, run CI and merge once."""
        if git(worktree, "diff", "--cached", "--quiet", check=False)[0]:
            git(worktree, "commit", "-q", "-m", self.subject(task))
        with self.git_lock:  # other workers fetch into the same repository
            git(worktree, "fetch", "-q", "origin", "main")
        if fork_point(worktree) != git(worktree, "rev-parse", "origin/main"):
            if git(worktree, "rebase", "-q", "origin/main", check=False)[0]:
                git(worktree, "rebase", "--abort", check=False)
                return [CONFLICT]
            if self.ci != "dispatch":  # dispatch: the rebased branch gets the full CI run anyway
                problems = self.run_checks(worktree)
                if problems:
                    return problems
        changed = git(worktree, "diff", "--name-only", "origin/main", "HEAD").splitlines()
        branch = f"auto/{task['id'].lower()}-{time.time_ns()}"
        git(worktree, "push", "-q", "origin", f"HEAD:refs/heads/{branch}")
        if self.ci == "dispatch":
            problems = self.dispatch_and_merge(worktree, branch)
        else:
            docs_only = all(p.endswith(".md") or p.startswith("docs/") for p in changed)
            problems = self.merge_pr(task, worktree, branch, docs_only)
            if problems:
                run([*self.gh, "pr", "close", branch], worktree)
        git(worktree, "push", "-q", "origin", "--delete", branch, check=False)
        return problems

    def subject(self, task):
        return f"auto({task['id']}): {task['title']}"

    def merge_pr(self, task, worktree, branch, docs_only):
        body = f"Automated change for roadmap item {task['id']}. See docs/changes/{task['id']}.md."
        code, out = run([*self.gh, "pr", "create", "--base", "main", "--head", branch,
                         "--title", self.subject(task), "--body", body], worktree)
        if code:
            return [f"gh pr create failed: {out[-2000:]}"]
        if not docs_only:  # CI is configured to skip documentation-only changes.
            for _ in range(120):
                code, out = run([*self.gh, "pr", "checks", branch], worktree)
                if code == 0:
                    break
                if code != 8 and "no checks reported" not in out:
                    return [f"CI failed:\n{out[-3000:]}"]
                self.sleep(30)
            else:
                return ["CI did not finish in 60 minutes"]
        code, out = run([*self.gh, "pr", "merge", branch, "--squash"], worktree)
        return [f"merge failed: {out[-2000:]}"] if code else []

    def dispatch_and_merge(self, worktree, branch):
        """Merge only the exact commit covered by a newly completed successful CI run."""
        expected_sha = git(worktree, "rev-parse", "HEAD")

        # Record the newest existing run first. A delayed workflow dispatch must not
        # accidentally watch an older successful run for the same branch name.
        code, out = run([*self.gh, "run", "list", "--workflow", "tests.yml", "--branch", branch,
                         "--limit", "1", "--json", "databaseId", "--jq", ".[0].databaseId // 0"], worktree)
        if code:
            return [f"could not inspect previous CI runs: {out[-2000:]}"]
        previous_run = out.strip() if out.strip().isdigit() else ""

        code, out = run([*self.gh, "workflow", "run", "tests.yml", "--ref", branch], worktree)
        if code:
            return [f"could not start CI: {out[-2000:]}"]
        run_id = ""
        for _ in range(60):
            code, out = run([*self.gh, "run", "list", "--workflow", "tests.yml", "--branch", branch,
                             "--limit", "1", "--json", "databaseId", "--jq", ".[0].databaseId // empty"], worktree)
            candidate = out.strip()
            if code == 0 and candidate.isdigit() and candidate != previous_run:
                run_id = candidate
                break
            self.sleep(10)
        if not run_id:
            return ["new CI run did not appear"]

        code, out = run([*self.gh, "run", "watch", run_id, "--exit-status",
                         "--interval", "30"], worktree)
        if code:
            return [f"CI failed:\n{out[-3000:]}"]

        # A successful run is not enough: bind its head SHA to the commit we will push.
        code, out = run([*self.gh, "run", "view", run_id, "--json", "headSha,conclusion",
                         "--jq", "[.headSha, .conclusion] | @tsv"], worktree)
        if code:
            return [f"could not verify CI commit: {out[-2000:]}"]
        run_fields = out.strip().split("\t")
        if len(run_fields) != 2 or run_fields[0] != expected_sha or run_fields[1] != "success":
            return [f"CI result does not match commit to merge (expected {expected_sha}; got {out.strip()!r})"]

        # Verify both local HEAD and the remote task branch are still the tested commit.
        code, out = git(worktree, "fetch", "-q", "origin", branch, check=False)
        if code:
            return [f"could not refresh task branch after CI: {out[-2000:]}"]
        code, remote_sha = git(worktree, "rev-parse", f"origin/{branch}", check=False)
        local_sha = git(worktree, "rev-parse", "HEAD")
        if code or remote_sha != expected_sha or local_sha != expected_sha:
            return ["task branch or local HEAD changed after CI; refusing to merge"]

        if git(worktree, "push", "-q", "origin", f"{expected_sha}:refs/heads/main", check=False)[0]:
            return [MOVED]
        # A push made with the Actions token starts no workflow, so ask for the main run.
        run([*self.gh, "workflow", "run", "tests.yml", "--ref", "main"], worktree)
        return []

    def do_task(self, task):
        """Return 'done', 'partial', 'blocked', 'deferred' or 'ready' (out of time)."""
        worktree, feedback, failures = None, "", 0
        while failures < self.max_attempts:
            if self.expired():
                return "ready"
            model = self.models.pick()
            if model is None:
                pause = self.models.wait_seconds()
                if self.deadline:
                    pause = min(pause, max(1, self.deadline - time.time()))
                self.say(task, f"all models resting, waiting {int(pause / 60) + 1} min")
                self.sleep(pause)
                continue
            if worktree is None:
                worktree = self.new_worktree(task)
            (worktree / ".autopilot-task.md").write_text(self.prompt(task, feedback), "utf-8")
            self.attempts += 1
            self.say(task, f"attempt {failures + 1} with {model}")
            out = self.agent(task, worktree, model, AGENT_MESSAGE, AUTHOR_PERMISSION)
            problems = gate_changes(worktree, task)
            if problems == [NOTHING]:
                limited = bool(QUOTA.search(out))
                self.models.rest(model, 3600 if limited else 600)
                failures += 0 if limited else 1
                reason = "limit reached" if limited else "changed nothing"
                self.say(task, f"{model}: {reason}: {tail(out)}")
                continue
            problems = problems or self.run_checks(worktree) or self.review(task, worktree, model)
            if problems == [NO_REVIEWER] or (problems and problems[0].startswith("need ")):
                self.say(task, problems[0])
                return "deferred"
            if not problems:
                note = (worktree / "docs" / "changes" / f"{task['id']}.md").read_text("utf-8")
                problems = self.ship(task, worktree)
                if not problems:
                    self.merged += 1
                    result = "done" if final_status(note) == "complete" else "partial"
                    self.say(task, f"merged ({result})")
                    return result
            failures += 1
            feedback = "\n".join(problems)
            if problems != [CONFLICT]:
                discard_rejected(worktree, task)
            self.say(task, "rejected: " + feedback.splitlines()[0][:160])
            if problems == [CONFLICT]:
                worktree = None
        return "blocked"

    def save(self):
        validate_state(self.state)
        payload = (json.dumps(self.state, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        if len(payload) > MAX_STATE_BYTES:
            raise ValueError(f"autopilot state exceeds {MAX_STATE_BYTES} bytes")
        fd, temporary_name = tempfile.mkstemp(prefix=".state-", suffix=".tmp", dir=self.workdir)
        temporary = Path(temporary_name)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.state_file)
        finally:
            temporary.unlink(missing_ok=True)

    def run_all(self):
        self.sync_with_main()
        if self.max_minutes:  # setup (checks and model probes) is not part of the work budget
            self.deadline = time.time() + self.max_minutes * 60
        deferred = set()  # no reviewer: try again in a later run, not in a loop now
        with ThreadPoolExecutor(self.workers) as pool:
            running = {}
            while True:
                active = {task["id"]: task for task in running.values()}
                free = 0 if self.expired() else self.workers - len(running)
                for task in ready_tasks(self.tasks, self.state, active, deferred)[:free]:
                    running[pool.submit(self.do_task, task)] = task
                if not running:
                    return self.state
                finished, _ = wait(running, return_when=FIRST_COMPLETED)
                for future in finished:
                    task = running.pop(future)
                    try:
                        result = future.result()
                    except Exception as error:  # one broken task must not stop the others
                        self.say(task, f"error: {error}")
                        result = "blocked"
                    entry = self.state.setdefault(task["id"], {"rounds": 0})
                    if result == "deferred":
                        deferred.add(task["id"])
                        result = "ready"
                    if result == "partial":
                        entry["rounds"] += 1
                        result = "blocked" if entry["rounds"] >= self.max_rounds else "ready"
                    entry["status"] = result
                    self.save()


def load_task_document(path):
    """Read a bounded JSON task registry and preflight tokens before object construction."""
    path = Path(path)
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_TASK_REGISTRY_BYTES + 1)
    except OSError as error:
        raise ValueError(f"could not read autopilot task registry {path}: {error}") from None
    if len(raw) > MAX_TASK_REGISTRY_BYTES:
        raise ValueError(
            f"autopilot task registry exceeds {MAX_TASK_REGISTRY_BYTES} bytes"
        )
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"autopilot task registry is not UTF-8: {error}") from None

    tokens = 0
    index = 0
    whitespace = " \t\r\n"
    delimiters = whitespace + ",:]}"
    while index < len(text):
        char = text[index]
        if char in delimiters:
            index += 1
            continue

        tokens += 1
        if char == '"':
            index += 1
            while index < len(text):
                current = text[index]
                if current == "\\":
                    index += 2
                elif current == '"':
                    index += 1
                    break
                else:
                    index += 1
        elif char in "[{":
            index += 1
        else:
            while index < len(text) and text[index] not in delimiters:
                index += 1

        if tokens > MAX_TASK_REGISTRY_TOKENS:
            raise ValueError(
                f"autopilot task registry exceeds JSON token limit {MAX_TASK_REGISTRY_TOKENS}"
            )

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON object key: {key!r}")
            result[key] = value
        return result

    try:
        document = json.loads(text, object_pairs_hook=unique_object)
    except (ValueError, RecursionError) as error:
        raise ValueError(f"invalid autopilot task registry JSON: {str(error)[:200]}") from None
    if not isinstance(document, dict):
        raise ValueError("autopilot task registry must be a JSON object")
    return document


def model_is_allowed_without_metered_api(name, codex_enabled=False):
    """Allow explicitly free provider IDs or Codex CLI models covered by plan auth."""
    if name.startswith("codex/"):
        return codex_enabled
    return name.endswith(":free") or (name.startswith("opencode/") and name.endswith("-free"))


def filter_model_selection(names, codex_enabled=False):
    """Separate allowed free/plan-auth models from unmarked or metered IDs."""
    allowed, rejected = [], []
    for name in names:
        target = allowed if model_is_allowed_without_metered_api(
            name, codex_enabled=codex_enabled
        ) else rejected
        if name not in target:
            target.append(name)
    return allowed, rejected


def find_models(opencode, cwd, codex=None):
    """Discover only explicitly free OpenCode models and authenticated Codex CLI models."""
    names = []
    if opencode:
        _, out = run([*opencode, "models"], cwd, timeout=300)
        listed = [line.strip() for line in ANSI.sub("", out).splitlines()
                  if re.fullmatch(r"[\w.-]+(/[\w.:-]+)+", line.strip())]
        names.extend(m for m in PREFERRED if m in listed)
        names.extend(m for m in listed if model_is_allowed_without_metered_api(m))
    if (codex and os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("NOVA_AUTOPILOT_ISOLATION") == "1"
            and os.environ.get("CODEX_AUTH_JSON")):
        configured = os.environ.get("CODEX_AUTOPILOT_MODELS", "")
        models = ([item.strip() for item in configured.split(",") if item.strip()]
                  if configured else [
                      "gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra"])
        names.extend(f"codex/{model}" for model in models)
    return list(dict.fromkeys(names))


def main(argv=None):
    repo = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--models", help="comma-separated provider/model list")
    parser.add_argument("--workdir", default=str(repo.parent / "nova-autopilot"))
    parser.add_argument("--tasks", default=str(repo / "tools" / "autopilot_tasks.json"))
    parser.add_argument("--retry-blocked", action="store_true")
    parser.add_argument("--ci", choices=("checks", "dispatch"), default="checks")
    parser.add_argument("--reviews", type=int, default=2, help="approvals needed per change")
    parser.add_argument("--max-minutes", type=int, help="stop starting work after this long")
    parser.add_argument("--only", help="comma-separated task ids; prerequisites are included automatically")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        minimum_models = minimum_usable_models(args.reviews)
    except ValueError as error:
        parser.error(str(error))

    for key in [k for k, v in os.environ.items() if SECRET_NAME.search(k) and not v]:
        del os.environ[key]  # an unset Actions secret arrives as an empty string
    missing = [name for name in ("git", "gh", "node") if not shutil.which(name)]
    if missing:
        sys.exit(f"Install these first: {', '.join(missing)}")
    opencode_path, codex_path = shutil.which("opencode"), shutil.which("codex")
    opencode = [opencode_path] if opencode_path else []
    codex = [codex_path] if codex_path else []
    gh = [shutil.which("gh")]
    try:
        task_document = load_task_document(args.tasks)
    except ValueError as error:
        sys.exit(str(error))
    tasks = validate_task_graph(task_document.get("tasks"))
    if args.only:
        try:
            requested = [task_id.strip() for task_id in args.only.split(",") if task_id.strip()]
            tasks = select_task_dependencies(tasks, requested)
        except ValueError as error:
            sys.exit(str(error))
    codex_enabled = bool(
        codex and os.environ.get("GITHUB_ACTIONS") == "true"
        and os.environ.get("NOVA_AUTOPILOT_ISOLATION") == "1"
        and os.environ.get("CODEX_AUTH_JSON")
    )
    chosen = args.models or os.environ.get("AUTOPILOT_MODELS")
    if chosen:
        requested = [item.strip() for item in chosen.split(",") if item.strip()]
        names, skipped = filter_model_selection(requested, codex_enabled=codex_enabled)
        if skipped:
            print(f"Skipping model IDs without an explicit free tier or Codex plan auth: {', '.join(skipped)}")
        names.extend(name for name in find_models([], repo, codex) if name not in names)
    else:
        names = find_models(opencode, repo, codex)
    print(f"{len(tasks)} tasks; models: {', '.join(names) or 'none'}")
    if not names:
        sys.exit("No authenticated model found. Configure OpenCode or Codex CLI credentials, or pass --models.")
    if args.dry_run:
        for task in tasks:
            print(f"  {task['id']:6} {task['title']}")
        return 0
    if run([*gh, "auth", "status"], repo)[0]:
        sys.exit("Run 'gh auth login' first.")

    pilot = Autopilot(repo, args.workdir, tasks, Models(names), opencode=opencode, codex=codex, gh=gh,
                      workers=args.workers, reviews=args.reviews, ci=args.ci,
                      max_minutes=args.max_minutes)
    if args.retry_blocked:
        for entry in pilot.state.values():
            if entry.get("status") == "blocked":
                entry.update(status="ready", rounds=0)
    pilot.sync_with_main()
    if not ready_tasks(tasks, pilot.state, {}):
        print("Nothing left to run.")
        return 0
    print("Checking that main passes before spending any model quota...", flush=True)
    broken = pilot.run_checks(pilot.new_worktree({"id": "preflight"}))
    if broken:
        sys.exit("main does not pass its checks on this machine:\n" + broken[0])
    for line in key_report():
        print(line, flush=True)
    working = pilot.usable_models(minimum=minimum_models)
    if len(working) < minimum_models:
        sys.exit(
            f"Need {minimum_models} usable models for one author and "
            f"{args.reviews} independent reviewers; found {len(working)}."
        )
    print(f"Working models: {', '.join(working)}", flush=True)
    state = pilot.run_all()
    for task in tasks:
        print(f"  {task['id']:6} {state.get(task['id'], {}).get('status', 'waiting')}")
    if not pilot.attempts:
        print("Tasks were ready but none was attempted; see the log above.")
        return 1
    # A run that merged nothing and gave up on something must not look green.
    blocked = any(entry.get("status") == "blocked" for entry in state.values())
    return 1 if blocked and not pilot.merged else 0


if __name__ == "__main__":
    sys.exit(main())
