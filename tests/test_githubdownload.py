"""Offline regression tests for GitHub release extraction."""
import gzip
import importlib.util
import io
import os
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "githubdownload", ROOT / "roles/install-tools/files/githubdownload.py"
)
assert spec is not None and spec.loader is not None
downloader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(downloader)


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR"))
        self.addCleanup(self.tmp.cleanup)
        self.destination = Path(self.tmp.name)

    def tar_data(self, name, payload=b"tool", kind=tarfile.REGTYPE):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:gz") as archive:
            info = tarfile.TarInfo(name)
            info.type = kind
            info.mode = 0o755
            if kind == tarfile.REGTYPE:
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))
            else:
                info.linkname = "../../outside"
                archive.addfile(info)
        data.seek(0)
        return data

    def test_extracts_normal_tar_gz(self):
        downloader.extract_tar(self.tar_data("bin/tool"), self.tmp.name)
        self.assertEqual((self.destination / "bin/tool").read_bytes(), b"tool")

    def test_tar_rejects_traversal(self):
        with self.assertRaisesRegex(Exception, "[Uu]nsafe|[Oo]utside"):
            downloader.extract_tar(self.tar_data("../escape"), self.tmp.name)

    def test_tar_rejects_symlink(self):
        with self.assertRaisesRegex(Exception, "[Uu]nsafe|[Ll]ink"):
            downloader.extract_tar(self.tar_data("link", kind=tarfile.SYMTYPE), self.tmp.name)

    def test_zip_rejects_traversal_instead_of_silently_rewriting_it(self):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            archive.writestr("../escape", b"bad")
        data.seek(0)
        with self.assertRaisesRegex(Exception, "[Uu]nsafe|[Oo]utside"):
            downloader.extract_zip(data, self.tmp.name)

    def test_gzip_without_filename_uses_asset_name(self):
        data = io.BytesIO(gzip.compress(b"tool", mtime=0))
        with patch.object(downloader, "get_github_latest", return_value={}), \
             patch.object(downloader, "get_github_release_url", return_value="https://example.test/tool_linux.gz"), \
             patch.object(downloader, "get_http_binary_file", return_value=data):
            downloader.get_github_release("owner/tool", "linux", self.tmp.name)
        self.assertEqual((self.destination / "tool_linux").read_bytes(), b"tool")

    def test_metadata_request_has_a_timeout(self):
        with patch.object(downloader.requests, "get") as get:
            downloader.get_github_latest("owner/tool")
        self.assertIn("timeout", get.call_args.kwargs)

    def test_asset_request_has_a_timeout(self):
        with patch.object(downloader.requests, "get") as get:
            get.return_value.content = b"tool"
            downloader.get_http_binary_file("https://example.test/tool")
        self.assertIn("timeout", get.call_args.kwargs)


if __name__ == "__main__":
    unittest.main()
