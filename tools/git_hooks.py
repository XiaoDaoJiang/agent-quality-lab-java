"""Run existing quality tasks against the exact Git objects being committed or pushed."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid


TASKS = {"pre-commit": ("verify",), "pre-push": ("config:check", "matrix")}
HOOKS = "tools/git-hooks"


def git(root, *arguments, env=None):
    return subprocess.check_output(["git", "-C", str(root), *arguments], env=env,
                                   stderr=subprocess.PIPE, text=True).strip()


def clean_git_environment(root):
    names = git(root, "rev-parse", "--local-env-vars").splitlines()
    return {key: value for key, value in os.environ.items()
            if key not in names and not key.startswith("GIT_CONFIG_")}


def push_commits(root, lines):
    commits = []
    for line in lines.splitlines():
        fields = line.split()
        if len(fields) != 4 or not all(re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", fields[i])
                                       for i in (1, 3)):
            raise RuntimeError("Malformed pre-push input; expected four fields and full object IDs")
        oid = fields[1]
        if not oid.strip("0"):
            continue
        commit = git(root, "rev-parse", "--verify", oid + "^{commit}")
        if commit not in commits:
            commits.append(commit)
    return commits


def install(root):
    current = subprocess.run(["git", "-C", str(root), "config", "--get", "core.hooksPath"],
                             capture_output=True, text=True, check=False)
    if current.returncode not in (0, 1):
        raise RuntimeError("Cannot read core.hooksPath")
    if current.returncode == 0:
        existing = Path(current.stdout.strip())
        existing = existing if existing.is_absolute() else root / existing
        if existing.resolve() != (root / HOOKS).resolve():
            raise RuntimeError("Existing core.hooksPath was preserved; integrate its hooks manually")
    else:
        directory = Path(git(root, "rev-parse", "--git-path", "hooks"))
        directory = directory if directory.is_absolute() else root / directory
        if directory.exists() and any(not path.name.endswith(".sample") for path in directory.iterdir()):
            raise RuntimeError("Existing Git hooks were preserved; integrate them manually")
    for name in TASKS:
        path = root / HOOKS / name
        if not path.is_file():
            raise RuntimeError("Missing managed hook: " + name)
        path.chmod(path.stat().st_mode | 0o111)
    git(root, "config", "--local", "core.hooksPath", HOOKS)
    print("Installed repository-local hooks: " + HOOKS)


def copy_local_config(root, snapshot, env):
    hashes = {}
    files = sorted(set(root.glob("mise*.local.toml")) | set(root.glob("mise*.local.lock")))
    for source in files:
        name = source.name
        if git(snapshot, "ls-files", "--", name, env=env):
            raise RuntimeError("Local mise configuration is tracked in the checked tree: " + name)
        if source.is_symlink() or not source.is_file():
            raise RuntimeError("Local mise configuration must be a regular file: " + name)
        shutil.copy2(source, snapshot / name)
        hashes[name] = hashlib.sha256(source.read_bytes()).hexdigest()
    return hashes


def preserve_reports(snapshot, destination):
    paths = [".lab/runs", "target/lab-summary.json", "target/smoke",
             "target/fixture-checkstyle/target/checkstyle-result.xml"]
    paths.append("domain-core/target/spotbugsXml.xml")
    for module in ("domain-core", "app"):
        paths.extend(module + "/target/" + name for name in (
            "checkstyle-result.xml", "quality-summary.json", "pmd.xml", "surefire-reports", "site/jacoco"))
    for relative in paths:
        source = snapshot / relative
        target = destination / relative
        if source.is_dir():
            shutil.copytree(source, target)
        elif source.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)


def run_tasks(snapshot, tasks, record, log, env):
    mise = shutil.which("mise")
    if not mise:
        raise RuntimeError("mise is required; install the repository's locked toolchain first")
    for task in tasks:
        command = [mise, "run", task]
        print("Git quality hook running mise run " + task, flush=True)
        log.write("RUN " + json.dumps(command) + "\n")
        log.flush()
        code = subprocess.run(command, cwd=snapshot, env=env, stdout=log,
                              stderr=subprocess.STDOUT, check=False).returncode
        record["commands"].append({"command": command, "exitCode": code})
        if code:
            return code
    return 0


def run_hook(root, event, lines=""):
    evidence = root / ".lab/hook-runs" / uuid.uuid4().hex
    evidence.mkdir(parents=True)
    manifest = {"event": event, "tasks": list(TASKS[event]), "snapshots": [], "exitCode": 1}
    print("Git quality evidence: " + str(evidence), flush=True)
    with (evidence / "raw.log").open("w", encoding="utf-8") as log:
        try:
            if event == "pre-commit":
                targets = [(git(root, "write-tree"), None)]
            else:
                targets = [(git(root, "rev-parse", commit + "^{tree}"), commit)
                           for commit in push_commits(root, lines)]
            env = clean_git_environment(root)
            for tree, commit in targets:
                record = {"tree": tree, "commit": commit, "commands": []}
                manifest["snapshots"].append(record)
                with tempfile.TemporaryDirectory(prefix="agentlab-hook-") as folder:
                    snapshot = Path(folder) / "repo"
                    subprocess.run(["git", "clone", "--shared", "--no-checkout", str(root), str(snapshot)],
                                   env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
                    git(snapshot, "config", "core.hooksPath", str(snapshot / ".disabled-hooks"), env=env)
                    if commit:
                        git(snapshot, "update-ref", "--no-deref", "HEAD", commit, env=env)
                    git(snapshot, "read-tree", tree, env=env)
                    git(snapshot, "checkout-index", "--all", "--force", env=env)
                    record["localConfigSha256"] = copy_local_config(root, snapshot, env)
                    try:
                        code = run_tasks(snapshot, TASKS[event], record, log, env)
                    finally:
                        preserve_reports(snapshot, evidence / str(len(manifest["snapshots"])))
                    if code:
                        manifest["exitCode"] = code
                        return code
            if event == "pre-commit" and git(root, "write-tree") != targets[0][0]:
                raise RuntimeError("The Git index changed during verification; retry the commit")
            manifest["exitCode"] = 0
            return 0
        except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
            message = str(error)
            if isinstance(error, subprocess.CalledProcessError) and error.stderr:
                message += "\n" + error.stderr
            manifest["error"] = message
            log.write(message + "\n")
            print("Git quality hook failed. See " + str(evidence / "raw.log"), file=sys.stderr)
            return 1
        finally:
            (evidence / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("event", choices=("install", *TASKS))
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if args.event != "install":
        return run_hook(root, args.event, sys.stdin.read() if args.event == "pre-push" else "")
    try:
        install(root)
        return 0
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print("Git hook installation failed: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
