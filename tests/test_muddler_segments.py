import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cuk_robotics.muddler_segments import INSERT, RETRIEVE, Segment, build_segments, read_cuts
from cuk_robotics.top_variants import RAW, TOP, WRISTS, export_variant


class MuddlerCutsTest(unittest.TestCase):
    def cuts(self, csv_text, lengths, offsets):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "cuts.csv"
            path.write_text(csv_text, encoding="utf-8-sig")
            return read_cuts(path, lengths, 30, offsets)

    def test_per_episode_cut_and_optional_gap(self):
        self.assertEqual(self.cuts("episode,cut_s,retrieve_start_s\n2,0.3,0.5\n1,0.25,\n", [20, 22], [0, 0]), [
            Segment(0, INSERT, 0, 8), Segment(0, RETRIEVE, 8, 20),
            Segment(1, INSERT, 0, 9), Segment(1, RETRIEVE, 15, 22),
        ])

    def test_shared_mp4_timestamp_converts_to_episode_local_frame(self):
        self.assertEqual(self.cuts("episode,cut_s\n1,0.2\n2,1.3\n", [30, 30], [0, 30])[-2:], [
            Segment(1, INSERT, 0, 9), Segment(1, RETRIEVE, 9, 30),
        ])

    def test_rejects_invalid_or_missing_boundaries(self):
        for csv_text in ("episode,cut_s\n1,0\n", "episode,cut_s\n1,1\n", "episode,cut_s\n1,NaN\n",
                         "episode,cut_s\n1,0.2\n1,0.3\n", "episode,cut_s\n",
                         "episode,cut_s,retrieve_start_s\n1,0.4,0.2\n"):
            with self.subTest(csv_text=csv_text), self.assertRaises(ValueError):
                self.cuts(csv_text, [30], [0])


@unittest.skipUnless(importlib.util.find_spec("lerobot"), "Requires LeRobot environment")
class MuddlerDatasetTest(unittest.TestCase):
    def test_writes_aligned_videos_and_unchanged_joint_values(self):
        import numpy as np
        from lerobot.datasets.lerobot_dataset import LeRobotDataset

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, output, cuts = root / "source", root / "output", root / "cuts.csv"
            cameras = sorted(WRISTS | {TOP, RAW})
            features = {key: {"dtype": "video", "shape": (32, 32, 3), "names": ["height", "width", "channels"]}
                        for key in cameras}
            for key in ("action", "observation.state"):
                features[key] = {"dtype": "float32", "shape": (2,), "names": ["joint_1", "joint_2"]}
            original = LeRobotDataset.create("local/source", 30, features, root=source,
                                             video_backend="pyav", encoder_threads=2)
            for episode in range(2):
                for frame_index in range(10):
                    state = np.array([episode * 100 + frame_index, frame_index], dtype=np.float32)
                    images = {key: np.full((32, 32, 3), 35 + camera * 30 + 3 * frame_index + 10 * episode, np.uint8)
                              for camera, key in enumerate(cameras)}
                    original.add_frame({**images, "action": state + 0.25, "observation.state": state, "task": "full task"})
                original.save_episode(parallel_encoding=False)
            original.finalize()
            overlay = b"synthetic overlay provenance"
            (source / "top_overlay.png").write_bytes(overlay)
            (source / "top_pair.json").write_text(json.dumps({
                "version": 1, "raw_feature": RAW, "masked_feature": TOP, "overlay_sha256": hashlib.sha256(overlay).hexdigest(),
            }), encoding="utf-8")
            cuts.write_text("episode,cut_s,retrieve_start_s\n1,0.10,\n2,0.433333,0.50\n", encoding="utf-8")
            plan = build_segments(source, cuts, output, "local/split", time_reference="top-video", validate_only=True)
            self.assertEqual((plan["output_episodes"], plan["output_frames"]), (4, 18))
            self.assertFalse(output.exists())
            self.assertEqual(build_segments(source, cuts, output, "local/split", time_reference="top-video"), plan)
            self.assertFalse((output / "EXPORT_INCOMPLETE").exists())
            for phase, task, ranges in (("insert", INSERT, (range(3), range(3))),
                                        ("retrieve", RETRIEVE, (range(3, 10), range(5, 10)))):
                dataset_root = output / phase
                result = LeRobotDataset(f"local/split_{phase}", root=dataset_root, video_backend="pyav")
                self.assertEqual(result.num_episodes, 2)
                self.assertEqual(plan["datasets"][phase]["frames"], len(result))
                self.assertEqual(set(result.meta.tasks.index), {task})
                index = 0
                for episode, frames in enumerate(ranges):
                    for local_index, frame_index in enumerate(frames):
                        frame = result[index]
                        index += 1
                        self.assertEqual((int(frame["episode_index"]), int(frame["frame_index"]), frame["task"]),
                                         (episode, local_index, task))
                        self.assertAlmostEqual(float(frame["timestamp"]), local_index / 30)
                        expected = np.array([episode * 100 + frame_index, frame_index], dtype=np.float32)
                        np.testing.assert_array_equal(frame["observation.state"].numpy(), expected)
                        np.testing.assert_array_equal(frame["action"].numpy(), expected + 0.25)
                        for camera, key in enumerate(cameras):
                            self.assertAlmostEqual(float(frame[key].mean()) * 255,
                                                   35 + camera * 30 + 3 * frame_index + 10 * episode, delta=6)
                self.assertEqual(index, len(result))
                for key in cameras:
                    self.assertEqual(len(list((dataset_root / "videos" / key).rglob("*.mp4"))), 1)
                for variant in ("raw", "masked"):
                    self.assertEqual(export_variant(dataset_root, root / f"{phase}_{variant}", variant)["episodes"], 2)
