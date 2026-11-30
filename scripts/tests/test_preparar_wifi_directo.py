"""Temporary Wi-Fi helper tests: all routing, radios and sudo are simulated.

No network command or privileged operation reaches the real machine.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


HELPER = Path(__file__).resolve().parents[1] / "mqtt/preparar_wifi_directo.sh"
STUB = r'''
import json, os, pathlib, sys
root = pathlib.Path(os.environ["ECG_WIFI_TEST_ROOT"])
role, args = pathlib.Path(sys.argv[0]).name, sys.argv[1:]
with (root / "commands.jsonl").open("a") as log:
    log.write(json.dumps([role, *args]) + "\n")
wireless = os.environ.get("ECG_WIFI_TEST_WIRELESS", "1") == "1"
state = (root / "power").read_text()
if role == "ip":
    assert args == ["-4", "route", "get", "1.1.1.1"], args
    if os.environ.get("ECG_WIFI_TEST_ROUTE_ERROR"): sys.exit(1)
    print(os.environ.get("ECG_WIFI_TEST_ROUTE", "1.1.1.1 via 192.0.2.1 dev wlo1 proto dhcp src 192.0.2.20 uid 1000"))
elif role == "iw":
    assert args[0] == "dev", args
    if not wireless: sys.exit(1)
    assert args[1] == "wlo1", args
    if args[2:] == ["info"]: print("Interface wlo1\n\ttype managed")
    elif args[2:] == ["get", "power_save"]:
        if os.environ.get("ECG_WIFI_TEST_IW_READ_ERROR"): sys.exit(1)
        print("Power save: " + state)
    else: raise SystemExit("Unexpected radio operation: " + repr(args))
elif role == "iwconfig":
    assert len(args) == 1, args
    if not wireless:
        print(args[0] + " no wireless extensions.")
    else:
        print(args[0] + " IEEE 802.11 ESSID:fixture\n Power Management:" + state)
elif role == "sudo":
    assert args[0] == "-n", args
    command = pathlib.Path(args[1]).name
    assert (command == "iw" and args[2:] == ["dev", "wlo1", "set", "power_save", "off"]) or (
        command == "iwconfig" and args[2:] == ["wlo1", "power", "off"]), args
    if os.environ.get("ECG_WIFI_TEST_DENIED"): sys.exit(1)
    if not os.environ.get("ECG_WIFI_TEST_NO_CHANGE"): (root / "power").write_text("off")
else: raise SystemExit("Unexpected command: " + role)
'''


class PrepareWifiDirectoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ecg wifi test ")
        self.root = Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.bash = shutil.which("bash")
        self.assertIsNotNone(self.bash)
        (self.root / "power").write_text("on")
        # A closed PATH prevents missing-tool tests from finding actual radios/sudo.
        for name in ("ip", "iw", "iwconfig", "sudo"):
            path = self.bin / name
            path.write_text(f"#!{sys.executable}\n" + STUB)
            path.chmod(0o755)
        self.env = {**os.environ, "PATH": str(self.bin), "ECG_WIFI_TEST_ROOT": str(self.root)}

    def tearDown(self):
        self.temp.cleanup()

    def run_helper(self, **overrides):
        result = subprocess.run([self.bash, str(HELPER)], cwd=self.root,
                                env={**self.env, **overrides}, text=True,
                                capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def commands(self):
        path = self.root / "commands.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def privileged(self):
        return [row for row in self.commands() if row[0] == "sudo"]

    def test_on_uses_iw_once_with_noninteractive_sudo_and_verifies_off(self):
        result = self.run_helper()
        self.assertEqual(len(self.privileged()), 1)
        self.assertEqual(Path(self.privileged()[0][2]).name, "iw")
        self.assertEqual(self.privileged()[0][1], "-n")
        self.assertEqual((self.root / "power").read_text(), "off")
        self.assertIn("temporalmente", result.stdout)
        self.assertIn("reconectar o reiniciar", result.stdout)
        self.assertFalse(any(row[0] == "iwconfig" for row in self.commands()))
        self.assertEqual(sum(row[0] == "iw" and row[-2:] == ["get", "power_save"] for row in self.commands()), 2)

    def test_already_off_has_no_privileged_operation(self):
        (self.root / "power").write_text("off")
        result = self.run_helper()
        self.assertEqual(self.privileged(), [])
        self.assertIn("ya tiene", result.stdout)

    def test_denied_sudo_warns_manual_command_and_keeps_replay_available(self):
        result = self.run_helper(ECG_WIFI_TEST_DENIED="1")
        self.assertEqual((self.root / "power").read_text(), "on")
        self.assertIn("sudo iw dev wlo1 set power_save off", result.stderr)
        self.assertIn("Replay puede continuar", result.stderr)
        self.assertNotIn("desactivado temporalmente", result.stdout)

    def test_missing_iw_falls_back_to_iwconfig(self):
        (self.bin / "iw").unlink()
        result = self.run_helper()
        self.assertEqual(Path(self.privileged()[0][2]).name, "iwconfig")
        self.assertEqual((self.root / "power").read_text(), "off")
        self.assertIn("temporalmente", result.stdout)

    def test_iw_read_failure_falls_back_without_modifying_with_iw(self):
        self.run_helper(ECG_WIFI_TEST_IW_READ_ERROR="1")
        self.assertEqual(len(self.privileged()), 1)
        self.assertEqual(Path(self.privileged()[0][2]).name, "iwconfig")

    def test_iwconfig_already_off_is_unchanged(self):
        (self.bin / "iw").unlink()
        (self.root / "power").write_text("off")
        self.run_helper()
        self.assertEqual(self.privileged(), [])

    def test_iwconfig_permission_failure_warns_and_returns_success_for_replay(self):
        (self.bin / "iw").unlink()
        result = self.run_helper(ECG_WIFI_TEST_DENIED="1")
        self.assertIn("sudo iwconfig wlo1 power off", result.stderr)
        self.assertEqual((self.root / "power").read_text(), "on")
        self.assertNotIn("desactivado temporalmente", result.stdout)

    def test_repeated_execution_leaves_off_without_repeating_sudo(self):
        self.run_helper()
        result = self.run_helper()
        self.assertIn("ya tiene", result.stdout)
        self.assertEqual(len(self.privileged()), 1)

    def test_nonwireless_route_never_changes_ethernet_or_vpn(self):
        for interface in ("enp2s0", "tun0", "wg0"):
            with self.subTest(interface=interface):
                result = self.run_helper(ECG_WIFI_TEST_WIRELESS="0",
                                         ECG_WIFI_TEST_ROUTE=f"1.1.1.1 dev {interface} src 192.0.2.20")
                self.assertIn("no acredita", result.stdout)
                self.assertEqual(self.privileged(), [])

    def test_loopback_skips_radio_queries(self):
        self.run_helper(ECG_WIFI_TEST_ROUTE="local 1.1.1.1 dev lo src 127.0.0.1")
        self.assertEqual([row[0] for row in self.commands()], ["ip"])

    def test_invalid_interface_never_reaches_radio_or_sudo(self):
        for interface in ("-bad", "wlo1;touch", "../../wlo1", "a" * 16, "$(id)"):
            with self.subTest(interface=interface):
                previous = len(self.commands())
                result = self.run_helper(ECG_WIFI_TEST_ROUTE=f"1.1.1.1 dev {interface} src 192.0.2.20")
                self.assertEqual(self.commands()[previous:], [["ip", "-4", "route", "get", "1.1.1.1"]])
                self.assertIn("interfaz válida", result.stderr)

    def test_route_failure_or_missing_dev_leaves_replay_available(self):
        result = self.run_helper(ECG_WIFI_TEST_ROUTE_ERROR="1")
        self.assertIn("Replay puede continuar", result.stderr)
        self.run_helper(ECG_WIFI_TEST_ROUTE="unreachable 1.1.1.1")
        self.assertEqual(self.privileged(), [])

    def test_missing_ip_does_not_use_other_network_commands(self):
        (self.bin / "ip").unlink()
        result = self.run_helper()
        self.assertIn("Falta ip", result.stderr)
        self.assertIn("sudo iw dev INTERFAZ", result.stderr)
        self.assertEqual(self.commands(), [])

    def test_missing_radio_tools_warns_without_changing_network(self):
        for name in ("iw", "iwconfig"):
            (self.bin / name).unlink()
        result = self.run_helper()
        self.assertIn("manualmente", result.stderr)
        self.assertEqual(self.privileged(), [])

    def test_missing_sudo_warns_without_attempting_direct_privileged_change(self):
        (self.bin / "sudo").unlink()
        result = self.run_helper()
        self.assertIn("manualmente", result.stderr)
        self.assertEqual((self.root / "power").read_text(), "on")
        self.assertEqual(self.privileged(), [])

    def test_command_success_without_state_change_is_not_reported_as_success(self):
        result = self.run_helper(ECG_WIFI_TEST_NO_CHANGE="1")
        self.assertIn("verificar", result.stderr)
        self.assertNotIn("desactivado temporalmente", result.stdout)
        self.assertEqual((self.root / "power").read_text(), "on")

    def test_unknown_power_state_is_not_modified(self):
        (self.root / "power").write_text("unknown")
        result = self.run_helper()
        self.assertIn("manualmente", result.stderr)
        self.assertEqual(self.privileged(), [])


if __name__ == "__main__":
    unittest.main()
