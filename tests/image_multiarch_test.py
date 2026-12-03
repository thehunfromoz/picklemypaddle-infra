"""Tests for the multi-platform part of .github/workflows/image.yml (SCRUM-107).

The workflow's own shell is extracted from the YAML and run against a fake `docker`, so what is
tested is the code that runs in CI, not a copy of it.

    python3 -m unittest discover -s tests -p '*_test.py'
"""
import json
import os
import pathlib
import shutil
import stat
import subprocess
import tempfile
import unittest

import yaml

WORKFLOW = pathlib.Path(__file__).parent.parent / ".github" / "workflows" / "image.yml"
SHA = "a" * 40
REMOTE = "ghcr.io/thehunfromoz/picklemypaddle-site"
SMOKE = "picklemypaddle-site-smoke:test=ghcr.io/thehunfromoz/picklemypaddle-site-smoke"
EDITOR = "picklemypaddle-site-editor:test=ghcr.io/thehunfromoz/picklemypaddle-site-editor"
BUILDS = "picklemypaddle-site-smoke:test=tests/smoke/Dockerfile\npicklemypaddle-site-editor:test=Dockerfile.editor\n"

BOTH = {"manifests": [{"platform": {"os": "linux", "architecture": "amd64"}},
                      {"platform": {"os": "linux", "architecture": "arm64"}}]}
AMD_ONLY = {"manifests": [{"platform": {"os": "linux", "architecture": "amd64"}}]}

# `docker` on PATH: logs every call (one JSON array per line) and answers `imagetools inspect --raw`.
FAKE_DOCKER = """#!/usr/bin/env bash
python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "$@" >> "$FAKE_LOG"
if [ "$1 $2 $3" = "buildx imagetools inspect" ]; then
  [ -z "${FAKE_INSPECT_FAIL:-}" ] || { echo "not found" >&2; exit 1; }
  printf '%s' "$FAKE_INDEX"
fi
"""


def load():
    return yaml.safe_load(WORKFLOW.read_text())


def steps():
    return load()["jobs"]["image"]["steps"]


def step(prefix):
    found = [s for s in steps() if s.get("name", "").startswith(prefix)]
    assert len(found) == 1, f"expected one step starting {prefix!r}, found {len(found)}"
    return found[0]


class MultiPlatformStep(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        bindir = self.tmp / "bin"
        bindir.mkdir()
        fake = bindir / "docker"
        fake.write_text(FAKE_DOCKER)
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        self.log = self.tmp / "calls.log"
        self.log.touch()
        self.bindir = bindir
        self.run_block = step("Build every platform")["run"]

    def run_step(self, publish=False, platforms="linux/amd64,linux/arm64", builds=BUILDS,
                 extra=SMOKE, staging_extra=EDITOR, build_args="SITE_URL=https://example.test\n",
                 args_script="", index=BOTH, inspect_fail=False):
        env = {
            "PATH": f"{self.bindir}:{os.environ['PATH']}",
            "FAKE_LOG": str(self.log), "FAKE_INDEX": json.dumps(index),
            "PLATFORMS": platforms, "BUILD_ARGS": build_args, "BUILDS": builds,
            "ARGS_SCRIPT": args_script, "EXTRA": extra, "STAGING_EXTRA": staging_extra,
            "SHA": SHA, "CREATED": "2026-12-03T00:00:00Z", "REMOTE": REMOTE,
            "PUBLISH": "true" if publish else "false",
        }
        if inspect_fail:
            env["FAKE_INSPECT_FAIL"] = "1"
        return subprocess.run(["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", self.run_block],
                              env=env, cwd=self.tmp, capture_output=True, text=True)

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def builds_made(self):
        return [c for c in self.calls() if c[:2] == ["buildx", "build"]]

    # -- every platform is built on a pull request, and nothing is pushed ---------------------
    def test_pull_request_builds_each_platform_without_pushing(self):
        r = self.run_step(publish=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        built = self.builds_made()
        self.assertEqual(len(built), 3, "smoke, editor and the main image")
        for c in built:
            self.assertIn("linux/amd64,linux/arm64", c)
            self.assertNotIn("--push", c)
        self.assertFalse([c for c in self.calls() if "imagetools" in c], "nothing was pushed, so nothing to read back")

    # -- on main: extras first, then the main image; right tags; read back ---------------------
    def test_main_publishes_extras_first_then_main_with_the_right_tags(self):
        r = self.run_step(publish=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        built = self.builds_made()
        tags = [[built_arg for i, built_arg in enumerate(c) if c[i - 1] == "-t"] for c in built]
        self.assertEqual(tags[0], [f"ghcr.io/thehunfromoz/picklemypaddle-site-smoke:{SHA}"])
        self.assertEqual(tags[1], [f"ghcr.io/thehunfromoz/picklemypaddle-site-editor:{SHA}",
                                   "ghcr.io/thehunfromoz/picklemypaddle-site-editor:staging"])
        self.assertEqual(tags[2], [f"{REMOTE}:{SHA}", f"{REMOTE}:staging"])
        for c in built:
            self.assertIn("--push", c)
            self.assertIn("--provenance=false", c)
        read_back = [c[-1] for c in self.calls() if c[:3] == ["buildx", "imagetools", "inspect"]]
        self.assertEqual(read_back, [
            f"ghcr.io/thehunfromoz/picklemypaddle-site-smoke:{SHA}",
            f"ghcr.io/thehunfromoz/picklemypaddle-site-editor:{SHA}",
            "ghcr.io/thehunfromoz/picklemypaddle-site-editor:staging",
            f"{REMOTE}:{SHA}", f"{REMOTE}:staging"])

    def test_main_image_gets_git_sha_and_callers_build_args(self):
        self.run_step(publish=True)
        main = self.builds_made()[-1]
        self.assertIn(f"GIT_SHA={SHA}", main)
        self.assertIn("SITE_URL=https://example.test", main)
        self.assertIn("type=local,src=/tmp/buildx-cache", main)

    def test_extra_build_args_from_the_callers_script_apply_to_their_own_image_only(self):
        script = self.tmp / "args.sh"
        script.write_text("echo 'picklemypaddle-site-smoke:test PW_VERSION=1.64.1'\n"
                          "echo 'picklemypaddle-site-smoke:test AXE_VERSION=4.14.0'\n")
        self.run_step(publish=False, args_script=str(script))
        smoke, editor, main = self.builds_made()
        self.assertIn("PW_VERSION=1.64.1", smoke)
        self.assertIn("AXE_VERSION=4.14.0", smoke)
        self.assertNotIn("PW_VERSION=1.64.1", editor)
        self.assertNotIn("PW_VERSION=1.64.1", main)
        self.assertIn("tests/smoke/Dockerfile", smoke)
        self.assertIn("Dockerfile.editor", editor)

    # -- a platform missing on GHCR fails the job --------------------------------------------
    def test_fails_when_a_platform_is_missing_from_what_ghcr_returns(self):
        r = self.run_step(publish=True, index=AMD_ONLY)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("has no linux/arm64 image", r.stdout)

    def test_fails_when_the_pushed_image_cannot_be_read_back(self):
        r = self.run_step(publish=True, inspect_fail=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("doesn't have it", r.stdout)

    # -- input checks --------------------------------------------------------------------------
    def test_fails_when_an_extra_image_has_no_dockerfile_line(self):
        r = self.run_step(builds="picklemypaddle-site-smoke:test=tests/smoke/Dockerfile\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no line for picklemypaddle-site-editor:test", r.stdout)

    def test_fails_without_amd64_because_that_is_the_tested_image(self):
        r = self.run_step(platforms="linux/arm64,linux/riscv64")
        self.assertNotEqual(r.returncode, 0)
        r = self.run_step(platforms="linux/arm64,linux/amd64,linux/riscv64")
        self.assertIn("unsupported platform 'linux/riscv64'", r.stdout)

    def test_fails_when_amd64_is_missing_from_the_list(self):
        r = self.run_step(platforms="linux/arm64,linux/arm64")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("linux/amd64 must be listed", r.stdout)


class WorkflowWiring(unittest.TestCase):
    """The default stays amd64-only: callers that don't opt in see no change."""

    def test_default_is_amd64_only(self):
        self.assertEqual(load()[True]["workflow_call"]["inputs"]["platforms"]["default"], "linux/amd64")

    def test_the_multi_platform_step_only_runs_when_asked_for(self):
        self.assertEqual(step("Build every platform")["if"], "contains(inputs.platforms, ',')")

    def test_the_single_platform_publish_is_skipped_when_multi_platform_is_on(self):
        cond = step("Publish (extra images first")["if"]
        self.assertIn("env.PUBLISH == 'true'", cond)
        self.assertIn("!contains(inputs.platforms, ',')", cond)

    def test_emulation_and_the_layer_cache_are_only_set_up_for_multi_platform(self):
        self.assertEqual(step("Emulation for the arm64 build")["if"], "contains(inputs.platforms, ',')")
        build = [s for s in steps() if str(s.get("uses", "")).startswith("docker/build-push-action")][0]
        self.assertIn("contains(inputs.platforms, ',')", build["with"]["cache-to"])

    def test_the_multi_platform_step_comes_after_the_tests_and_scan_and_the_login(self):
        names = [s.get("name", "") for s in steps()]
        multi = next(i for i, n in enumerate(names) if n.startswith("Build every platform"))
        self.assertGreater(multi, next(i for i, n in enumerate(names) if n.startswith("Container tests")))
        self.assertGreater(multi, next(i for i, n in enumerate(names) if n.startswith("Scan image")))
        self.assertGreater(multi, next(i for i, n in enumerate(names) if n.startswith("Log in to GHCR")))


if __name__ == "__main__":
    unittest.main()
