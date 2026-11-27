"""Exercise deployment preflight locally without Docker or an SSH connection."""

import copy
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml


class DeploymentPreflightTest(unittest.TestCase):
    def test_wrappers_only_invoke_the_app_playbook(self):
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            executable = root / "ansible-playbook"
            executable.write_text('#!/bin/sh\nprintf "%s\\n" "$PWD" "$@" > "$CALL_ARGS"\n')
            executable.chmod(0o700)
            output = root / "args.txt"
            env = {**os.environ, "PATH": f"{root}:{os.environ['PATH']}", "CALL_ARGS": str(output)}
            for name in ["deploy-app.sh", "deploy-with-ssl.sh"]:
                with self.subTest(wrapper=name):
                    result = subprocess.run(["bash", str(source / name)], env=env, capture_output=True)
                    self.assertNotEqual(result.returncode, 0)
                    result = subprocess.run(
                        ["bash", str(source / name), "v1.2.3", "--syntax-check"],
                        cwd=root, env=env, capture_output=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(output.read_text().splitlines(), [
                        str(source), "-i", "inventory.ini", "app-deployment-playbook.yml",
                        "-e", "deploy_version=v1.2.3", "--syntax-check",
                    ])

    def run_preflight(self, *, updates=None, mode=0o600, version=None, exists=True):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            values = {
                "AUTH_SECRET": "test-session-secret-" + "x" * 40,
                "AUTH_URL": "https://datablox.erdd.org",
                "AUTH0_CLIENT_ID": "test-client-id",
                "AUTH0_CLIENT_SECRET": "test-client-secret",
                "AUTH0_ISSUER": "https://adb.jp.auth0.com",
                "AUTH0_AUDIENCE": "https://datablox.sapalo.dev",
            }
            values.update(updates or {})
            env_file = root / "frontend.env"
            if exists:
                env_file.write_text("".join(f"{k}={v}\n" for k, v in values.items()))
                env_file.chmod(mode)
            source = Path(__file__).resolve().parents[1] / "app-deployment-playbook.yml"
            play = copy.deepcopy(yaml.safe_load(source.read_text())[0])
            play.update(hosts="localhost", gather_facts=False, tasks=[])
            play["vars"].update(
                app_env_file=str(env_file),
                domain="datablox.erdd.org",
                deploy_version=version or "sha-" + "a" * 40,
            )
            playbook = root / "preflight.yml"
            playbook.write_text(yaml.safe_dump([play]))
            result = subprocess.run(
                ["ansible-playbook", "-i", "localhost,", "-c", "local", str(playbook)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertNotIn(values["AUTH_SECRET"], result.stdout + result.stderr)
            self.assertNotIn(values["AUTH0_CLIENT_SECRET"], result.stdout + result.stderr)
            return result

    def test_valid_private_configuration(self):
        result = self.run_preflight()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_invalid_configuration_fails_before_deployment(self):
        for kwargs in [
            {"exists": False},
            {"mode": 0o644},
            {"version": "latest"},
            {"updates": {"AUTH0_AUDIENCE": ""}},
            {"updates": {"AUTH0_AUDIENCE": "https://api.sapalo.dev"}},
            {"updates": {"AUTH0_CLIENT_SECRET": "your-client-secret"}},
            {"updates": {"AUTH_SECRET": "short"}},
            {"updates": {"AUTH_URL": "https://adb.sapalo.dev"}},
            {"updates": {"AUTH0_ISSUER": "https://untrusted.example"}},
            {"updates": {"AUTH0_AUDIENCE": "https://datablox.sapalo.dev\nAUTH0_AUDIENCE="}},
        ]:
            with self.subTest(kwargs=kwargs):
                result = self.run_preflight(**kwargs)
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
