import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import call, patch
from zipfile import ZipFile

from tools import publish_release


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.gh = self.enterContext(patch.object(publish_release, "gh"))
        self.tag = self.enterContext(patch.object(publish_release, "ensure_tag"))
        self.commit = "a" * 40

    def package(self, version):
        archive = self.directory / "esp_deck.zip"
        with ZipFile(archive, "w") as data:
            data.writestr("manifest.json", json.dumps({"version": version}))
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        (self.directory / "SHA256SUMS").write_text(f"{digest}  esp_deck.zip\n")
        (self.directory / "release.json").write_text(json.dumps({"version": version, "sha256": digest}))

    def test_failed_upload_stays_draft_and_retry_publishes_all_assets(self):
        version = "1.0.0"
        self.package(version)
        self.gh.side_effect = ["[[]]", "draft", subprocess.CalledProcessError(1, "upload")]
        with self.assertRaises(subprocess.CalledProcessError):
            publish_release.publish(self.directory, self.commit, version)
        self.tag.assert_called_once_with(version, self.commit)
        self.assertIn("--draft", self.gh.call_args_list[1].args)
        assets = [str(self.directory / name) for name in ("esp_deck.zip", "SHA256SUMS", "release.json")]
        upload = call("release", "upload", version, *assets, "--clobber")
        self.assertEqual(self.gh.call_args_list[-1], upload)
        self.gh.reset_mock()
        draft = {"tag_name": version, "draft": True, "prerelease": False}
        self.gh.side_effect = [json.dumps([[draft]]), "", "published"]
        publish_release.publish(self.directory, self.commit, version)
        self.assertEqual(self.gh.call_args_list[1:], [upload, call("release", "edit", version,
            "--draft=false", "--target", self.commit, "--prerelease=false", "--latest")])

    def test_published_version_can_repair_latest_without_replacing_assets(self):
        version = "1.9.0"
        self.package(version)
        releases = [[{"tag_name": version, "draft": False, "prerelease": False}]]
        for latest in ("1.8.0", version):
            with self.subTest(latest=latest):
                self.gh.reset_mock()
                self.gh.side_effect = [json.dumps(releases), latest, ""]
                publish_release.publish(self.directory, self.commit, version)
                expected = [] if latest == version else [call("release", "edit", version, "--prerelease=false", "--latest")]
                self.assertEqual(self.gh.call_args_list[2:], expected)
        releases.append([{"tag_name": "1.10.0", "draft": False, "prerelease": False}])
        self.gh.reset_mock()
        self.gh.side_effect = [json.dumps(releases)]
        publish_release.publish(self.directory, self.commit, version)
        self.assertEqual(self.gh.call_count, 1)
        self.tag.assert_not_called()

    def test_prerelease_keeps_the_stable_latest(self):
        version = "1.0.0-rc.1"
        self.package(version)
        self.gh.side_effect = ["[[]]", "draft", "", "published"]
        publish_release.publish(self.directory, self.commit, version)
        self.assertEqual(self.gh.call_args.args[-2:], ("--prerelease", "--latest=false"))

    def test_package_from_another_version_cannot_publish(self):
        self.package("1.0.0")
        with self.assertRaisesRegex(ValueError, "version"):
            publish_release.publish(self.directory, self.commit, "1.0.1")
        self.tag.assert_not_called()
        self.gh.assert_not_called()
