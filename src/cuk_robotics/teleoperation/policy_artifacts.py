"""Locate, verify, and prepare LeRobot checkpoints for local inference."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


PROCESSORS = ("policy_preprocessor.json", "policy_postprocessor.json")
FILES = ("config.json", *PROCESSORS, "model.safetensors")
REWRITTEN = {"config.json", "policy_preprocessor.json"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_catalog(path):
    catalog = read_json(path)
    if catalog["default_model"] not in catalog["models"]:
        raise ValueError("The default model must be registered in the catalog.")
    return catalog


def checkpoint_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def file_matches(path, digest=None):
    return path.is_file() and path.stat().st_size > 0 and (
        digest is None or checkpoint_hash(path) == digest
    )


def require_file(path, digest=None):
    if not path.is_file() or not path.stat().st_size:
        raise FileNotFoundError(f"Missing or empty file: {path}")
    if digest and checkpoint_hash(path) != digest:
        raise ValueError(f"SHA-256 mismatch: {path}")


def filename(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", value):
        raise ValueError(f"Expected a checkpoint filename: {value!r}")
    return value


def state_files(pipelines):
    return tuple(dict.fromkeys(
        filename(step["state_file"])
        for pipeline in pipelines
        for step in pipeline["steps"]
        if step.get("state_file")
    ))


def inspect_checkpoint(path, hashes, *, adapted=False):
    expected = {filename(name): digest for name, digest in hashes.items() if not adapted or name not in REWRITTEN}
    for name in dict.fromkeys((*FILES, *expected)):
        require_file(path / name, expected.get(name))
    config = read_json(path / "config.json")
    pre, post = (read_json(path / name) for name in PROCESSORS)
    for name in state_files((pre, post)):
        if name not in expected:
            require_file(path / name)
    return config, pre


def tokenizer_config(preprocessor):
    steps = [step for step in preprocessor["steps"] if step["registry_name"] == "tokenizer_processor"]
    if len(steps) != 1:
        raise ValueError("Embedded SmolVLA requires one tokenizer processor.")
    return steps[0]["config"]


def adapted_config_digest(config, preprocessor):
    """Fingerprint the original settings except for the localized fields."""
    config = dict(config)
    for key in ("vlm_model_name", "load_vlm_weights", "pretrained_path", "push_to_hub"):
        config.pop(key, None)
    preprocessor = json.loads(json.dumps(preprocessor))
    tokenizer_config(preprocessor).pop("tokenizer_name", None)
    normalized = json.dumps([config, preprocessor], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def extract_archive(archive, destination, member_dir, files):
    command = "tar.exe" if os.name == "nt" else "bsdtar"
    extractor = shutil.which(command)
    if extractor is None:
        raise FileNotFoundError(f"{command} with 7z support is required to extract {archive.name}.")
    members = [f"{member_dir}/{name}" if member_dir else name for name in files]
    subprocess.run([extractor, "-xf", str(archive), "-C", str(destination), *members], check=True)
    source = destination / member_dir
    if source.is_symlink() or any((source / name).is_symlink() for name in files):
        raise ValueError(f"Expected regular checkpoint files in {archive.name}.")
    return source


def published_directory(parent, name, staging, *, valid):
    """Publish a complete directory while retaining any previous invalid copy."""
    target = parent / name
    if target.exists():
        if valid(target):
            return target
        target = parent / f"{name}-{staging.parent.name}"
    try:
        staging.rename(target)
    except OSError:
        if valid(target):
            return target
        raise
    return target


class PolicyArtifacts:
    def __init__(self, project_root, *, offline=False):
        self.root = Path(project_root).resolve()
        self.cache = self.root / "outputs/policy_inference"
        self.offline = offline or os.environ.get("HF_HUB_OFFLINE", "").upper() in {"1", "TRUE", "YES", "ON"}

    def hub_folder(self, reference):
        repo = reference["repo_id"]
        revision = reference["revision"]
        repo_type = reference.get("repo_type", "model")
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*/[A-Za-z0-9_][A-Za-z0-9_.-]*", repo):
            raise ValueError(f"Expected an owner/repository Hugging Face ID: {repo!r}")
        if not re.fullmatch(r"[0-9a-fA-F]{40}", revision):
            raise ValueError(f"Specify a full Hugging Face commit SHA for {repo}.")
        if repo_type not in {"model", "dataset"}:
            raise ValueError(f"Unsupported Hugging Face repository type: {repo_type}")
        return self.cache / repo_type / repo / revision

    def hub_file(self, reference, name, digest=None):
        """Use the pinned Hugging Face cache entry before making an HTTP request."""
        hint = f"{reference['repo_id']}@{reference['revision']}/{name}"
        try:
            from huggingface_hub import hf_hub_download
            from huggingface_hub.errors import HfHubHTTPError, LocalEntryNotFoundError
            from httpx import RequestError
        except ImportError as error:
            raise FileNotFoundError(f"{hint} is missing locally. Install huggingface_hub to access the Hub cache.") from error
        args = dict(repo_id=reference["repo_id"], filename=name, revision=reference["revision"],
                    repo_type=reference.get("repo_type", "model"))
        try:
            cached = Path(hf_hub_download(**args, local_files_only=True))
        except LocalEntryNotFoundError:
            cached = None
        if cached is not None and file_matches(cached, digest):
            return cached
        if self.offline:
            raise FileNotFoundError(f"Offline mode: missing or invalid {hint} in the Hugging Face cache.")
        try:
            downloaded = Path(hf_hub_download(**args, force_download=cached is not None))
        except (HfHubHTTPError, RequestError) as error:
            raise OSError(f"Could not download {hint}: {error}") from error
        require_file(downloaded, digest)
        return downloaded

    def backbone(self, reference):
        parent = self.hub_folder(reference)
        hashes = reference["files"]

        def valid(folder):
            return all(file_matches(folder / filename(name), digest) for name, digest in hashes.items())

        for folder in (parent / "backbone", *sorted(parent.glob("backbone-*")),
                       *(self.root / path for path in reference.get("local_dirs", ()))):
            if valid(folder):
                return folder.resolve()
        parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=parent) as temporary:
            staging = Path(temporary) / "backbone"
            staging.mkdir()
            for name, digest in hashes.items():
                shutil.copyfile(self.hub_file(reference, filename(name), digest), staging / name)
            return published_directory(parent, "backbone", staging, valid=valid).resolve()

    def dataset(self, reference):
        parent = self.hub_folder(reference) if "repo_id" in reference else None
        local_dirs = [self.root / path for path in reference.get("local_dirs", ())]
        if parent is not None:
            local_dirs.insert(0, parent)
        for folder in local_dirs:
            try:
                schema = read_json(folder / "meta/info.json")
                if isinstance(schema["features"], dict) and schema["fps"] > 0:
                    return folder
            except (OSError, ValueError, KeyError, TypeError):
                continue
        if parent is None:
            paths = ", ".join(str(path / "meta/info.json") for path in local_dirs)
            raise FileNotFoundError(f"Dataset metadata is missing or invalid: {paths}")
        try:
            info = self.hub_file(reference, "meta/info.json")
            schema = read_json(info)
            if not isinstance(schema.get("features"), dict) or not schema.get("fps", 0) > 0:
                raise ValueError(f"Invalid dataset metadata: {info}")
        except FileNotFoundError as error:
            paths = ", ".join(str(path / "meta/info.json") for path in local_dirs)
            raise FileNotFoundError(f"{error} Checked local metadata: {paths}") from error
        metadata = parent / "meta"
        metadata.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=metadata) as temporary:
            staged = Path(temporary) / "info.json"
            shutil.copyfile(info, staged)
            staged.replace(metadata / "info.json")
        return parent

    def policy(self, model_id, source, backbone_reference):
        kind = source["kind"]
        if kind not in {"local", "hub", "archive"}:
            raise ValueError(f"Unknown policy source type: {kind}")
        hashes = source.get("files", {})
        local_dirs = [self.root / path for path in source.get("local_dirs", ())]
        if kind == "local":
            local_dirs.insert(0, self.root / source["path"])
        else:
            parent = self.hub_folder(source)

        def ready(folder):
            try:
                config, pre = inspect_checkpoint(folder, hashes, adapted=backbone_reference is not None)
                if backbone_reference is not None:
                    backbone_path = (self.root / config["vlm_model_name"]).resolve()
                    tokenizer_path = (self.root / tokenizer_config(pre)["tokenizer_name"]).resolve()
                    signature = source.get("adapted_config_sha256")
                    return (config["type"] == "smolvla" and config["load_vlm_weights"] is False
                            and config.get("push_to_hub") is False and backbone_path == tokenizer_path
                            and (signature is None or adapted_config_digest(config, pre) == signature)
                            and all(file_matches(backbone_path / filename(name), digest)
                                    for name, digest in backbone_reference["files"].items()))
                return True
            except (OSError, ValueError, KeyError, TypeError):
                return False

        if kind == "local":
            folder = local_dirs[0]
            if backbone_reference is None:
                inspect_checkpoint(folder, hashes)
            elif not ready(folder):
                raise ValueError(f"The local checkpoint needs a prepared backbone: {folder}")
            return folder

        for folder in (parent / "runtime", *sorted(parent.glob("runtime-*")), *local_dirs):
            if folder.is_dir() and ready(folder):
                return folder

        parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=parent) as temporary:
            staging = Path(temporary) / "checkpoint"
            staging.mkdir()
            original = self.find_original(source, local_dirs, staging, hashes)
            config, pre = inspect_checkpoint(original, hashes)
            if original != staging:
                pipelines = pre, read_json(original / PROCESSORS[1])
                for name in (*FILES, *state_files(pipelines)):
                    shutil.copyfile(original / name, staging / name)
            if backbone_reference is not None:
                self.localize_smolvla(config, pre, staging, backbone_reference)
            if not ready(staging):
                raise ValueError(f"Prepared checkpoint could not be verified: {model_id}")
            return published_directory(parent, "runtime", staging, valid=ready)

    def find_original(self, source, local_dirs, staging, hashes):
        for folder in local_dirs:
            try:
                inspect_checkpoint(folder, hashes)
            except (OSError, ValueError, KeyError, TypeError):
                continue
            return folder
        if source["kind"] == "archive":
            archive_name = filename(source["archive_file"])
            digest = source["archive_sha256"]
            candidates = [self.root / path for path in source.get("archive_paths", ())]
            archive = next((path for path in candidates if file_matches(path, digest)), None)
            if archive is None:
                try:
                    archive = self.hub_file(source, archive_name, digest)
                except FileNotFoundError as error:
                    paths = ", ".join(map(str, (*local_dirs, *candidates)))
                    raise FileNotFoundError(f"{error} Checked local checkpoint and archive paths: {paths}") from error
            member_dir = source.get("member_dir", "")
            if member_dir:
                filename(member_dir)
            files = tuple(dict.fromkeys((*FILES, *map(filename, hashes))))
            return extract_archive(archive, staging.parent, member_dir, files)

        try:
            for name in ("config.json", *PROCESSORS):
                shutil.copyfile(self.hub_file(source, name, hashes.get(name)), staging / name)
            pipelines = [read_json(staging / name) for name in PROCESSORS]
            for name in (*state_files(pipelines), "model.safetensors"):
                shutil.copyfile(self.hub_file(source, name, hashes.get(name)), staging / name)
        except FileNotFoundError as error:
            paths = ", ".join(map(str, local_dirs))
            raise FileNotFoundError(f"{error} Checked local checkpoints: {paths or '(none registered)'}") from error
        return staging

    def localize_smolvla(self, config, preprocessor, folder, reference):
        if config.get("type") != "smolvla" or config.get("use_peft"):
            raise ValueError("Embedded VLM preparation requires a complete SmolVLA checkpoint.")
        backbone = str(self.backbone(reference))
        config.update(vlm_model_name=backbone, load_vlm_weights=False, pretrained_path=None,
                      push_to_hub=False)
        tokenizer_config(preprocessor)["tokenizer_name"] = backbone
        for name, value in (("config.json", config), (PROCESSORS[0], preprocessor)):
            (folder / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
