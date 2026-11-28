"""Compatibility entry point for existing W14 commands and local replay scripts."""

import argparse

from infer_policy import CATALOG, ROOT, load_catalog, main as infer_policy_main


_catalog = load_catalog(CATALOG)
CACHE = ROOT / "outputs/w14_models"
_backbone = _catalog["backbones"]["smolvlm2"]
BACKBONE = ROOT / _backbone["local_dirs"][0]
MODELS = {}
for _number in ("01", "02", "03"):
    _source = _catalog["models"][f"w14-{_number}"]["source"]
    MODELS[_number] = (_source["repo_id"].split("/", 1)[1], _source["revision"], _source["archive_sha256"])


def task_source(model, task):
    route = _catalog["models"][f"w14-{model}"]["tasks"][task]
    dataset = _catalog["datasets"][route["dataset"]]
    return (dataset["repo_id"].split("/", 1)[1], dataset["revision"]), route["top"]


TASKS = {task: (text, task_source("03", task)[0]) for task, text in _catalog["tasks"].items()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", default=str(ROOT))
    modes = parser.add_subparsers(dest="mode", required=True)
    for name in ("prepare", "check", "run"):
        sub = modes.add_parser(name)
        sub.add_argument("model", choices=MODELS)
        sub.add_argument("--offline", action="store_true")
        if name != "prepare":
            sub.add_argument("task", choices=TASKS)
            sub.add_argument("--duration-s", type=float)
    args = parser.parse_args(argv)
    forwarded = ["--project-root", args.project_root, args.mode, "--model", f"w14-{args.model}"]
    if args.mode != "prepare":
        forwarded.append(args.task)
        if args.duration_s is not None:
            forwarded.extend(("--duration-s", str(args.duration_s)))
    if args.offline:
        forwarded.append("--offline")
    return infer_policy_main(forwarded)


if __name__ == "__main__":
    raise SystemExit(main())
