"""Exercise local-first preparation, retries, and safe rollout delegation."""
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import infer_policy
import infer_w14
from cuk_robotics.teleoperation import policy_artifacts as artifacts


REVISION = "1" * 40
WEIGHTS = "model.safetensors"
STATE = "stats.safetensors"
HUB = {"kind": "hub", "repo_id": "owner/checkpoint", "revision": REVISION}
DATASET = {"repo_id": "owner/dataset", "repo_type": "dataset", "revision": REVISION}


def checkpoint(path):
    path.mkdir(parents=True, exist_ok=True)
    for name, content in {
        "config.json": b'{"type":"act"}',
        "policy_preprocessor.json": b'{"steps":[{"state_file":"stats.safetensors"}]}',
        "policy_postprocessor.json": b'{"steps":[]}',
        WEIGHTS: b"weights",
        STATE: b"processor state",
    }.items():
        (path / name).write_bytes(content)
    return path


class ArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.assets = artifacts.PolicyArtifacts(self.root)
        self.assets.offline = False
        self.upstream = checkpoint(self.root / "upstream")

    def test_explicit_local_checkpoint_never_uses_hub(self):
        with patch.object(self.assets, "hub_file") as hub:
            source = {"kind": "local", "path": "upstream"}
            self.assertEqual(self.assets.policy("custom", source, None), self.upstream)
            hub.assert_not_called()

    def test_ready_local_hub_checkpoint_never_uses_hub(self):
        source = HUB | {"local_dirs": ["upstream"], "files": {WEIGHTS: artifacts.checkpoint_hash(self.upstream / WEIGHTS)}}
        with patch.object(self.assets, "hub_file") as hub:
            self.assertEqual(self.assets.policy("cached", source, None), self.upstream)
            hub.assert_not_called()

    def test_interrupted_native_download_can_retry(self):
        parent = self.assets.hub_folder(HUB)
        def download(reference, name, digest=None):
            self.assertEqual(reference["revision"], REVISION)
            return self.upstream / name

        with patch.object(self.assets, "hub_file", side_effect=[download(HUB, "config.json"), OSError("interrupted")]):
            with self.assertRaisesRegex(OSError, "interrupted"):
                self.assets.policy("native", HUB, None)
        self.assertEqual(list(parent.iterdir()), [])

        with patch.object(self.assets, "hub_file", side_effect=download) as hub:
            ready = self.assets.policy("native", HUB, None)
            self.assertEqual(ready, parent / "runtime")
            self.assertEqual((ready / STATE).read_bytes(), b"processor state")
            hub.reset_mock()
            self.assertEqual(self.assets.policy("native", HUB, None), ready)
            hub.assert_not_called()

    def test_corrupt_prepared_weights_are_recovered_without_overwriting(self):
        source = HUB | {"files": {WEIGHTS: artifacts.checkpoint_hash(self.upstream / WEIGHTS)}}
        bad = checkpoint(self.assets.hub_folder(source) / "runtime")
        (bad / WEIGHTS).write_bytes(b"corrupted")
        with patch.object(self.assets, "hub_file", side_effect=lambda ref, name, digest=None: self.upstream / name):
            recovered = self.assets.policy("native", source, None)

        self.assertEqual((bad / WEIGHTS).read_bytes(), b"corrupted")
        self.assertEqual((recovered / WEIGHTS).read_bytes(), b"weights")
        with patch.object(self.assets, "hub_file") as hub:
            self.assertEqual(self.assets.policy("native", source, None), recovered)
            hub.assert_not_called()

    def test_archive_rejects_bad_contents_and_uses_pinned_download(self):
        bad_archive = self.root / "local.7z"
        bad_archive.write_bytes(b"damaged")
        good_archive = self.root / "hub.7z"
        good_archive.write_bytes(b"checkpoint")
        digest = artifacts.checkpoint_hash(good_archive)
        source = DATASET | {"kind": "archive", "archive_file": "export.7z", "archive_sha256": digest,
                            "archive_paths": ["local.7z"], "files": {STATE: artifacts.checkpoint_hash(self.upstream / STATE)}}
        with patch.object(self.assets, "hub_file", return_value=good_archive) as hub, \
             patch.object(artifacts, "extract_archive", return_value=self.upstream) as extract:
            ready = self.assets.policy("archive", source, None)
        hub.assert_called_once_with(source, "export.7z", digest)
        self.assertEqual(extract.call_args.args[0], good_archive)
        self.assertEqual((ready / WEIGHTS).read_bytes(), b"weights")

    def test_dataset_preparation_fetches_only_metadata_and_reuses_copy(self):
        info = self.root / "info.json"
        info.write_text('{"features":{},"fps":30}', encoding="utf-8")
        with patch.object(self.assets, "hub_file", return_value=info) as hub:
            result = self.assets.dataset(DATASET)
            self.assertEqual(self.assets.dataset(DATASET), result)
        hub.assert_called_once_with(DATASET, "meta/info.json")
        self.assertEqual(json.loads((result / "meta/info.json").read_text())["fps"], 30)

    def test_hub_cache_and_offline_mode_precede_network(self):
        class CacheMiss(Exception):
            pass

        hub = types.ModuleType("huggingface_hub")
        hub.hf_hub_download = Mock(return_value=str(self.upstream / WEIGHTS))
        errors = types.ModuleType("huggingface_hub.errors")
        errors.LocalEntryNotFoundError = CacheMiss
        errors.HfHubHTTPError = type("HfHubHTTPError", (Exception,), {})
        httpx = types.ModuleType("httpx")
        httpx.RequestError = type("RequestError", (Exception,), {})
        with patch.dict(sys.modules, {"huggingface_hub": hub, "huggingface_hub.errors": errors, "httpx": httpx}):
            self.assertEqual(self.assets.hub_file(HUB, WEIGHTS), self.upstream / WEIGHTS)
            self.assertTrue(hub.hf_hub_download.call_args.kwargs["local_files_only"])
            self.assets.offline = True
            hub.hf_hub_download.reset_mock(side_effect=True)
            hub.hf_hub_download.side_effect = CacheMiss
            with self.assertRaisesRegex(FileNotFoundError, f"owner/checkpoint@{REVISION}/{WEIGHTS}"):
                self.assets.hub_file(HUB, WEIGHTS)
            hub.hf_hub_download.assert_called_once()
            self.assertTrue(hub.hf_hub_download.call_args.kwargs["local_files_only"])

    def test_cached_edited_processor_fails_adapted_signature(self):
        pre = {"steps": [{"registry_name": "tokenizer_processor", "config": {"tokenizer_name": "hub/id", "max_length": 48}}]}
        config = {"type": "smolvla", "chunk_size": 50, "load_vlm_weights": True}
        original = artifacts.adapted_config_digest(config, pre)
        config.update(load_vlm_weights=False, vlm_model_name="local/path")
        pre["steps"][0]["config"]["tokenizer_name"] = "local/path"
        self.assertEqual(artifacts.adapted_config_digest(config, pre), original)
        pre["steps"][0]["config"]["max_length"] = 99
        self.assertNotEqual(artifacts.adapted_config_digest(config, pre), original)


class LauncherTests(unittest.TestCase):
    def test_default_and_w14_water_select_distinct_camera_conditions(self):
        cases = [([], "beverage-best-20261128", "gray-floor-masked"),
                 (["--model", "w14-02"], "w14-02", "raw"),
                 (["--model", "w14-03"], "w14-03", "masked")]
        for flags, model, top in cases:
            with self.subTest(model=model), patch.object(infer_policy, "PolicyArtifacts") as factory, \
                 patch.object(infer_policy, "rollout", return_value=0) as rollout, patch("builtins.print") as output:
                self.assertEqual(infer_policy.main(["check", "water", "--offline", *flags]), 0)
                factory.assert_called_once_with(ROOT, offline=True)
                self.assertEqual(factory.return_value.policy.call_args.args[0], model)
                self.assertEqual(rollout.call_args.args[3], "Pour water into the cup.")
                self.assertEqual(rollout.call_args.args[5], 100)
                self.assertTrue(rollout.call_args.kwargs["validate_only"])
                self.assertIn(f"OBS top: {top}", output.call_args_list[0].args[0])

    def test_retired_w14_model_is_rejected_before_preparing_policy(self):
        with patch("sys.stderr", new_callable=StringIO) as errors, \
                patch.object(infer_policy, "PolicyArtifacts") as artifacts_factory:
            with self.assertRaises(SystemExit) as rejected:
                infer_policy.main(["run", "water", "--model", "w14-01"])
        self.assertEqual(rejected.exception.code, 2)
        self.assertIn("Unknown model 'w14-01'", errors.getvalue())
        artifacts_factory.assert_not_called()

    def test_legacy_launcher_rejects_retired_model_before_delegating(self):
        with patch("sys.stderr", new_callable=StringIO) as errors, \
                patch.object(infer_w14, "infer_policy_main") as launcher:
            with self.assertRaises(SystemExit) as rejected:
                infer_w14.main(["run", "01", "water"])
        self.assertEqual(rejected.exception.code, 2)
        self.assertIn("invalid choice: '01'", errors.getvalue())
        launcher.assert_not_called()

    def test_compatibility_launcher_forwards_original_positionals(self):
        with patch.object(infer_w14, "infer_policy_main", return_value=0) as main:
            self.assertEqual(infer_w14.main(["check", "03", "insert", "--duration-s", "42", "--offline"]), 0)
        main.assert_called_once_with(["--project-root", str(ROOT), "check", "--model",
                                      "w14-03", "insert", "--duration-s", "42.0", "--offline"])

    def test_explicit_run_waits_for_official_teardown_after_interrupt(self):
        with patch.object(subprocess, "Popen") as popen:
            child = popen.return_value.__enter__.return_value
            child.wait.side_effect = (KeyboardInterrupt, 130)
            result = infer_policy.rollout(ROOT, ROOT / "model", ROOT / "data", "Task.",
                                          {"device": "cuda", "wrist_fourcc": "MJPG", "fps": 30},
                                          100, validate_only=False)
        command = popen.call_args.args[0]
        self.assertNotIn("--validate-only", command)
        self.assertNotIn("--no-target-limit", command)
        self.assertNotIn("--return-to-initial-position", command)
        self.assertEqual(popen.call_args.kwargs["env"]["HF_HUB_OFFLINE"], "1")
        self.assertEqual(child.wait.call_count, 2)
        self.assertEqual(result, 130)


if __name__ == "__main__":
    unittest.main()
