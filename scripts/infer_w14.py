"""Prepare pinned W14 policies or run one documented task through run_robot.py."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "outputs/w14_models"
MODELS = {
    "01": ("matcha_w14_261125_01", "b7650346111000b007bbc070db3915c552254e82",
           "d9924705ece086d3e24f052aaa11f8bfb23da2ee2d1170ee259eda209a241f11"),
    "02": ("w14_261125_02", "a98ade1c252ec0b0cd9daaa855eb9647432c3a7c",
           "eb68bbd392c9a81afc269881c291822bf6bc691cc067bb962648a4f6433f87e6"),
    "03": ("matcha_w14_261125_03", "500c2d6d06b214f60a5b25877094366e631f348e",
           "197bf4c0124881a03cd3f3ea8d3ca72e9074fd86f5be3e93c9ad4fd7d3e77ef4"),
}
POWDER = ("so101_powder_masked_150", "f1a000c5f2f541ec2641c2549cb25e9d3d8b66e6")
TASKS = {
    "insert": ("Pick up the muddler and lower it into the cup.",
               ("so101_muddler_insert_p1_coffee30_matcha20_20261124_masked", "72742e8ea5a059daf49e541c08b5004bc7d8fa4d")),
    "retrieve": ("Lift the muddler out of the cup and return it to its holder.",
                 ("so101_muddler_retrieve_p1_coffee30_matcha20_20261124_masked", "b1687b4943d6fe7c4c8b02a689f67e53ef8c4e85")),
    "coffee": ("Pour coffee powder from the red-lidded container into the cup.", POWDER),
    "matcha": ("Pour green tea latte powder from the green-lidded container into the cup.", POWDER),
    "water": ("Pour water into the cup.", ("so101_water_masked_100", "2e545742789aa85da01b95888cdc7837163ce9d7")),
}
BACKBONE_REV = "7b375e1b73b11138ff12fe22c8f2822d8fe03467"
BACKBONE = CACHE / "SmolVLM2-500M-Video-Instruct" / BACKBONE_REV


def supported(model):
    return tuple(TASKS) if model == "03" else ("insert", "retrieve")


def prepare(model, runtime):
    from huggingface_hub import hf_hub_download, snapshot_download

    repo, revision, sha = MODELS[model]
    snapshot_download("HuggingFaceTB/SmolVLM2-500M-Video-Instruct", revision=BACKBONE_REV,
                      allow_patterns=["*.json", "*.txt"], local_dir=BACKBONE, token=False)
    for dataset, rev in sorted({TASKS[t][1] for t in supported(model)}):
        hf_hub_download(f"lmsforAI/{dataset}", "meta/info.json", repo_type="dataset", revision=rev,
                        local_dir=CACHE / dataset / rev, token=False)
    if runtime.is_dir():
        print(f"Prepared checkpoint already exists: {runtime}")
        return
    archive = hf_hub_download(f"Taem22n/{repo}", f"w14_261125_{model}.7z", repo_type="dataset",
                              revision=revision, local_dir=CACHE / repo, token=False)
    with open(archive, "rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != sha:
            raise ValueError(f"Archive SHA-256 mismatch: {archive}")
    # The two fine-tunes contain a subdirectory. The joint model stores files at its root.
    prefix = "" if model == "03" else "pretrained_model/"
    members = [prefix + name for name in (
        "config.json", "model.safetensors", "policy_preprocessor.json", "policy_postprocessor.json",
        "policy_preprocessor_step_5_normalizer_processor.safetensors",
        "policy_postprocessor_step_0_unnormalizer_processor.safetensors",
    )]
    runtime.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=runtime.parent) as temp:
        extracted = Path(temp) / "model"
        extracted.mkdir()
        subprocess.run(["tar", "-xf", archive, "-C", str(extracted), *members], check=True)
        source = extracted / prefix
        config_path = source / "config.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        # The full fine-tuned weights are in model.safetensors, including the VLM.
        config.update(vlm_model_name=str(BACKBONE.relative_to(ROOT)), load_vlm_weights=False,
                      pretrained_path=str(runtime.relative_to(ROOT)), push_to_hub=False)
        config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
        pre_path = source / "policy_preprocessor.json"
        pre = json.loads(pre_path.read_text(encoding="utf-8"))
        tokenizer, = (step for step in pre["steps"] if step["registry_name"] == "tokenizer_processor")
        tokenizer["config"]["tokenizer_name"] = str(BACKBONE.relative_to(ROOT))
        pre_path.write_text(json.dumps(pre, indent=2), encoding="utf-8")
        source.rename(runtime)
    print(f"Prepared {repo}@{revision}: {runtime}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    for mode in ("prepare", "check", "run"):
        cmd = sub.add_parser(mode)
        cmd.add_argument("model", choices=MODELS)
        if mode != "prepare":
            cmd.add_argument("task", choices=TASKS)
            cmd.add_argument("--duration-s", type=float, default=30)
    args = parser.parse_args()
    repo, revision, _ = MODELS[args.model]
    runtime = CACHE / repo / revision / "runtime"
    if args.mode == "prepare":
        prepare(args.model, runtime)
        return
    if args.task not in supported(args.model):
        parser.error(f"Model {args.model} supports {', '.join(supported(args.model))}.")
    task, (dataset, rev) = TASKS[args.task]
    if not runtime.is_dir():
        parser.error(f"Run prepare {args.model} first.")
    os.chdir(ROOT)
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1")
    print(f"W14 {args.model} @ {revision} | {task} | OBS: masked top", flush=True)
    sys.argv = ["run_robot.py", "infer", "--policy-path", str(runtime), "--dataset-root",
                str(CACHE / dataset / rev), "--task", task, "--wrist-fourcc", "MJPG",
                "--device", "cuda", "--fps", "30", "--duration-s", str(args.duration_s)]
    if args.mode == "check":
        sys.argv.append("--validate-only")
    from run_robot import main as run_robot
    run_robot()


if __name__ == "__main__":
    main()
