"""Launcher regressions without real TLS, USB, network listeners or models.

Run: python3 -m unittest discover -s scripts/tests -p 'test_*.py' -v
The production launcher is copied unchanged. Only its external services and
configuration probes are replaced; process groups, locks and signals are real.
"""

import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest


LAUNCHER = Path(__file__).resolve().parents[1] / "iniciar_ecg.sh"
STUB = r'''
import json, os, pathlib, signal, subprocess, sys, time
root = pathlib.Path(os.environ["ECG_TEST_ROOT"])
role = pathlib.Path(sys.argv[0]).name
def event(name, **extra):
    data = json.dumps(dict(event=name, **extra)) + "\n"
    fd = os.open(root / "events.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    os.write(fd, data.encode()); os.close(fd)
if role == "node":
    sys.stdin.read()
    if os.environ.get("ECG_TEST_DEPENDENCY_FAIL"):
        print("Falta dependencia de prueba", file=sys.stderr); sys.exit(1)
    print(os.environ.get("ECG_TEST_PORT", "44001"))
    print(os.environ.get("ECG_TEST_WS", "/ws/ecg"))
elif role == "python3":
    if sys.argv[1].endswith("prepare_ecg_firmware.py"):
        event("firmware", args=sys.argv[2:], pid=os.getpid())
        if os.environ.get("ECG_TEST_FIRMWARE_PROMPT"):
            event("firmware-prompt", tty=sys.stdin.isatty())
            answer = input("Confirmación simulada: ")
            event("firmware-answer", answer=answer)
        if os.environ.get("ECG_TEST_FAIL") == "firmware": sys.exit(7)
        if os.environ.get("ECG_TEST_FIRMWARE_ORPHAN"):
            child = subprocess.Popen(["sleep", "3600"])
            event("firmware-child", pid=child.pid)
            sys.exit(7)
        if os.environ.get("ECG_TEST_FIRMWARE_WAIT"):
            child = subprocess.Popen(["sleep", "3600"])
            event("firmware-child", pid=child.pid)
            def stop(*_): raise SystemExit(0)
            signal.signal(signal.SIGTERM, stop)
            try: time.sleep(3600)
            finally: child.terminate(); child.wait(timeout=2)
    else:
        sys.stdin.read(); event("ports", ports=sys.argv[2:])
        if os.environ.get("ECG_TEST_PORT_BUSY"):
            print("El puerto no está disponible", file=sys.stderr); sys.exit(1)
elif role == "curl":
    url = next(arg for arg in sys.argv if arg.startswith("http://"))
    name = "backend" if url.endswith("/health") else "frontend"
    if not (root / (name + ".ready")).exists(): sys.exit(1)
    receipt = root / (name + ".checked")
    if not receipt.exists():
        receipt.touch(); event(name + "-ready", url=url)
elif role == "npm":
    name = pathlib.Path.cwd().name
    event(name + "-start", pid=os.getpid(), args=sys.argv[1:], cwd=os.getcwd(),
          env={key: os.environ.get(key) for key in (
              "HOST", "PORT", "WS_PATH", "VITE_ECG_API_URL", "VITE_ECG_WS_URL",
              "ECG_MQTT_DISABLED")})
    if os.environ.get("ECG_TEST_FAIL") == name: sys.exit(7)
    child = subprocess.Popen(["sleep", "3600"])
    event(name + "-child", pid=child.pid)
    def stop(*_): raise SystemExit(0)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        time.sleep(0.08)
        (root / (name + ".ready")).touch()
        while not (root / (name + ".fail")).exists(): time.sleep(0.03)
        sys.exit(9)
    finally:
        (root / (name + ".ready")).unlink(missing_ok=True)
        child.terminate(); child.wait(timeout=2)
elif role == "tls":
    event("tls")
    if os.environ.get("ECG_TEST_FAIL") == "tls": sys.exit(8)
elif role == "wifi":
    event("wifi")
    if os.environ.get("ECG_TEST_FAIL") == "wifi": sys.exit(9)
'''


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ecg launcher test ")
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo con espacios"
        self.bin = self.root / "bin"
        self.bin.mkdir()
        for directory in ("scripts/mqtt", "backend", "frontend", "firmware/ecg-device/include"):
            (self.repo / directory).mkdir(parents=True)
        self.script = self.repo / "scripts/iniciar_ecg.sh"
        shutil.copy2(LAUNCHER, self.script)
        # Only the subprocess receives a disposable home; no real certificates
        # or private configuration are read, created or updated by these tests.
        home = self.root / "isolated-home"
        (home / "mqtt-certs").mkdir(parents=True)
        for filename in ("ca.crt", "ca.key", "server.key"):
            (home / "mqtt-certs" / filename).touch()
        (self.repo / "firmware/ecg-device/include/secrets.h").touch()
        for name in ("node", "npm", "python3", "curl", "tls", "wifi"):
            path = self.bin / name
            path.write_text(f"#!{sys.executable}\n" + STUB)
            path.chmod(0o755)
        for name in ("sudo", "openssl", "ip", "ss", "systemctl"):
            path = self.bin / name
            path.write_text("#!/bin/sh\nexit 99\n")
            path.chmod(0o755)
        (self.repo / "scripts/mqtt/actualizar_tls_broker_ip_actual.sh").write_text(
            '#!/bin/bash\nexec tls\n'
        )
        (self.repo / "scripts/mqtt/preparar_wifi_directo.sh").write_text(
            '#!/bin/bash\nexec wifi\n'
        )
        self.env = {**os.environ, "HOME": str(home), "ECG_TEST_ROOT": str(self.root),
                    "PATH": f"{self.bin}:{os.environ['PATH']}"}
        self.processes = []
        self.outputs = []

    def tearDown(self):
        for process in self.processes:
            if process.poll() is None:
                process.send_signal(signal.SIGTERM)
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill(); process.wait(timeout=2)
        # Cleanup remains limited to PIDs recorded by the disposable stubs.
        for entry in self.events():
            if "pid" in entry and self.running(entry["pid"]):
                os.kill(entry["pid"], signal.SIGKILL)
        for stream in self.outputs:
            stream.close()
        self.temp.cleanup()

    @staticmethod
    def running(pid):
        try:
            return Path(f"/proc/{pid}/stat").read_text().split(") ", 1)[1][0] != "Z"
        except FileNotFoundError:
            return False

    def events(self):
        path = self.root / "events.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def names(self):
        return [item["event"] for item in self.events()]

    def start(self, *args, input_fd=None, **extra_env):
        output = self.root / f"output-{len(self.processes)}.txt"
        stream = output.open("w")
        self.outputs.append(stream)
        process = subprocess.Popen(
            ["bash", str(self.script), *args], cwd=self.root,
            env={**self.env, **extra_env}, stdin=input_fd, stdout=stream, stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        self.processes.append(process)
        return process, output

    def wait_ready(self, process, output):
        deadline = time.monotonic() + 8
        while "HTTP disponible." not in output.read_text():
            if process.poll() is not None or time.monotonic() >= deadline:
                self.fail(f"Launcher did not become ready: {output.read_text()}")
            time.sleep(0.03)

    def assert_stopped(self):
        pids = [entry["pid"] for entry in self.events() if "pid" in entry]
        self.assertTrue(pids)
        self.assertFalse([pid for pid in pids if self.running(pid)])

    def test_default_order_configuration_and_sigint_cleanup(self):
        outsider = subprocess.Popen(["sleep", "3600"])
        self.addCleanup(outsider.wait)
        self.addCleanup(outsider.terminate)
        process, output = self.start(ECG_TEST_PORT="44007", ECG_TEST_WS="/custom/ecg", HOST="0.0.0.0",
                                     VITE_ECG_API_URL="http://192.0.2.1:4000")
        self.wait_ready(process, output)
        names = self.names()
        self.assertLess(names.index("ports"), names.index("tls"))
        self.assertLess(names.index("tls"), names.index("wifi"))
        self.assertLess(names.index("wifi"), names.index("firmware"))
        self.assertLess(names.index("firmware"), names.index("backend-start"))
        self.assertLess(names.index("backend-ready"), names.index("frontend-start"))
        backend = next(e for e in self.events() if e["event"] == "backend-start")
        frontend = next(e for e in self.events() if e["event"] == "frontend-start")
        self.assertEqual(backend["cwd"], str(self.repo / "backend"))
        self.assertEqual(backend["env"]["HOST"], "127.0.0.1")
        self.assertEqual(backend["env"]["PORT"], "44007")
        self.assertEqual(backend["env"]["WS_PATH"], "/custom/ecg")
        self.assertEqual(frontend["env"]["VITE_ECG_API_URL"], "http://127.0.0.1:44007")
        self.assertEqual(frontend["env"]["VITE_ECG_WS_URL"], "ws://127.0.0.1:44007/custom/ecg")
        self.assertEqual(frontend["args"], ["run", "dev", "--", "--host", "127.0.0.1", "--port", "5173", "--strictPort"])
        process.send_signal(signal.SIGINT)
        self.assertEqual(process.wait(timeout=8), 130)
        self.assert_stopped()
        self.assertIsNone(outsider.poll())

    def test_skip_tls_preserves_mqtt_setting_and_sigterm_cleanup(self):
        process, output = self.start("--sin-tls", ECG_MQTT_DISABLED="true")
        self.wait_ready(process, output)
        self.assertNotIn("tls", self.names())
        self.assertNotIn("firmware", self.names())
        self.assertNotIn("wifi", self.names())
        backend = next(e for e in self.events() if e["event"] == "backend-start")
        self.assertEqual(backend["env"]["ECG_MQTT_DISABLED"], "true")
        process.send_signal(signal.SIGTERM)
        self.assertEqual(process.wait(timeout=8), 143)
        self.assert_stopped()

    def test_check_does_not_update_tls_start_services_or_create_logs(self):
        process, output = self.start("--check")
        self.assertEqual(process.wait(timeout=5), 0, output.read_text())
        self.assertEqual(self.names(), ["ports"])
        self.assertFalse((self.repo / "private").exists())

    def test_tls_failure_prevents_services(self):
        process, output = self.start(ECG_TEST_FAIL="tls")
        self.assertEqual(process.wait(timeout=5), 1)
        self.assertEqual(self.names(), ["ports", "tls"])
        self.assertIn("Falló la actualización TLS", output.read_text())

    def test_skip_firmware_still_updates_tls_and_starts_web(self):
        process, output = self.start("--sin-firmware")
        self.wait_ready(process, output)
        self.assertIn("tls", self.names())
        self.assertIn("wifi", self.names())
        self.assertNotIn("firmware", self.names())

    def test_skip_wifi_preserves_other_startup_steps(self):
        process, output = self.start("--sin-ajuste-wifi")
        self.wait_ready(process, output)
        self.assertNotIn("wifi", self.names())
        self.assertIn("tls", self.names())
        self.assertIn("firmware", self.names())
        self.assertIn("frontend-ready", self.names())

    def test_wifi_failure_does_not_prevent_web(self):
        process, output = self.start(ECG_TEST_FAIL="wifi")
        self.wait_ready(process, output)
        self.assertIn("no se pudo comprobar el ahorro Wi-Fi", output.read_text())
        self.assertIn("frontend-ready", self.names())

    def test_explicit_usb_port_and_private_log_passed_as_separate_arguments(self):
        port = "/dev/serial/by-id/usb ECG"
        process, output = self.start("--sin-tls", "--puerto", port)
        self.wait_ready(process, output)
        args = next(e["args"] for e in self.events() if e["event"] == "firmware")
        self.assertEqual(args[args.index("--port") + 1], port)
        self.assertEqual(args[args.index("--project-dir") + 1], str(self.repo / "firmware/ecg-device"))
        self.assertTrue(args[args.index("--log-file") + 1].startswith(str(self.repo / "private/arranque")))

    def test_failed_firmware_does_not_prevent_replay_web(self):
        process, output = self.start(ECG_TEST_FAIL="firmware")
        self.wait_ready(process, output)
        self.assertIn("no se completó la preparación del firmware", output.read_text())
        self.assertIn("frontend-ready", self.names())

    def test_sigterm_during_firmware_stops_its_child_before_starting_web(self):
        process, output = self.start("--sin-tls", ECG_TEST_FIRMWARE_WAIT="1")
        deadline = time.monotonic() + 5
        while "firmware-child" not in self.names():
            if process.poll() is not None or time.monotonic() >= deadline:
                self.fail(output.read_text())
            time.sleep(0.03)
        process.send_signal(signal.SIGTERM)
        self.assertEqual(process.wait(timeout=8), 143)
        self.assert_stopped()
        self.assertNotIn("backend-start", self.names())

    def test_failed_helper_cannot_leave_a_firmware_worker_alive(self):
        process, output = self.start("--sin-tls", ECG_TEST_FIRMWARE_ORPHAN="1")
        self.wait_ready(process, output)
        child = next(e["pid"] for e in self.events() if e["event"] == "firmware-child")
        self.assertFalse(self.running(child))
        self.assertIn("Cerrando procesos pendientes", output.read_text())

    def test_firmware_confirmation_keeps_interactive_stdin_in_its_process_group(self):
        master, slave = os.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        process, output = self.start("--sin-tls", input_fd=slave, ECG_TEST_FIRMWARE_PROMPT="1")
        deadline = time.monotonic() + 5
        while "firmware-prompt" not in self.names():
            if process.poll() is not None or time.monotonic() >= deadline:
                self.fail(output.read_text())
            time.sleep(0.03)
        self.assertTrue(next(e["tty"] for e in self.events() if e["event"] == "firmware-prompt"))
        self.assertNotIn("backend-start", self.names())
        os.write(master, b"SI\n")
        self.wait_ready(process, output)
        self.assertEqual(next(e["answer"] for e in self.events() if e["event"] == "firmware-answer"), "SI")

    def test_invalid_firmware_options_rejected_before_tls(self):
        for args in (("--puerto",), ("--puerto", "--check"),
                     ("--puerto", "/dev/ttyUSB0", "--sin-firmware")):
            with self.subTest(args=args):
                process, output = self.start(*args)
                self.assertEqual(process.wait(timeout=5), 1, output.read_text())
        self.assertEqual(self.events(), [])

    def test_backend_start_failure_prevents_frontend(self):
        process, output = self.start(ECG_TEST_FAIL="backend")
        self.assertEqual(process.wait(timeout=8), 1)
        self.assertNotIn("frontend-start", self.names())
        self.assertIn("backend terminó durante el arranque", output.read_text())
        self.assert_stopped()

    def test_frontend_start_failure_stops_backend_and_descendant(self):
        process, output = self.start(ECG_TEST_FAIL="frontend")
        self.assertEqual(process.wait(timeout=8), 1)
        self.assertIn("frontend terminó durante el arranque", output.read_text())
        self.assert_stopped()

    def test_busy_port_rejected_before_tls(self):
        process, _ = self.start(ECG_TEST_PORT_BUSY="1")
        self.assertEqual(process.wait(timeout=5), 1)
        self.assertEqual(self.names(), ["ports"])

    def test_missing_dependency_rejected_before_tls(self):
        process, output = self.start(ECG_TEST_DEPENDENCY_FAIL="1")
        self.assertEqual(process.wait(timeout=5), 1)
        self.assertEqual(self.events(), [])
        self.assertIn("No se cumplen los requisitos", output.read_text())

    def test_second_launcher_cannot_update_tls_or_start_services(self):
        first, output = self.start()
        self.wait_ready(first, output)
        second, second_output = self.start()
        self.assertEqual(second.wait(timeout=5), 1)
        self.assertIn("Ya hay un lanzador ECG activo", second_output.read_text())
        self.assertEqual(self.names().count("tls"), 1)
        self.assertEqual(self.names().count("backend-start"), 1)
        self.assertIsNone(first.poll())

    def test_runtime_failure_stops_remaining_service(self):
        process, output = self.start("--sin-tls")
        self.wait_ready(process, output)
        (self.root / "backend.fail").touch()
        self.assertEqual(process.wait(timeout=8), 1)
        self.assertIn("Uno de los servicios ha terminado", output.read_text())
        self.assert_stopped()

    def test_help_and_unknown_option_have_no_service_side_effects(self):
        process, output = self.start("--help")
        self.assertEqual(process.wait(timeout=5), 0)
        self.assertIn("--sin-tls", output.read_text())
        process, output = self.start("--unknown")
        self.assertEqual(process.wait(timeout=5), 1)
        self.assertIn("Opción desconocida", output.read_text())
        self.assertEqual(self.events(), [])
        self.assertFalse((self.repo / "private").exists())


if __name__ == "__main__":
    unittest.main()
