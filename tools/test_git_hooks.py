import json
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import git_hooks


class GitHooksTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(prefix="agentlab-hook-test-")
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name) / "source"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Hook Test")
        self.git("config", "user.email", "hook-test@example.invalid")
        (self.root / ".gitignore").write_bytes(b".lab/\nmise*.local.toml\nmise*.local.lock\n")
        (self.root / "code.txt").write_bytes(b"good\n")
        self.git("add", ".")
        self.commit()
        self.seen = []

    def git(self, *arguments, env=None):
        return git_hooks.git(self.root, *arguments, env=env)

    def commit(self):
        self.git("-c", "core.hooksPath=" + str(self.root / "no-hooks"), "commit", "-qm", "test")
        return self.git("rev-parse", "HEAD")

    def run_tasks(self, snapshot, tasks, record, log, env):
        self.assertNotIn("GIT_INDEX_FILE", env)
        self.assertNotIn("GIT_DIR", env)
        self.seen.append(((snapshot / "code.txt").read_text().strip(), tuple(tasks), snapshot))
        report = snapshot / ".lab/runs/test/command-evidence.jsonl"
        report.parent.mkdir(parents=True)
        report.write_bytes(b'{"exitCode": 0}\n')
        return 7 if self.seen[-1][0] == "bad" else 0

    def run_hook(self, event="pre-commit", lines=""):
        with patch("git_hooks.run_tasks", side_effect=self.run_tasks):
            return git_hooks.run_hook(self.root, event, lines)

    def manifests(self):
        return [json.loads(path.read_text()) for path in (self.root / ".lab/hook-runs").glob("*/manifest.json")]

    def test_bad_index_is_rejected_even_when_worktree_is_good(self):
        (self.root / "code.txt").write_bytes(b"bad\n")
        self.git("add", "code.txt")
        tree = self.git("write-tree")
        (self.root / "code.txt").write_bytes(b"good\n")
        self.assertEqual(7, self.run_hook())
        self.assertEqual(tree, self.git("write-tree"))
        self.assertEqual(b"good\n", (self.root / "code.txt").read_bytes())
        self.assertEqual(tree, self.manifests()[0]["snapshots"][0]["tree"])
        self.assertEqual(7, self.manifests()[0]["exitCode"])

    def test_good_index_ignores_bad_worktree_and_untracked_files(self):
        (self.root / "code.txt").write_bytes(b"bad\n")
        (self.root / "untracked.txt").write_bytes(b"keep\n")
        self.assertEqual(0, self.run_hook())
        self.assertEqual("good", self.seen[0][0])
        self.assertEqual(("verify",), self.seen[0][1])
        self.assertEqual(b"bad\n", (self.root / "code.txt").read_bytes())
        self.assertTrue((self.root / "untracked.txt").is_file())
        self.assertFalse(self.seen[0][2].exists())
        self.assertTrue(list((self.root / ".lab/hook-runs").glob("*/1/.lab/runs/test/command-evidence.jsonl")))

    def test_push_checks_non_head_commit_and_deduplicates_refs(self):
        good = self.git("rev-parse", "HEAD")
        (self.root / "code.txt").write_bytes(b"bad\n")
        self.git("add", "code.txt")
        self.commit()
        line = "refs/heads/old " + good + " refs/heads/old " + "0" * 40 + "\n"
        self.assertEqual(0, self.run_hook("pre-push", line + line))
        self.assertEqual(1, len(self.seen))
        self.assertEqual(("good", ("config:check", "matrix")), self.seen[0][:2])
        self.assertEqual(good, self.manifests()[0]["snapshots"][0]["commit"])

    def test_push_failure_stops_before_later_refs(self):
        good = self.git("rev-parse", "HEAD")
        (self.root / "code.txt").write_bytes(b"bad\n")
        self.git("add", "code.txt")
        bad = self.commit()
        lines = "\n".join("refs/heads/x " + oid + " refs/heads/x " + "0" * 40 for oid in (bad, good))
        self.assertEqual(7, self.run_hook("pre-push", lines))
        self.assertEqual(["bad"], [item[0] for item in self.seen])

    def test_push_deletions_need_no_build_but_malformed_input_fails(self):
        self.assertEqual(0, self.run_hook("pre-push", "(delete) " + "0" * 40 + " refs/heads/x " + "a" * 40))
        self.assertEqual([], self.seen)
        for line in ("missing fields", "x not-an-oid x " + "0" * 40, "x " + "a" * 40 + " x z"):
            with self.subTest(line=line):
                self.assertEqual(1, self.run_hook("pre-push", line))

    def test_annotated_tags_peel_to_commits_and_blob_targets_fail(self):
        commit = self.git("rev-parse", "HEAD")
        self.git("tag", "-am", "tag", "test-tag")
        tag = self.git("rev-parse", "test-tag")
        line = "refs/tags/t " + tag + " refs/tags/t " + "0" * 40
        self.assertEqual([commit], git_hooks.push_commits(self.root, line))
        blob = self.git("rev-parse", "HEAD:code.txt")
        self.assertEqual(1, self.run_hook("pre-push", "x " + blob + " x " + "0" * 40))

    def test_alternate_index_is_honored_and_snapshot_git_is_isolated(self):
        index = self.root / "alternate-index"
        env = dict(os.environ, GIT_INDEX_FILE=str(index), GIT_DIR=str(self.root / ".git"))
        self.git("read-tree", "HEAD", env=env)
        (self.root / "code.txt").write_bytes(b"bad\n")
        self.git("add", "code.txt", env=env)
        original = self.git("write-tree")
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(7, self.run_hook())
        self.assertEqual(original, self.git("write-tree"))

    def test_index_mutation_during_verification_is_rejected(self):
        def mutate(snapshot, tasks, record, log, env):
            (self.root / "code.txt").write_bytes(b"changed\n")
            self.git("add", "code.txt")
            return 0
        with patch("git_hooks.run_tasks", side_effect=mutate):
            self.assertEqual(1, git_hooks.run_hook(self.root, "pre-commit"))
        self.assertIn("index changed", self.manifests()[0]["error"])

    def test_first_commit_tree_is_supported(self):
        self.git("update-ref", "-d", "HEAD")
        self.assertEqual(0, self.run_hook())
        self.assertEqual("good", self.seen[0][0])

    def test_local_toolchain_config_is_copied_and_hashed(self):
        content = b'[env]\nLAB_EXPECTED_PYTHON="3.12"\n'
        (self.root / "mise.local.toml").write_bytes(content)
        def inspect(snapshot, tasks, record, log, env):
            self.assertEqual(content, (snapshot / "mise.local.toml").read_bytes())
            return 0
        with patch("git_hooks.run_tasks", side_effect=inspect):
            self.assertEqual(0, git_hooks.run_hook(self.root, "pre-commit"))
        self.assertEqual(64, len(self.manifests()[0]["snapshots"][0]["localConfigSha256"]["mise.local.toml"]))

    def test_tracked_local_config_cannot_be_replaced_by_worktree_config(self):
        (self.root / "mise.local.toml").write_bytes(b"staged config\n")
        self.git("add", "-f", "mise.local.toml")
        (self.root / "mise.local.toml").write_bytes(b"worktree config\n")
        self.assertEqual(1, self.run_hook())
        self.assertEqual([], self.seen)
        self.assertIn("tracked in the checked tree", self.manifests()[0]["error"])

    def test_task_failure_keeps_exit_code_and_does_not_run_matrix(self):
        record = {"commands": []}
        with patch("git_hooks.shutil.which", return_value="mise-test"), patch(
                "git_hooks.subprocess.run", return_value=subprocess.CompletedProcess([], 9)) as execute:
            code = git_hooks.run_tasks(self.root, ("config:check", "matrix"), record, io.StringIO(), {})
        self.assertEqual(9, code)
        self.assertEqual(1, execute.call_count)
        self.assertEqual(["mise-test", "run", "config:check"], execute.call_args.args[0])
        self.assertEqual(9, record["commands"][0]["exitCode"])

    def test_installer_preserves_existing_hooks_and_is_idempotent(self):
        hooks = self.root / git_hooks.HOOKS
        hooks.mkdir(parents=True)
        for name in ("pre-commit", "pre-push"):
            (hooks / name).write_bytes(b"#!/bin/sh\nexit 0\n")
        custom = self.root / ".git/hooks/commit-msg"
        custom.write_bytes(b"#!/bin/sh\nexit 0\n")
        with self.assertRaisesRegex(RuntimeError, "Existing Git hooks"):
            git_hooks.install(self.root)
        custom.unlink()
        self.git("config", "core.hooksPath", "custom-hooks")
        with self.assertRaisesRegex(RuntimeError, "Existing core.hooksPath"):
            git_hooks.install(self.root)
        self.assertEqual("custom-hooks", self.git("config", "--get", "core.hooksPath"))
        self.git("config", "--unset", "core.hooksPath")
        git_hooks.install(self.root)
        git_hooks.install(self.root)
        self.assertEqual("tools/git-hooks", self.git("config", "--local", "--get", "core.hooksPath"))


if __name__ == "__main__":
    unittest.main()
