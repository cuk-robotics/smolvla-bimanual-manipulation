"""Build separate insert and retrieve LeRobot recordings from continuous demonstrations."""

import csv
from contextlib import ExitStack, closing
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from itertools import groupby
import json
from pathlib import Path
import shutil

from cuk_robotics.top_variants import RAW, TOP, VIDEO_PATH, WRISTS, digest


INSERT = "Pick up the muddler and lower it into the cup."
RETRIEVE = "Lift the muddler out of the cup and return it to its holder."
JOINT_COLUMNS = ("observation.state", "action")
PHASES = {INSERT: "insert", RETRIEVE: "retrieve"}
SINGLE_VIDEO_LIMIT_MB = 1024 * 1024


@dataclass(frozen=True)
class Segment:
    source_episode: int
    task: str
    first: int
    stop: int


def frame_at(seconds, fps):
    try:
        value = Decimal(seconds)
        if not value.is_finite() or value < 0:
            raise ValueError
        return int((value * fps).to_integral_value(rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError, OverflowError) as error:
        raise ValueError(f"Expected nonnegative seconds, got {seconds!r}.") from error


def read_cuts(path, lengths, fps, offsets):
    cuts = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames not in (["episode", "cut_s"], ["episode", "cut_s", "retrieve_start_s"]):
            raise ValueError("CSV header must be episode,cut_s[,retrieve_start_s].")
        for row in reader:
            try:
                episode = int(row["episode"] or "")
                if not 1 <= episode <= len(lengths) or episode in cuts or None in row:
                    raise ValueError("Episode number is duplicated or outside the source.")
                offset = offsets[episode - 1]
                insert_stop = frame_at(row["cut_s"] or "", fps) - offset
                retrieve_start = frame_at(row.get("retrieve_start_s") or row["cut_s"], fps) - offset
                if not 0 < insert_stop <= retrieve_start < lengths[episode - 1]:
                    raise ValueError(f"Need 0 < insertion end <= retrieval start < {lengths[episode - 1]} frames.")
                cuts[episode] = (insert_stop, retrieve_start)
            except ValueError as error:
                raise ValueError(f"CSV line {reader.line_num}: {error}") from error
    missing = sorted(set(range(1, len(lengths) + 1)) - cuts.keys())
    if missing:
        raise ValueError(f"Missing cuts for console episode(s): {missing}.")
    return [segment for episode, length in enumerate(lengths, start=1) for segment in (
        Segment(episode - 1, INSERT, 0, cuts[episode][0]),
        Segment(episode - 1, RETRIEVE, cuts[episode][1], length),
    )]


def video_spans(source, episodes, segments, key, fps):
    prefix = f"videos/{key}/"
    for segment in segments:
        row = episodes[segment.source_episode]
        first = round(row[prefix + "from_timestamp"] * fps)
        stop = round(row[prefix + "to_timestamp"] * fps)
        if first < 0 or stop - first != row["length"]:
            raise ValueError(f"Video range differs from episode length: {key}, episode {segment.source_episode + 1}.")
        path = source / VIDEO_PATH.format(video_key=key, chunk_index=row[prefix + "chunk_index"],
                                          file_index=row[prefix + "file_index"])
        if not path.is_file():
            raise FileNotFoundError(path)
        yield path, first + segment.first, first + segment.stop


def selected_video_frames(spans, fps, shape):
    import av

    for path, group in groupby(spans, key=lambda span: span[0]):
        with av.open(str(path)) as container:
            stream = container.streams.video[0]
            stream.codec_context.thread_count = 1
            decoded = enumerate(container.decode(stream))
            for _, first, stop in group:
                for wanted in range(first, stop):
                    for index, frame in decoded:
                        if index >= wanted:
                            break
                    else:
                        raise ValueError(f"Missing video frame {wanted} in {path}.")
                    if index != wanted or frame.pts is None or abs(float(frame.pts * frame.time_base) * fps - wanted) > 0.01:
                        raise ValueError(f"Unexpected video timestamp for frame {wanted} in {path}.")
                    if (frame.height, frame.width, 3) != shape:
                        raise ValueError(f"Video shape changed in {path}.")
                    yield frame.to_ndarray(format="rgb24")


def build_segments(source, cuts, output, repo_id, *, time_reference="episode", validate_only=False):
    import numpy as np
    import pyarrow.parquet as pq

    source, output = Path(source).resolve(), Path(output).resolve()
    if source == output or source in output.parents or output in source.parents or output.exists():
        raise ValueError("Choose a new output directory separate from the source.")
    info = json.loads((source / "meta/info.json").read_text(encoding="utf-8"))
    manifest = json.loads((source / "top_pair.json").read_text(encoding="utf-8"))
    fps = info["fps"]
    if info["codebase_version"] != "v3.0" or info["video_path"] != VIDEO_PATH or type(fps) is not int or fps < 1:
        raise ValueError("Expected a LeRobot v3 video dataset with a positive integer FPS.")
    if (manifest.get("version"), manifest.get("raw_feature"), manifest.get("masked_feature")) != (1, RAW, TOP):
        raise ValueError("Expected an original paired-top recording.")
    if digest(source / "top_overlay.png") != manifest["overlay_sha256"]:
        raise ValueError("Overlay checksum mismatch.")
    features = info["features"]
    cameras = {key for key, feature in features.items() if feature["dtype"] == "video"}
    if cameras != WRISTS | {TOP, RAW}:
        raise ValueError("Expected both wrist videos and both top videos.")
    episodes = sorted(pq.read_table(source / "meta/episodes").to_pylist(), key=lambda row: row["episode_index"])
    if not episodes or [row["episode_index"] for row in episodes] != list(range(info["total_episodes"])):
        raise ValueError("Episode count or indices differ from the recording metadata.")
    lengths = [row["length"] for row in episodes]
    if sum(lengths) != info["total_frames"]:
        raise ValueError("Episode lengths differ from total_frames.")
    if time_reference not in ("episode", "top-video"):
        raise ValueError("Time reference must be episode or top-video.")
    offsets = ([round(row[f"videos/{RAW}/from_timestamp"] * fps) for row in episodes]
               if time_reference == "top-video" else [0] * len(episodes))
    segments = read_cuts(Path(cuts), lengths, fps, offsets)
    spans = {key: list(video_spans(source, episodes, segments, key, fps)) for key in sorted(cameras)}
    table = pq.read_table(source / "data", columns=["index", "episode_index", "frame_index", *JOINT_COLUMNS]).sort_by("index")
    if table["index"].to_pylist() != list(range(info["total_frames"])):
        raise ValueError("Source frame indices are missing, duplicated, or noncontiguous.")
    for index, row in enumerate(episodes):
        first, stop = row["dataset_from_index"], row["dataset_to_index"]
        view = table.slice(first, row["length"])
        if (stop - first != row["length"] or view["episode_index"].to_pylist() != [index] * row["length"]
                or view["frame_index"].to_pylist() != list(range(row["length"]))):
            raise ValueError(f"Source data rows do not match episode {index + 1}.")
    joints = {key: np.asarray(table[key].to_pylist(), dtype=np.float32) for key in JOINT_COLUMNS}
    for key, values in joints.items():
        if (features[key]["dtype"] != "float32" or list(values.shape[1:]) != features[key]["shape"]
                or not np.isfinite(values).all()):
            raise ValueError(f"Invalid joint data for {key}.")
    report = {
        "source": str(source), "fps": fps, "time_reference": time_reference, "source_episodes": len(episodes),
        "output_episodes": len(segments), "output_frames": sum(s.stop - s.first for s in segments),
        "datasets": {name: {"path": str(output / name), "repo_id": f"{repo_id}_{name}", "episodes": len(episodes),
                            "frames": sum(s.stop - s.first for s in segments if s.task == task)}
                     for task, name in PHASES.items()},
        "segments": [{"dataset": PHASES[s.task], "output_episode_index": s.source_episode, "source_episode": s.source_episode + 1,
                      "first_frame": s.first, "stop_frame_exclusive": s.stop, "task": s.task}
                     for s in segments],
    }
    if not validate_only:
        write_segments(output, info, features, episodes, segments, spans, joints, report)
    return report


def write_segments(output, info, features, episodes, segments, spans, joints, report):
    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    # The official writer regenerates indices, timestamps, task IDs, statistics and video offsets.
    dataset_features = {key: {"dtype": value["dtype"], "shape": tuple(value["shape"]), "names": value["names"]}
                        for key, value in features.items() if key in spans or key in joints}
    output.mkdir(parents=True)
    incomplete = output / "EXPORT_INCOMPLETE"
    incomplete.touch()
    with ExitStack() as stack:
        datasets = {}
        for name, spec in report["datasets"].items():
            dataset = LeRobotDataset.create(repo_id=spec["repo_id"], root=output / name, fps=info["fps"],
                                            robot_type=info["robot_type"], features=dataset_features,
                                            video_backend="pyav", encoder_threads=2,
                                            video_files_size_in_mb=SINGLE_VIDEO_LIMIT_MB)
            stack.callback(dataset.finalize)
            datasets[name] = dataset
        readers = {key: stack.enter_context(closing(selected_video_frames(
            ranges, info["fps"], dataset_features[key]["shape"]))) for key, ranges in spans.items()}
        for segment in segments:
            dataset = datasets[PHASES[segment.task]]
            offset = episodes[segment.source_episode]["dataset_from_index"]
            for index in range(offset + segment.first, offset + segment.stop):
                frame = {key: values[index] for key, values in joints.items()}
                frame.update({key: next(reader) for key, reader in readers.items()})
                dataset.add_frame({**frame, "task": segment.task})
            dataset.save_episode(parallel_encoding=False)
    for name, spec in report["datasets"].items():
        root = output / name
        verify_recording(root, spec, spans.keys(), info["fps"])
        for sidecar in ("top_pair.json", "top_overlay.png"):
            shutil.copyfile(Path(report["source"]) / sidecar, root / sidecar)
    (output / "segment_map.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    incomplete.unlink()


def verify_recording(root, spec, cameras, fps):
    import av
    import pyarrow.parquet as pq

    written = json.loads((root / "meta/info.json").read_text(encoding="utf-8"))
    if (written["total_episodes"], written["total_frames"], written["total_tasks"]) != (spec["episodes"], spec["frames"], 1):
        raise ValueError(f"Finalized counts differ from the cut plan: {root}.")
    rows = sorted(pq.read_table(root / "meta/episodes").to_pylist(), key=lambda row: row["episode_index"])
    if [row["episode_index"] for row in rows] != list(range(spec["episodes"])):
        raise ValueError(f"Finalized episode indices differ from the cut plan: {root}.")
    for key in cameras:
        path = root / VIDEO_PATH.format(video_key=key, chunk_index=0, file_index=0)
        if list((root / "videos" / key).rglob("*.mp4")) != [path]:
            raise ValueError(f"Expected one continuous MP4 for {key} in {root}.")
        with av.open(str(path)) as container:
            if container.streams.video[0].frames != spec["frames"]:
                raise ValueError(f"MP4 frame count differs from the cut plan: {path}.")
        cursor = 0
        prefix = f"videos/{key}/"
        for row in rows:
            start, stop = row[prefix + "from_timestamp"] * fps, row[prefix + "to_timestamp"] * fps
            if (row[prefix + "chunk_index"] != 0 or row[prefix + "file_index"] != 0
                    or abs(start - cursor) > 0.01 or abs(stop - (cursor + row["length"])) > 0.01):
                raise ValueError(f"Episode {row['episode_index']} is not contiguous in {path}.")
            cursor += row["length"]
        if cursor != spec["frames"]:
            raise ValueError(f"Episode lengths differ from the MP4 frame count: {path}.")
