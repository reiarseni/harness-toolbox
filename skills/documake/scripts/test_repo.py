"""Regression tests for repo.py's inventory of Git-ignored paths."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class IgnoredPathsTests(unittest.TestCase):
    def test_cli_inventory_preserves_ignored_path_names(self):
        script = Path(__file__).resolve().with_name("repo.py")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / ".gitignore").write_text(
                "imágenes_media/\nseñal.db\nconfiguración.pem\nreadme.tmp\n",
                encoding="utf-8",
            )
            (root / "imágenes_media").mkdir()
            (root / "imágenes_media" / "uno.txt").write_bytes(b"123")
            (root / "imágenes_media" / "dos.txt").write_bytes(b"4567")
            (root / "señal.db").write_bytes(b"0" * 500)
            # Synthetic fixture only: a filename, not a real key.
            (root / "configuración.pem").write_bytes(b"fixture")
            (root / "readme.tmp").write_bytes(b"ascii")

            for quote in ("true", "false"):
                with self.subTest(quote=quote):
                    subprocess.run(
                        ["git", "config", "core.quotePath", quote], cwd=root, check=True
                    )
                    result = subprocess.run(
                        [sys.executable, str(script), str(root), "--json"],
                        check=True, capture_output=True, text=True, encoding="utf-8",
                    )
                    ignored = json.loads(result.stdout)["operations"]["ignored_paths"]
                    by_path = {entry["path"]: entry for entry in ignored}
                    self.assertEqual(
                        by_path,
                        {
                            "imágenes_media/": {
                                "path": "imágenes_media/", "kind": "dir",
                                "files": 2, "bytes": 7, "signal": "strong",
                            },
                            "señal.db": {
                                "path": "señal.db", "kind": "file",
                                "files": 1, "bytes": 500, "signal": None,
                            },
                            "configuración.pem": {
                                "path": "configuración.pem", "kind": "config",
                                "files": 1, "bytes": 7, "signal": None,
                            },
                            "readme.tmp": {
                                "path": "readme.tmp", "kind": "file",
                                "files": 1, "bytes": 5, "signal": None,
                            },
                        },
                    )


if __name__ == "__main__":
    unittest.main()
