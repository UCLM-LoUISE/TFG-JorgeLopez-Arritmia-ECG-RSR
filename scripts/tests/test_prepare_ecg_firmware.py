"""Firmware-launcher tests using a fake PlatformIO, never real serial hardware."""

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest import mock


SCRIPT = Path(__file__).resolve().parents[1] / "prepare_ecg_firmware.py"
SPEC = importlib.util.spec_from_file_location("prepare_ecg_firmware", SCRIPT)
firmware = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(firmware)

DEVICE = {"port": "/dev/ttyUSB0", "description": "USB serial", "hwid": "USB VID:PID=1A86:7523 SER=ecg"}
OTHER_DEVICE = {"port": "/dev/ttyUSB1", "hwid": "USB VID:PID=10C4:EA60 SER=other"}
FAKE_PIO = '''
import json, os, pathlib, sys
state = pathlib.Path(os.environ["ECG_TEST_STATE"])
with (state / "calls.jsonl").open("a") as stream:
    stream.write(json.dumps(sys.argv[1:]) + "\\n")
config = json.loads((state / "config.json").read_text())
if sys.argv[1:] == ["device", "list", "--json-output"]:
    assert os.environ.get("PLATFORMIO_SETTING_ENABLE_TELEMETRY") == "no"
    count_file = state / "discoveries"
    count = int(count_file.read_text()) if count_file.exists() else 0
    count_file.write_text(str(count + 1))
    if config.get("invalid_json"):
        print("invalid")
    else:
        sequence = config.get("sequence", [config.get("devices", [])])
        print(json.dumps(sequence[min(count, len(sequence) - 1)]))
    sys.exit(config.get("discovery_exit", 0))
print("fake private build output")
sys.exit(config.get("upload_exit" if "upload" in sys.argv else "build_exit", 0))
'''


class FirmwarePreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / "firmware with spaces"
        self.project.mkdir()
        (self.project / "platformio.ini").write_text("[env:d1_mini]\n")
        self.pio = self.root / "fake-pio"
        self.pio.write_text(f"#!{sys.executable}\n" + FAKE_PIO)
        self.pio.chmod(0o700)
        self.log = self.root / "firmware.log"
        self.configure(devices=[DEVICE])

    def configure(self, **values):
        (self.root / "config.json").write_text(json.dumps(values))

    def calls(self):
        path = self.root / "calls.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def invoke(self, extra=(), *, tty=True, answer="SI", platformio=True, stable_aliases=()):
        output = io.StringIO()
        stdin = mock.Mock()
        stdin.isatty.return_value = tty
        ports = {"/dev/ttyUSB0": "/dev/ttyUSB0", "/dev/ttyUSB1": "/dev/ttyUSB1",
                 "/dev/serial/by-id/ecg": "/dev/ttyUSB0"}
        with mock.patch.dict(os.environ, {"ECG_TEST_STATE": str(self.root)}), \
             mock.patch.object(firmware, "find_platformio", return_value=str(self.pio) if platformio else None), \
             mock.patch.object(firmware, "canonical_serial_port", side_effect=ports.get), \
             mock.patch.object(Path, "glob", return_value=[Path(alias) for alias in stable_aliases]), \
             mock.patch.object(sys, "stdin", stdin), \
             mock.patch("builtins.input", return_value=answer) as prompt, \
             contextlib.redirect_stdout(output):
            status = firmware.main(["--project-dir", str(self.project), "--log-file", str(self.log), *extra])
        return status, output.getvalue(), prompt.call_count

    def assert_not_uploaded(self):
        self.assertFalse(any(call[0] == "run" for call in self.calls()))
        self.assertFalse(self.log.exists())

    def test_absent_device_keeps_web_available(self):
        self.configure(devices=[])
        status, output, prompts = self.invoke()
        self.assertEqual(status, 0)
        self.assertIn("No se detecta", output)
        self.assertEqual(prompts, 0)
        self.assert_not_uploaded()

    def test_missing_platformio_is_not_a_web_dependency(self):
        status, output, prompts = self.invoke(platformio=False)
        self.assertEqual(status, 0)
        self.assertIn("PlatformIO no está", output)
        self.assertEqual(prompts, 0)
        self.assertEqual(self.calls(), [])

    def test_multiple_adapters_never_choose_first_implicitly(self):
        self.configure(devices=[DEVICE, OTHER_DEVICE])
        status, output, prompts = self.invoke()
        self.assertEqual(status, 0)
        self.assertIn("varios adaptadores", output)
        self.assertEqual(prompts, 0)
        self.assert_not_uploaded()

    def test_unknown_usb_ids_never_upload_even_with_explicit_port(self):
        self.configure(devices=[dict(DEVICE, hwid="USB VID:PID=2341:0043")])
        status, _, prompts = self.invoke(["--port", "/dev/ttyUSB0"])
        self.assertEqual(status, 0)
        self.assertEqual(prompts, 0)
        self.assert_not_uploaded()

    def test_bad_discovery_output_is_nonfatal(self):
        self.configure(invalid_json=True)
        status, output, prompts = self.invoke()
        self.assertEqual(status, 0)
        self.assertIn("No se ha podido enumerar", output)
        self.assertEqual(prompts, 0)
        self.assert_not_uploaded()

    def test_discovery_failure_is_nonfatal(self):
        self.configure(discovery_exit=1)
        status, _, prompts = self.invoke()
        self.assertEqual(status, 0)
        self.assertEqual(prompts, 0)
        self.assert_not_uploaded()

    def test_noninteractive_execution_never_uploads(self):
        status, output, prompts = self.invoke(tty=False)
        self.assertEqual(status, 0)
        self.assertIn("No hay terminal interactiva", output)
        self.assertEqual(prompts, 0)
        self.assert_not_uploaded()

    def test_check_only_enumerates_and_does_not_prompt_or_create_log(self):
        status, output, prompts = self.invoke(["--check"])
        self.assertEqual(status, 0)
        self.assertIn("Comprobación terminada", output)
        self.assertEqual(prompts, 0)
        self.assertEqual(self.calls(), [["device", "list", "--json-output"]])
        self.assert_not_uploaded()

    def test_declining_or_empty_confirmation_does_not_upload(self):
        for answer in ("", "no", "s"):
            with self.subTest(answer=answer):
                status, output, prompts = self.invoke(answer=answer)
                self.assertEqual(status, 0)
                self.assertIn("DESCONECTADOS", output)
                self.assertEqual(prompts, 1)
                self.assert_not_uploaded()

    def test_explicit_stable_alias_selects_device_and_build_uploads(self):
        self.configure(devices=[DEVICE, OTHER_DEVICE])
        status, output, prompts = self.invoke(["--port", "/dev/serial/by-id/ecg"])
        self.assertEqual(status, 0)
        self.assertEqual(prompts, 1)
        self.assertEqual(self.calls(), [
            ["device", "list", "--json-output"], ["device", "list", "--json-output"],
            ["run", "-d", str(self.project), "-e", "d1_mini", "-j", "2"],
            ["device", "list", "--json-output"],
            ["run", "-d", str(self.project), "-e", "d1_mini", "-j", "2", "-t", "upload",
             "--upload-port", "/dev/serial/by-id/ecg"],
        ])
        self.assertIn("compilado y subido", output)
        self.assertIn("/dev/ttyUSB0 — USB serial", output)
        self.assertIn("esta placa es ecg-device", output)
        self.assertIn("DESCONECTADOS del sistema y del cuerpo", output)
        self.assertNotIn("fake private build output", output)
        self.assertIn("fake private build output", self.log.read_text())
        self.assertEqual(stat.S_IMODE(self.log.stat().st_mode), 0o600)

    def test_disappearing_or_changed_device_during_confirmation_does_not_upload(self):
        for second_list in ([], [dict(DEVICE, hwid="USB VID:PID=1A86:7523 SER=different")]):
            with self.subTest(second_list=second_list):
                count_file = self.root / "discoveries"
                if count_file.exists():
                    count_file.unlink()
                self.configure(sequence=[[DEVICE], second_list])
                status, output, prompts = self.invoke()
                self.assertEqual(status, 0)
                self.assertEqual(prompts, 1)
                self.assertIn("desaparecido o cambiado", output)
                self.assert_not_uploaded()

    def test_failed_upload_is_explicit_and_keeps_web_available(self):
        self.configure(devices=[DEVICE], upload_exit=2)
        status, output, _ = self.invoke()
        self.assertEqual(status, 0)
        self.assertIn("código 2", output)
        self.assertIn("arranque web puede continuar", output)
        self.assertNotIn("Firmware compilado y subido", output)

    def test_failed_compilation_never_starts_upload(self):
        self.configure(devices=[DEVICE], build_exit=3)
        status, output, _ = self.invoke()
        self.assertEqual(status, 0)
        self.assertIn("compilación con código 3", output)
        self.assertFalse(any("upload" in call for call in self.calls()))

    def test_disappearing_or_changed_device_during_build_does_not_upload(self):
        for final_list in ([], [dict(DEVICE, hwid="USB VID:PID=1A86:7523 SER=different")]):
            with self.subTest(final_list=final_list):
                for path in (self.root / "discoveries", self.log, self.root / "calls.jsonl"):
                    if path.exists():
                        path.unlink()
                self.configure(sequence=[[DEVICE], [DEVICE], final_list])
                status, output, _ = self.invoke()
                self.assertEqual(status, 0)
                self.assertIn("durante la compilación", output)
                self.assertTrue(any(call[0] == "run" for call in self.calls()))
                self.assertFalse(any("upload" in call for call in self.calls()))
                self.assertNotIn("Firmware compilado y subido", output)

    def test_automatically_selected_device_prefers_stable_alias_for_upload(self):
        status, _, _ = self.invoke(stable_aliases=["/dev/serial/by-id/ecg"])
        self.assertEqual(status, 0)
        self.assertEqual(self.calls()[-1][-2:], ["--upload-port", "/dev/serial/by-id/ecg"])

    def test_existing_log_is_not_overwritten(self):
        self.log.write_text("keep this")
        status, output, _ = self.invoke()
        self.assertEqual(status, 0)
        self.assertIn("archivo nuevo", output)
        self.assertEqual(self.log.read_text(), "keep this")
        self.assertFalse(any(call[0] == "run" for call in self.calls()))

    def test_invalid_explicit_port_never_uses_another_candidate(self):
        status, _, prompts = self.invoke(["--port", "/tmp/not-a-port"])
        self.assertEqual(status, 0)
        self.assertEqual(prompts, 0)
        self.assert_not_uploaded()


class PlatformIODiscoveryTests(unittest.TestCase):
    def test_path_installation(self):
        with mock.patch.object(firmware.shutil, "which", side_effect=[None, "/opt/platformio"]):
            self.assertEqual(firmware.find_platformio(), "/opt/platformio")

    def test_vscode_default_installation(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            executable = home / ".platformio" / "penv" / "bin" / "pio"
            executable.parent.mkdir(parents=True)
            executable.write_text("unused")
            executable.chmod(0o700)
            with mock.patch.object(firmware.shutil, "which", return_value=None), \
                 mock.patch.object(Path, "home", return_value=home):
                self.assertEqual(firmware.find_platformio(), str(executable))

    def test_canonical_alias_requires_existing_usb_character_device(self):
        with mock.patch.object(firmware.os.path, "realpath", return_value="/dev/ttyUSB0"), \
             mock.patch.object(firmware.os, "stat", return_value=mock.Mock(st_mode=stat.S_IFCHR)):
            self.assertEqual(firmware.canonical_serial_port("/dev/serial/by-id/ecg"), "/dev/ttyUSB0")
        with mock.patch.object(firmware.os, "stat", side_effect=FileNotFoundError):
            self.assertIsNone(firmware.canonical_serial_port("/dev/ttyUSB0"))
        self.assertIsNone(firmware.canonical_serial_port("/dev/null"))
        self.assertIsNone(firmware.canonical_serial_port("/tmp/ttyUSB0"))


if __name__ == "__main__":
    unittest.main()
