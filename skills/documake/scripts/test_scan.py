"""Tests for scan.py. Run: python3 -m unittest discover -s skills/documake/scripts"""
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scan  # noqa: E402


class GitPathTests(unittest.TestCase):
    """Git quotes and escapes unusual paths unless asked not to; the inventory needs the real ones."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        # Neither the developer's git config nor an enclosing git hook may affect the result.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.com")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

    def write(self, rel, body):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)

    def commit(self, files):
        for rel, body in files.items():
            self.write(rel, body)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")

    def check_inventory(self, special):
        """`special` is a Python file name that must be treated exactly like modulo.py."""
        self.commit({"modulo.py": "a = 1\n", special: "a = 1\nb = 2\n",
                     "docs/instalación.md": "# Instalación\n"})
        self.commit({special: "a = 1\nb = 2\nc = 3\n"})
        for value in (None, "true", "false"):
            with self.subTest(quotePath=value):
                if value is not None:
                    self.git("config", "core.quotePath", value)
                r = scan.scan(self.root, 4)
                self.assertEqual(r["files"], 3)
                self.assertEqual(
                    [(l["language"], l["files"], l["lines"]) for l in r["languages"]],
                    [("Python", 2, 4)])
                self.assertEqual(r["existing_docs"], ["docs/instalación.md"])
                self.assertEqual(r["largest"], [{"path": special, "lines": 3},
                                                {"path": "modulo.py", "lines": 1}])
                self.assertEqual(r["hotspots_12m"], [{"path": special, "commits": 2},
                                                     {"path": "modulo.py", "commits": 1}])

    def test_accented_name(self):
        self.check_inventory("módulo.py")

    def test_enye_in_directory_and_non_latin_name(self):
        self.check_inventory("año/日本語.py")

    def test_name_git_quotes_even_without_quotepath(self):
        self.check_inventory('mó"du\tlo.py')

    @unittest.skipUnless(sys.platform.startswith("linux"), "requires Linux byte filenames")
    def test_non_utf8_name(self):
        self.commit({"modulo.py": "a = 1\n"})
        path = os.path.join(os.fsencode(self.root), b"m\xf3dulo.py")
        with open(path, "wb") as fh:
            fh.write(b"a = 1\nb = 2\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")

        r = scan.scan(self.root, 4)
        self.assertEqual(r["files"], 2)
        self.assertEqual(r["largest"][0]["path"], os.fsdecode(b"m\xf3dulo.py"))

    def test_untracked_accented_file(self):
        self.commit({"modulo.py": "a = 1\n"})
        self.write("señal.py", "a = 1\nb = 2\n")
        r = scan.scan(self.root, 4)
        self.assertEqual(r["files"], 2)
        self.assertEqual([f["path"] for f in r["largest"]], ["señal.py", "modulo.py"])


if __name__ == "__main__":
    unittest.main()
