"""Tests for the multi-platform part of .github/workflows/image.yml (SCRUM-107), the arm64 scan and
the prune of SHA tags and unused untagged versions (SCRUM-110).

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



class Arm64ScanSteps(unittest.TestCase):
    """SCRUM-110: the arm64 variant is built with the main image's arguments and scanned before any push."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        bindir = self.tmp / "bin"
        bindir.mkdir()
        fake = bindir / "docker"
        fake.write_text(FAKE_DOCKER)
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        self.bindir, self.log = bindir, self.tmp / "calls.log"
        self.log.touch()

    def run_block(self, block, **extra):
        env = {"PATH": f"{self.bindir}:{os.environ['PATH']}", "FAKE_LOG": str(self.log), "FAKE_INDEX": json.dumps(BOTH),
               "SHA": SHA, "CREATED": "2026-12-03T00:00:00Z", "REMOTE": REMOTE, "BUILD_ARGS": "SITE_URL=https://example.test\n",
               **extra}
        return subprocess.run(["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", block],
                              env=env, cwd=self.tmp, capture_output=True, text=True)

    def builds(self):
        return [json.loads(l) for l in self.log.read_text().splitlines() if json.loads(l)[:2] == ["buildx", "build"]]

    @staticmethod
    def build_args(call):
        return [call[i + 1] for i, a in enumerate(call) if a == "--build-arg"]

    def test_exports_only_arm64_as_an_archive_and_pushes_nothing(self):
        r = self.run_block(step("Build the arm64 image for its scan")["run"])
        self.assertEqual(r.returncode, 0, r.stderr)
        [call] = self.builds()
        self.assertEqual(call[call.index("--platform") + 1], "linux/arm64")
        self.assertEqual(call[call.index("-o") + 1], "type=docker,dest=/tmp/arm64-image.tar")  # Trivy --input reads a docker archive, not an OCI tarball
        self.assertNotIn("--push", call)

    def test_the_scanned_arm64_image_has_the_same_build_arguments_as_the_published_one(self):
        self.run_block(step("Build the arm64 image for its scan")["run"])
        self.run_block(step("Build every platform")["run"], PLATFORMS="linux/amd64,linux/arm64", BUILDS="", EXTRA="",
                       STAGING_EXTRA="", ARGS_SCRIPT="", PUBLISH="false")
        scanned, published = self.builds()
        self.assertEqual(self.build_args(scanned), ["GIT_SHA=" + SHA, "SITE_URL=https://example.test"])
        self.assertEqual(self.build_args(scanned), self.build_args(published))

    def test_a_finding_is_reported_as_an_arm64_error(self):
        (self.tmp / "trivy-arm64.txt").write_text("Total: 1 (HIGH: 1, CRITICAL: 0)\nlodash | CVE-2021-23337 | HIGH\n")
        r = self.run_block(step("Report arm64 vulnerability findings")["run"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("::error title=trivy (arm64)::Total: 1 (HIGH: 1, CRITICAL: 0)%0Alodash | CVE-2021-23337 | HIGH", r.stdout)

    def test_the_arm64_build_gets_the_same_inputs_as_the_published_build(self):
        arm, multi = step("Build the arm64 image for its scan")["env"], step("Build every platform")["env"]
        for k in ("BUILD_ARGS", "SHA", "CREATED"):
            self.assertEqual(arm[k], multi[k], k)

    def test_a_scan_that_did_not_run_is_reported_too(self):
        for name, title in (("Report arm64 vulnerability findings", "trivy (arm64)"), ("Report vulnerability findings", "trivy")):
            r = self.run_block(step(name)["run"])
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(f"::error title={title}::the scan did not run", r.stdout)

    def test_the_scan_reads_the_archive_with_the_amd64_settings(self):
        arm, amd = step("Scan the arm64 image")["with"], step("Scan image for vulnerabilities")["with"]
        self.assertEqual(arm["input"], "/tmp/arm64-image.tar")
        for k in ("severity", "ignore-unfixed", "exit-code"):
            self.assertEqual(arm[k], amd[k], k)

    def test_runs_only_when_arm64_is_listed(self):
        for name in ("Build the arm64 image for its scan", "Scan the arm64 image"):
            self.assertEqual(step(name)["if"], "contains(inputs.platforms, 'linux/arm64')")
        self.assertEqual(step("Report arm64")["if"], "failure() && steps.scan-arm64.outcome == 'failure'")
        self.assertEqual(step("Report vulnerability findings")["if"], "failure() && steps.scan.outcome == 'failure'")

    def test_the_scan_comes_before_anything_is_pushed(self):
        names = [s.get("name", "") for s in steps()]
        scan = next(i for i, n in enumerate(names) if n.startswith("Scan the arm64 image"))
        self.assertLess(scan, next(i for i, n in enumerate(names) if n.startswith("Log in to GHCR")))
        self.assertLess(scan, next(i for i, n in enumerate(names) if n.startswith("Build every platform")))


# `gh` on PATH: answers the versions list from $FAKE_VERSIONS/<pkg>.json (one page), logs DELETEs,
# and fails a DELETE whose id is in $FAKE_DELETE_FAIL or a list for a package in $FAKE_LIST_FAIL.
FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
if "-X" in a and a[a.index("-X") + 1] == "DELETE":
    vid = a[-1].rsplit("/", 1)[1]
    if vid in os.environ.get("FAKE_DELETE_FAIL", "").split(","):
        sys.exit(1)
    open(os.environ["FAKE_DELETED"], "a").write(a[-1] + "\\n")
    sys.exit(0)
path = next(x for x in a if x.startswith("/users/"))
pkg = path.split("/")[5]
if pkg in os.environ.get("FAKE_LIST_FAIL", "").split(","):
    sys.exit(1)
for v in json.load(open(os.path.join(os.environ["FAKE_VERSIONS"], pkg + ".json"))):
    print(json.dumps(v))
"""

# `docker` on PATH for the prune: `buildx imagetools inspect --raw <repo>@<digest>` answers the
# children listed in $FAKE_INDEXES ({digest: [child digests]}); a digest in $FAKE_INSPECT_FAIL fails,
# and so does a digest asked for in a repository that doesn't hold it ($FAKE_VERSIONS/<pkg>.json).
FAKE_DOCKER_INDEX = """#!/usr/bin/env python3
import json, os, sys
repo, digest = sys.argv[-1].rsplit("@", 1)
if digest in os.environ.get("FAKE_INSPECT_FAIL", "").split(","):
    sys.exit(1)
pkg = repo.rsplit("/", 1)[1]
held = json.load(open(os.path.join(os.environ["FAKE_VERSIONS"], pkg + ".json")))
if digest not in [v["name"] for v in held]:
    print(f"{repo}@{digest}: not found", file=sys.stderr)
    sys.exit(1)
children = json.loads(os.environ["FAKE_INDEXES"]).get(digest)
print(json.dumps({"manifests": [{"digest": c} for c in children]} if children is not None else {"config": {}}))
"""

OLD = "2026-11-01T00:00:00Z"


def version(vid, digest, tags=(), created=OLD):
    return {"id": vid, "name": digest, "created_at": created, "metadata": {"container": {"tags": list(tags)}}}


def sha_tag(n):
    return f"{n:040x}"


class PruneStep(unittest.TestCase):
    """SCRUM-110: SHA tags beyond the newest KEEP, then untagged versions no tagged image uses."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        bindir = self.tmp / "bin"
        bindir.mkdir()
        for name, body in (("gh", FAKE_GH), ("docker", FAKE_DOCKER_INDEX)):
            f = bindir / name
            f.write_text(body)
            f.chmod(f.stat().st_mode | stat.S_IEXEC)
        self.bindir = bindir
        self.versions = self.tmp / "versions"
        self.versions.mkdir()
        self.deleted = self.tmp / "deleted.log"
        self.deleted.touch()

    def run_prune(self, packages, indexes, keep=1, dry=False, extra="", **fail):
        for pkg, vs in packages.items():
            (self.versions / f"{pkg}.json").write_text(json.dumps(vs))
        env = {"PATH": f"{self.bindir}:{os.environ['PATH']}", "FAKE_VERSIONS": str(self.versions),
               "FAKE_DELETED": str(self.deleted), "FAKE_INDEXES": json.dumps(indexes),
               "GITHUB_REPOSITORY_OWNER": "thehunfromoz", "REMOTE": REMOTE, "EXTRA": extra,
               "KEEP": str(keep), "DRY_RUN": "true" if dry else "false",
               **{f"FAKE_{k.upper()}": v for k, v in fail.items()}}
        r = subprocess.run(["python3", "-c", step("Prune old SHA tags")["run"]], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def deleted_ids(self):
        return sorted(int(l.rsplit("/", 1)[1]) for l in self.deleted.read_text().splitlines())

    def site(self):
        """:staging (index 1 → a1, a2), two kept SHAs, an older SHA (index 4 → d1, d2), a release, orphans."""
        now = "2099-01-01T00:00:00Z"
        vs = [
            version(1, "sha256:i1", ["staging", sha_tag(1)], "2026-12-10T00:00:00Z"),
            version(2, "sha256:i2", [sha_tag(2)], "2026-12-09T00:00:00Z"),
            version(3, "sha256:i3", ["v1.2.0"], "2026-11-05T00:00:00Z"),
            version(4, "sha256:i4", [sha_tag(4)], "2026-11-02T00:00:00Z"),
            version(11, "sha256:a1"), version(12, "sha256:a2"),
            version(21, "sha256:b1"), version(22, "sha256:b2"),
            version(31, "sha256:r1"), version(32, "sha256:r2"),
            version(41, "sha256:d1"), version(42, "sha256:d2"),
            version(90, "sha256:orphan"),
            version(91, "sha256:young", created=now),
        ]
        idx = {"sha256:i1": ["sha256:a1", "sha256:a2"], "sha256:i2": ["sha256:b1", "sha256:b2"],
               "sha256:i3": ["sha256:r1", "sha256:r2"], "sha256:i4": ["sha256:d1", "sha256:d2"]}
        return {"picklemypaddle-site": vs}, idx

    def test_deletes_old_sha_tags_and_untagged_versions_nothing_uses(self):
        pk, idx = self.site()
        self.run_prune(pk, idx, keep=1)
        # :staging also has a SHA tag, so it is not SHA-only; 4 is the second SHA-only image; its parts d1, d2 and the old orphan go with it.
        self.assertEqual(self.deleted_ids(), [4, 41, 42, 90])

    def test_keeps_the_parts_of_staging_kept_shas_and_releases(self):
        pk, idx = self.site()
        self.run_prune(pk, idx, keep=1)
        for kept in (1, 2, 3, 11, 12, 21, 22, 31, 32):
            self.assertNotIn(kept, self.deleted_ids())

    def test_keeps_an_unused_untagged_version_under_24_hours_old(self):
        pk, idx = self.site()
        self.run_prune(pk, idx, keep=1)
        self.assertNotIn(91, self.deleted_ids())

    def test_deletes_no_untagged_version_when_a_tagged_image_cannot_be_read(self):
        pk, idx = self.site()
        r = self.run_prune(pk, idx, keep=1, inspect_fail="sha256:i3")
        self.assertEqual(self.deleted_ids(), [], "nothing at all: an unread image might list a SHA version")
        self.assertIn("could not read every tagged picklemypaddle-site image: nothing pruned", r.stdout)

    def test_a_failed_sha_delete_keeps_that_images_parts(self):
        pk, idx = self.site()
        self.run_prune(pk, idx, keep=1, delete_fail="4")
        self.assertEqual(self.deleted_ids(), [90])

    def test_never_deletes_a_sha_version_a_release_lists(self):
        """A release re-tag of a single-platform image is an index whose one part is the commit's own
        (SHA-only) version: v0.1.0 lost its image when that version fell out of the newest SHA tags."""
        pk, idx = self.site()
        pk["picklemypaddle-site"].append(version(5, "sha256:rel", ["v0.1.0"], "2026-10-08T00:00:00Z"))
        idx["sha256:rel"] = ["sha256:i4"]  # v0.1.0 lists the old SHA image itself
        self.run_prune(pk, idx, keep=1)
        self.assertNotIn(4, self.deleted_ids())
        self.assertNotIn(41, self.deleted_ids(), "and so its parts stay")
        self.assertEqual(self.deleted_ids(), [90])

    def test_never_deletes_a_sha_version_staging_lists(self):
        pk, idx = self.site()
        idx["sha256:i1"] = ["sha256:a1", "sha256:a2", "sha256:i4"]
        self.run_prune(pk, idx, keep=1)
        self.assertNotIn(4, self.deleted_ids())

    def test_dry_run_deletes_nothing_and_lists_what_it_would(self):
        pk, idx = self.site()
        r = self.run_prune(pk, idx, keep=1, dry=True)
        self.assertEqual(self.deleted_ids(), [])
        self.assertEqual(r.stdout.count("::notice title=prune (dry run)::would delete"), 4)

    def test_every_extra_package_is_pruned_and_an_unlisted_one_is_skipped(self):
        pk, idx = self.site()
        pk["picklemypaddle-site-smoke"] = [version(5, "sha256:s5", [sha_tag(5)]), version(95, "sha256:sorphan")]
        r = self.run_prune(pk, idx, keep=1, extra=SMOKE + "\n" + EDITOR + "\n", list_fail="picklemypaddle-site-editor")
        self.assertIn(95, self.deleted_ids())
        self.assertIn("could not list picklemypaddle-site-editor: nothing pruned", r.stdout)

    def test_extra_packages_are_read_in_their_own_repository(self):
        pk, idx = self.site()
        pk["picklemypaddle-site-smoke"] = [version(5, "sha256:s5", ["staging", sha_tag(5)]), version(51, "sha256:s51"), version(95, "sha256:sorphan")]
        idx["sha256:s5"] = ["sha256:s51"]
        r = self.run_prune(pk, idx, keep=1, extra=SMOKE + "\n")
        self.assertNotIn("could not read", r.stdout)
        self.assertIn(95, self.deleted_ids())
        self.assertNotIn(51, self.deleted_ids())

    def test_a_failure_on_the_first_package_does_not_stop_the_others(self):
        pk, idx = self.site()
        pk["picklemypaddle-site-smoke"] = [version(5, "sha256:s5", [sha_tag(5)]), version(95, "sha256:sorphan")]
        r = self.run_prune(pk, idx, keep=1, extra=SMOKE + "\n", list_fail="picklemypaddle-site")
        self.assertIn("could not list picklemypaddle-site: nothing pruned", r.stdout)
        self.assertEqual(self.deleted_ids(), [95])
        self.deleted.write_text("")
        r = self.run_prune(pk, idx, keep=1, extra=SMOKE + "\n", inspect_fail="sha256:i1")
        self.assertIn(95, self.deleted_ids())
        self.assertNotIn(4, self.deleted_ids())

    def test_keeps_the_newest_sha_tags_whatever_order_github_lists_them_in(self):
        pk, idx = self.site()
        pk["picklemypaddle-site"] = list(reversed(pk["picklemypaddle-site"]))
        self.run_prune(pk, idx, keep=1)
        self.assertEqual(self.deleted_ids(), [4, 41, 42, 90])

    def test_an_unreadable_answer_also_fails_closed(self):
        pk, idx = self.site()
        idx["sha256:i2"] = None  # answers {"config": {}}: fine, no children
        r = self.run_prune(pk, idx, keep=1)
        self.assertNotIn("could not read", r.stdout)
        bad = self.bindir / "docker"
        bad.write_text("#!/bin/sh\necho 'not json'\n")
        self.deleted.write_text("")
        r = self.run_prune(pk, idx, keep=1)
        self.assertIn("nothing pruned", r.stdout)
        self.assertEqual(self.deleted_ids(), [])

    def test_runs_on_main_and_on_a_dry_run_only(self):
        s = step("Prune old SHA tags")
        self.assertEqual(s["if"], "env.PUBLISH == 'true' || inputs.prune-dry-run")
        self.assertEqual(s["env"]["DRY_RUN"], "${{ env.PUBLISH == 'true' && 'false' || 'true' }}")
        self.assertTrue(s["continue-on-error"])
        self.assertFalse(load()[True]["workflow_call"]["inputs"]["prune-dry-run"]["default"])


if __name__ == "__main__":
    unittest.main()
