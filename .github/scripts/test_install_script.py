import hashlib
import os
import pathlib
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
import zipfile


REPOSITORY_ROOT = pathlib.Path(__file__).parents[2]


class InstallScriptTests(unittest.TestCase):
    def make_executable(self, path, contents):
        path.write_text(textwrap.dedent(contents))
        path.chmod(path.stat().st_mode | stat.S_IXUSR)

    def test_windows_falls_back_to_powershell_without_unzip(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = pathlib.Path(temporary_directory)
            fixtures = root / "fixtures"
            fake_bin = root / "bin"
            install_dir = root / "installed"
            fixtures.mkdir()
            fake_bin.mkdir()

            binary_name = "nistro-windows-amd64.exe"
            archive_name = f"{binary_name}.zip"
            archive = fixtures / archive_name
            binary_contents = b"fixture Windows CLI"
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr(binary_name, binary_contents)
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            (fixtures / "SHA256SUMS").write_text(f"{digest}  {archive_name}\n")

            self.make_executable(
                fake_bin / "uname",
                """
                #!/bin/sh
                case "$1" in
                    -s) echo MINGW64_NT-10.0 ;;
                    -m) echo x86_64 ;;
                    *) exit 1 ;;
                esac
                """,
            )
            self.make_executable(
                fake_bin / "curl",
                """
                #!/bin/sh
                url=$2
                output=$4
                /bin/cp "$NISTRO_TEST_FIXTURES/${url##*/}" "$output"
                """,
            )
            self.make_executable(
                fake_bin / "cygpath",
                """
                #!/bin/sh
                [ "$1" = -w ]
                printf '%s\n' "$2"
                """,
            )
            self.make_executable(
                fake_bin / "powershell.exe",
                f"""
                #!/bin/sh
                : > "$NISTRO_TEST_POWERSHELL_MARKER"
                exec {sys.executable} - "$NISTRO_INSTALL_ARCHIVE" "$NISTRO_INSTALL_DESTINATION" <<'PY'
                import pathlib, sys, zipfile
                with zipfile.ZipFile(sys.argv[1]) as archive:
                    archive.extractall(pathlib.Path(sys.argv[2]))
                PY
                """,
            )

            for command in ("awk", "cp", "mkdir", "mktemp", "rm", "sha256sum"):
                executable = shutil.which(command)
                self.assertIsNotNone(executable, f"test prerequisite missing: {command}")
                (fake_bin / command).symlink_to(executable)

            marker = root / "powershell-used"
            environment = {
                **os.environ,
                "HOME": str(root / "home"),
                "PATH": str(fake_bin),
                "NISTRO_RELEASE_URL": "https://fixtures.invalid",
                "NISTRO_TEST_FIXTURES": str(fixtures),
                "NISTRO_TEST_POWERSHELL_MARKER": str(marker),
            }
            result = subprocess.run(
                ["/bin/sh", str(REPOSITORY_ROOT / "install.sh"), "--install-dir", str(install_dir), "--no-modify-path"],
                check=False,
                capture_output=True,
                text=True,
                env=environment,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(marker.exists(), "PowerShell fallback was not used")
            self.assertEqual((install_dir / "nistro.exe").read_bytes(), binary_contents)


if __name__ == "__main__":
    unittest.main()
