"""TLS updater regressions with temporary certificates and fake system services.

OpenSSL is real. No actual broker, device, credentials, sudo or /etc are touched.
Run: python3 -m unittest discover -s scripts/tests -p 'test_actualizar_tls.py' -v
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


UPDATER = Path(__file__).resolve().parents[1] / "mqtt/actualizar_tls_broker_ip_actual.sh"
SYSTEM_STUB = r'''
import json, os, pathlib, shutil, subprocess, sys
root = pathlib.Path(os.environ["ECG_TLS_TEST_ROOT"])
role = pathlib.Path(sys.argv[0]).name
if role == "ip":
    print(os.environ.get("ECG_TLS_TEST_ROUTE", "1.1.1.1 via 192.0.2.1 dev wlan0 proto dhcp src 192.0.2.20 uid 1000"))
elif role == "hostname":
    print("ecg-test-laptop")
elif role == "sudo":
    args = sys.argv[1:]
    with (root / "services.jsonl").open("a") as log:
        log.write(json.dumps(args) + "\n")
    # Strict whitelist. Never forward sudo/systemctl/ss to the real machine.
    if args[0] in ("mkdir", "cp", "chown", "chmod"):
        assert args[-1].startswith("/etc/mosquitto/certs/tfg-ecg"), args
        target = root / "mosquitto" / pathlib.Path(args[-1]).name
        if args[0] == "mkdir":
            (root / "mosquitto").mkdir(exist_ok=True)
        elif args[0] == "cp":
            shutil.copy2(args[1], target)
    elif args == ["systemctl", "restart", "mosquitto"]:
        pass
    elif args == ["ss", "-tlnp"]:
        print("LISTEN 0 100 0.0.0.0:8883 0.0.0.0:*")
    else:
        raise SystemExit("Unexpected privileged operation: " + repr(args))
else:
    raise SystemExit("Unexpected stub: " + role)
'''


@unittest.skipUnless(shutil.which("openssl"), "OpenSSL is required")
class TlsUpdaterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ecg tls test ")
        self.root = Path(self.temp.name)
        # Quotes and backslashes catch accidental interpolation into Python code.
        self.repo = self.root / "repo 'con espacios'"
        self.home = self.root / "home 'local'"
        self.certs = self.home / "mqtt-certs"
        self.certs.mkdir(parents=True)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        for name in ("ip", "hostname", "sudo"):
            path = self.bin / name
            path.write_text(f"#!{sys.executable}\n" + SYSTEM_STUB)
            path.chmod(0o755)
        for directory in ("scripts/mqtt", "firmware/ecg-device/include", "backend"):
            (self.repo / directory).mkdir(parents=True)
        self.script = self.repo / "scripts/mqtt/actualizar_tls_broker_ip_actual.sh"
        shutil.copy2(UPDATER, self.script)
        self.secrets = self.repo / "firmware/ecg-device/include/secrets.h"
        self.secrets.write_text('#define MQTT_SERVER "192.0.2.99"\n'
                                'static const uint8_t MQTT_SERVER_FINGERPRINT[20] = {0};\n'
                                '#define MQTT_PASSWORD "test-only"\n')
        self.backend_env = self.repo / "backend/.env"
        self.backend_env.write_text("MQTT_HOST=192.0.2.99\nMQTT_PASSWORD=test-only\n")
        self.env = {**os.environ, "HOME": str(self.home), "ECG_TLS_TEST_ROOT": str(self.root),
                    "PATH": f"{self.bin}:{os.environ['PATH']}"}
        self.openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "ca.key",
                     "-out", "ca.crt", "-days", "3", "-subj", "/CN=Temporary ECG Test CA")
        self.openssl("genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048",
                     "-out", "server.key")
        self.issue_certificate()

    def tearDown(self):
        self.temp.cleanup()

    def openssl(self, *args):
        return subprocess.run(["openssl", *args], cwd=self.certs, text=True,
                              capture_output=True, check=True).stdout

    def issue_certificate(self, days="3", san=None):
        self.openssl("req", "-new", "-key", "server.key", "-out", "fixture.csr",
                     "-subj", "/CN=192.0.2.20")
        config = self.certs / "fixture.cnf"
        config.write_text("subjectAltName=" + (san or "IP:192.0.2.20,IP:127.0.0.1,DNS:localhost,DNS:ecg-test-laptop") + "\n")
        self.openssl("x509", "-req", "-in", "fixture.csr", "-CA", "ca.crt", "-CAkey", "ca.key",
                     "-CAcreateserial", "-out", "server.crt", "-days", days, "-extfile", str(config))

    def run_updater(self, *args, success=True, **extra_env):
        result = subprocess.run(["bash", str(self.script), *args], cwd=self.root,
                                env={**self.env, **extra_env}, text=True, capture_output=True,
                                timeout=15)
        if success:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
        return result

    def fingerprint(self):
        return self.openssl("x509", "-in", "server.crt", "-noout", "-fingerprint", "-sha1").strip()

    def backups(self):
        return list(self.certs.glob("backup_tls_*"))

    def assert_configuration_matches(self, ip="192.0.2.20"):
        self.assertIn(f'#define MQTT_SERVER "{ip}"', self.secrets.read_text())
        for octet in self.fingerprint().split("=", 1)[1].split(":"):
            self.assertIn("0x" + octet, self.secrets.read_text())
        self.assertIn('MQTT_PASSWORD "test-only"', self.secrets.read_text())
        env = self.backend_env.read_text()
        for value in ("MQTT_HOST=127.0.0.1", "MQTT_PORT=8883", "MQTT_PROTOCOL=mqtts",
                      f"MQTT_CA_PATH={self.certs}/ca.crt", "MQTT_REJECT_UNAUTHORIZED=true",
                      "MQTT_PASSWORD=test-only"):
            self.assertIn(value, env)
        self.assertEqual((self.root / "mosquitto/server.crt").read_bytes(),
                         (self.certs / "server.crt").read_bytes())

    def test_valid_certificate_keeps_fingerprint_and_repairs_configuration(self):
        before = self.fingerprint()
        result = self.run_updater()
        self.assertIn("Certificado vigente reutilizado", result.stdout)
        self.assertEqual(self.fingerprint(), before)
        self.assertEqual(self.backups(), [])
        self.assert_configuration_matches()
        self.assertIn("No compila ni carga", result.stdout)

    def test_changed_ip_rotates_once_then_reuses_certificate(self):
        before = self.fingerprint()
        route = "1.1.1.1 dev wlp1s0 src 198.51.100.23 uid 1000"
        result = self.run_updater(ECG_TLS_TEST_ROUTE=route)
        self.assertIn("Certificado regenerado", result.stdout)
        self.assertNotEqual(self.fingerprint(), before)
        self.assertEqual(len(self.backups()), 1)
        self.assert_configuration_matches("198.51.100.23")
        rotated = self.fingerprint()
        self.run_updater(ECG_TLS_TEST_ROUTE=route)
        self.assertEqual(self.fingerprint(), rotated)
        self.assertEqual(len(self.backups()), 1)

    def test_force_rotates_valid_certificate(self):
        before = self.fingerprint()
        self.run_updater("--force")
        self.assertNotEqual(self.fingerprint(), before)
        self.assertEqual(len(self.backups()), 1)

    def test_expired_certificate_is_replaced(self):
        self.issue_certificate(days="-1")
        before = self.fingerprint()
        self.run_updater()
        self.assertNotEqual(self.fingerprint(), before)
        self.openssl("x509", "-in", "server.crt", "-checkend", "86400", "-noout")

    def test_missing_required_san_is_replaced(self):
        self.issue_certificate(san="IP:192.0.2.20,IP:127.0.0.1,DNS:ecg-test-laptop")
        before = self.fingerprint()
        self.run_updater()
        self.assertNotEqual(self.fingerprint(), before)
        self.assertIn("DNS:localhost", self.openssl("x509", "-in", "server.crt", "-noout", "-ext", "subjectAltName"))

    def test_certificate_with_old_server_key_is_replaced(self):
        before = self.fingerprint()
        self.openssl("genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048",
                     "-out", "server.key")
        self.run_updater()
        self.assertNotEqual(self.fingerprint(), before)
        self.assertEqual(self.openssl("x509", "-in", "server.crt", "-pubkey", "-noout"),
                         self.openssl("pkey", "-in", "server.key", "-pubout"))

    def test_certificate_signed_by_old_ca_is_replaced(self):
        before = self.fingerprint()
        self.openssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "ca.key",
                     "-out", "ca.crt", "-days", "3", "-subj", "/CN=Replacement ECG Test CA")
        self.run_updater()
        self.assertNotEqual(self.fingerprint(), before)
        self.openssl("verify", "-CAfile", "ca.crt", "server.crt")

    def test_mismatched_ca_key_is_rejected_without_deployment(self):
        before = self.fingerprint()
        self.openssl("genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048",
                     "-out", "ca.key")
        result = self.run_updater(success=False)
        self.assertIn("ca.key no corresponde", result.stderr)
        self.assertEqual(self.fingerprint(), before)
        self.assertFalse((self.root / "services.jsonl").exists())

    def test_missing_src_is_rejected_without_deployment(self):
        result = self.run_updater(success=False, ECG_TLS_TEST_ROUTE="unreachable 1.1.1.1")
        self.assertIn("No se ha podido detectar", result.stdout)
        self.assertFalse((self.root / "services.jsonl").exists())

    def test_help_and_unknown_argument_do_not_deploy(self):
        self.run_updater("--help")
        self.run_updater("--bad", success=False)
        self.assertFalse((self.root / "services.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
