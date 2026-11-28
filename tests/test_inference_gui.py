"""Verify launcher boundaries without opening ports, cameras, or a real rollout."""
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("inference_gui", ROOT / "src/cuk_robotics/teleoperation/inference_gui.py")
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class InferenceGUICommandTests(unittest.TestCase):
    def test_five_tasks_use_exact_distinct_prompts_and_masked_stir(self):
        self.assertEqual(len(MODULE.TASKS), 5)
        self.assertEqual(len({t.text for t in MODULE.TASKS}), 5)
        self.assertEqual(MODULE.TASKS[-1].text, "Stir the mixture in the cup with the muddler.")
        self.assertTrue(MODULE.TASKS[-1].dataset.endswith("_masked"))
        for task in MODULE.TASKS:
            args = MODULE.infer_command("python.exe", "policy folder", task.dataset, task.text)
            self.assertEqual(args[2], "infer")
            self.assertEqual(args[args.index("--task") + 1], task.text)
            self.assertNotIn("--no-target-limit", args)
            self.assertNotIn("--return-to-initial-position", args)
            self.assertNotIn("--push-to-hub", args)

    def test_explicit_motion_options_and_reject_nonfinite_or_invalid_rate(self):
        args = MODULE.infer_command("p", "m", "d", "task", no_target_limit=True, return_to_initial=True)
        self.assertIn("--no-target-limit", args)
        self.assertIn("--return-to-initial-position", args)
        for seconds, fps in (("nan", "30"), ("inf", "30"), ("-1", "30"), ("1", "0"), ("1", "1.5")):
            with self.assertRaises(ValueError):
                MODULE.infer_command("p", "m", "d", "task", seconds, fps)

    def test_powershell_quotes_literal_task_and_paths(self):
        command = MODULE.powershell_command(["C:/Robot's folder/python.exe", "$(unexpected); `value`", "two words"])
        self.assertIn("'C:/Robot''s folder/python.exe'", command)
        self.assertIn("'$(unexpected); `value`'", command)
        self.assertIn("$env:HF_HUB_OFFLINE = '1'", command)

    def test_config_stamp_tracks_external_hardware_changes(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(MODULE, "BASE", Path(directory)):
            base = Path(directory)
            (base / "configs/local").mkdir(parents=True)
            hardware = base / "configs/local/hardware.json"
            hardware.write_text(json.dumps({"robot": {"calibration_dir": "calibration/custom"}}))
            (base / "calibration/custom").mkdir(parents=True)
            calibration = base / "calibration/custom/arm.json"
            calibration.write_text("{}")
            args = MODULE.infer_command("p", "m", "d", "task")
            stamp = MODULE.configuration_stamp(args)
            calibration.write_text('{"changed":true}')
            self.assertNotEqual(stamp, MODULE.configuration_stamp(args))

    def test_console_uses_existing_entrypoint_and_retains_keyboard_interrupt(self):
        streams = []
        def interrupt(*args, **kwargs):
            streams.append(MODULE.sys.stderr)
            raise KeyboardInterrupt

        with tempfile.TemporaryDirectory() as directory, \
                patch.object(MODULE.runpy, "run_path", side_effect=interrupt) as run, \
                patch("builtins.input", return_value=""), patch.object(MODULE.sys, "argv", []):
            code = MODULE.run_console_session(Path(directory) / "log.txt", ["infer", "--task", "task"])
            self.assertEqual(code, 130)
            self.assertEqual(run.call_args.args[0], str(ROOT / "scripts/run_robot.py"))
            # logging.shutdown may retain this stream after its log file closes.
            streams[0].flush()

    def test_legacy_console_encoding_keeps_utf8_log_and_shutdown(self):
        with tempfile.TemporaryDirectory() as directory, \
                io.TextIOWrapper(io.BytesIO(), encoding="cp1252") as console, \
                patch.object(MODULE.sys, "stdout", console), patch.object(MODULE.sys, "stderr", console), \
                patch.object(MODULE.sys, "argv", []), patch.object(MODULE.runpy, "run_path", side_effect=KeyboardInterrupt), \
                patch("builtins.input", return_value="") as dismiss:
            logfile = Path(directory) / "rollout.log"
            self.assertEqual(MODULE.run_console_session(logfile, ["infer"]), 130)
            self.assertIn("Ctrl+C 종료 요청이 처리되었습니다.", logfile.read_text(encoding="utf-8"))
            self.assertIn(b"Ctrl+C", console.buffer.getvalue())
            dismiss.call_args.args[0].encode("cp1252")


@unittest.skipUnless(importlib.util.find_spec("tkinter"), "Tkinter is not installed")
class InferenceGUIInteractionTests(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError as error:
            self.skipTest(str(error))
        self.root.withdraw()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(self.root.destroy)
        self.base_patch = patch.object(MODULE, "BASE", Path(self.temp.name))
        self.settings_patch = patch.object(MODULE, "SETTINGS", Path(self.temp.name) / "config.json")
        self.base_patch.start()
        self.settings_patch.start()
        self.addCleanup(self.base_patch.stop)
        self.addCleanup(self.settings_patch.stop)
        self.gui = MODULE.InferenceGUI(self.root)
        self.gui.python.set(sys.executable)
        self.gui.policy.set("model")

    def test_setting_changes_require_new_check_and_ready_confirmation(self):
        self.gui.checked = MODULE.configuration_stamp(self.gui.args())
        self.gui.ready.set(True)
        self.assertEqual(str(self.gui.run_button["state"]), "normal")
        self.gui.duration.set("10")
        self.assertIsNone(self.gui.checked)
        self.assertFalse(self.gui.ready.get())
        self.assertEqual(str(self.gui.run_button["state"]), "disabled")

    def test_stale_external_file_blocks_launch_even_when_button_was_enabled(self):
        self.gui.checked = MODULE.configuration_stamp(self.gui.args())
        self.gui.ready.set(True)
        hardware = MODULE.BASE / "configs/local/hardware.json"
        hardware.parent.mkdir(parents=True)
        hardware.write_text('{"robot":{}}')
        with patch.object(MODULE.subprocess, "Popen") as popen, patch("tkinter.messagebox.showerror"):
            self.gui.run()
        popen.assert_not_called()

    def test_run_is_single_session_with_offline_environment_and_no_shell(self):
        self.gui.checked = MODULE.configuration_stamp(self.gui.args())
        self.gui.ready.set(True)
        child = Mock()
        with patch.object(MODULE.subprocess, "Popen", return_value=child) as popen:
            self.gui.run()
        command = popen.call_args.args[0]
        self.assertIn("--console-session", command)
        self.assertIn("infer", command)
        self.assertNotIn("--validate-only", command)
        self.assertNotIn("shell", popen.call_args.kwargs)
        self.assertEqual(popen.call_args.kwargs["env"]["HF_HUB_OFFLINE"], "1")
        self.assertIs(self.gui.process, child)
        self.assertIsNone(self.gui.checked)
        self.assertEqual(str(self.gui.run_button["state"]), "disabled")

    def test_check_worker_only_invokes_environment_probe_and_validate_only(self):
        self.gui.checked = None
        child = Mock()
        child.__enter__ = Mock(return_value=child)
        child.__exit__ = Mock(return_value=False)
        child.stdout = iter(["validation output\n"])
        child.wait.return_value = 0
        class InlineThread:
            def __init__(self, target, **kwargs):
                self.target = target

            def start(self):
                self.target()

        with patch.object(MODULE.threading, "Thread", InlineThread), \
                patch.object(MODULE.subprocess, "Popen", return_value=child) as popen:
            self.gui.check()
        self.assertEqual(popen.call_count, 2)
        self.assertIn("-c", popen.call_args_list[0].args[0])
        self.assertIn("--validate-only", popen.call_args_list[1].args[0])
        self.gui.poll()
        self.assertIsNotNone(self.gui.checked)
        self.assertEqual(str(self.gui.run_button["state"]), "disabled")


if __name__ == "__main__":
    unittest.main()
