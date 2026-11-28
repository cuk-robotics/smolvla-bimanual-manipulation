"""Prepare a policy or delegate one beverage task to the official LeRobot rollout."""

import argparse
import math
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "configs/inference/models.json"
sys.path.insert(0, str(ROOT / "src"))

from cuk_robotics.teleoperation.policy_artifacts import PolicyArtifacts, load_catalog


def show_models(catalog):
    for model_id, model in catalog["models"].items():
        source = model["source"]
        label = " (default)" if model_id == catalog["default_model"] else ""
        origin = f"{source['repo_id']}@{source['revision']}" if "repo_id" in source else source["path"]
        print(f"{model_id}{label}  {origin}")
        print("  Tasks: " + ", ".join(f"{task} [{route['top']}]" for task, route in model["tasks"].items()))


def rollout(project_root, policy, dataset, instruction, defaults, duration_s, *, validate_only):
    command = [
        sys.executable, str(ROOT / "scripts/run_robot.py"), "infer",
        "--project-root", str(project_root), "--policy-path", str(policy),
        "--dataset-root", str(dataset), "--task", instruction,
        "--wrist-fourcc", defaults["wrist_fourcc"], "--device", defaults["device"],
        "--fps", str(defaults["fps"]), "--duration-s", str(duration_s),
    ]
    if validate_only:
        command.append("--validate-only")
    offline = dict(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1")
    with subprocess.Popen(command, cwd=project_root, env=os.environ | offline) as process:
        while True:
            try:
                return process.wait()
            except KeyboardInterrupt:
                # Both processes share the console signal. Let rollout disconnect its devices.
                continue


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=CATALOG, help="Alternative model catalog")
    parser.add_argument("--project-root", type=Path, default=ROOT, help="Base for local assets and hardware config")
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("list", help="Show model IDs and their task and top-view options")
    for name in ("prepare", "check", "run"):
        sub = modes.add_parser(name)
        sub.add_argument("--model", help="Registered model ID (uses the catalog default if omitted)")
        sub.add_argument("--offline", action="store_true", help="Use local files and Hub cache only")
        if name != "prepare":
            sub.add_argument("task", help="Task ID listed by the catalog")
            sub.add_argument("--duration-s", type=float, help="Override the registered rollout duration")
    args = parser.parse_args(argv)

    try:
        catalog = load_catalog(args.catalog)
        if args.mode == "list":
            show_models(catalog)
            return 0
        model_id = args.model or catalog["default_model"]
        model = catalog["models"].get(model_id)
        if model is None:
            parser.error(f"Unknown model {model_id!r}. Run list to see registered IDs.")
        tasks = model["tasks"]
        defaults = catalog["defaults"] | model.get("defaults", {})
        if args.mode != "prepare":
            if args.task not in tasks:
                parser.error(f"Unknown task {args.task!r} for {model_id}. Available: {', '.join(tasks)}.")
            duration_s = defaults["duration_s"] if args.duration_s is None else args.duration_s
            if not math.isfinite(duration_s) or duration_s <= 0:
                parser.error("--duration-s must be finite and positive.")

        artifacts = PolicyArtifacts(args.project_root, offline=args.offline)
        source = model["source"]
        backbone = catalog["backbones"][model["backbone"]] if "backbone" in model else None
        policy = artifacts.policy(model_id, source, backbone)
        if args.mode == "prepare":
            for dataset_id in dict.fromkeys(route["dataset"] for route in tasks.values()):
                artifacts.dataset(catalog["datasets"][dataset_id])
            print(f"{model_id} ready: {policy}", flush=True)
            return 0

        route = tasks[args.task]
        dataset = artifacts.dataset(catalog["datasets"][route["dataset"]])
        instruction = route.get("instruction") or catalog["tasks"][args.task]
        print(f"{model_id} | {instruction} | OBS top: {route['top']}", flush=True)
        if args.task in model.get("trial_tasks", ()):
            print("Comparison task. In-person task completion needs verification.", flush=True)
        if model.get("note"):
            print(model["note"], flush=True)
        return rollout(artifacts.root, policy, dataset, instruction, defaults, duration_s,
                       validate_only=args.mode == "check")
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
