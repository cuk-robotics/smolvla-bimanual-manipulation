"""A local Tk launcher for the existing, official-rollout-backed infer command.

Importing this module never imports device libraries or connects hardware.
"""
from dataclasses import dataclass
from datetime import datetime
import json
import math
import os
from pathlib import Path
import queue
import runpy
import subprocess
import sys
import threading

BASE = Path(__file__).resolve().parents[3]
SETTINGS = BASE / "configs/local/inference_gui.json"


@dataclass(frozen=True)
class Task:
    label: str
    text: str
    dataset: str


TASKS = (
    Task("커피 가루 붓기", "Pour coffee powder from the red-lidded container into the cup.",
         "data/lerobot/lmsforAI/so101_powder_coffee_v2_merged35_20261019/merged"),
    Task("아이스티 가루 붓기", "Pour iced tea powder from the blue-lidded container into the cup.",
         "data/lerobot/lmsforAI/so101_powder_icetea_v2_merged35_20261019/merged"),
    Task("녹차라테 가루 붓기", "Pour green tea latte powder from the green-lidded container into the cup.",
         "data/lerobot/lmsforAI/so101_powder_greentea_v2_merged35_20261019/merged"),
    Task("물 붓기", "Pour water into the cup.",
         "data/lerobot/lmsforAI/so101_water_v2_merged54_20261020/merged"),
    Task("젓기", "Stir the mixture in the cup with the muddler.",
         "data/merged/lmsforAI/so101_stir_merged50_20261031_masked"),
)


def local_path(value):
    path = Path(value).expanduser()
    return path if path.is_absolute() else BASE / path


def infer_command(python, policy, dataset, task, duration="100", fps="30", device="cuda",
                  no_target_limit=False, return_to_initial=False):
    seconds, rate = float(duration), int(fps)
    if not math.isfinite(seconds) or seconds <= 0 or rate <= 0:
        raise ValueError("실행 시간과 FPS는 양수여야 합니다.")
    if device not in ("cuda", "cpu"):
        raise ValueError("장치는 cuda 또는 cpu여야 합니다.")
    if not python.strip() or not policy.strip() or not dataset.strip():
        raise ValueError("Python·모델·데이터셋 경로를 입력하십시오.")
    args = [str(local_path(python)), str(BASE / "scripts/run_robot.py"), "infer",
            "--policy-path", str(local_path(policy)), "--dataset-root", str(local_path(dataset)),
            "--task", task, "--wrist-fourcc", "MJPG", "--duration-s", str(seconds),
            "--fps", str(rate), "--device", device]
    if no_target_limit:
        args.append("--no-target-limit")
    if return_to_initial:
        args.append("--return-to-initial-position")
    return args


def powershell_command(args):
    def quote(value):
        return "'" + str(value).replace("'", "''") + "'"
    return (f"Set-Location {quote(BASE)}\n"
            "$env:HF_HUB_OFFLINE = '1'\n$env:TRANSFORMERS_OFFLINE = '1'\n"
            "$env:HF_DATASETS_OFFLINE = '1'\n& " + " ".join(quote(a) for a in args))


def session_environment(folder):
    folder = Path(folder)
    (folder / "tmp").mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1",
               PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8",
               HF_DATASETS_CACHE=str(folder / "dataset_cache"),
               TEMP=str(folder / "tmp"), TMP=str(folder / "tmp"))
    return env


def configuration_stamp(args):
    """Invalidate a passed check when settings, calibration, or selected files change."""
    policy = Path(args[args.index("--policy-path") + 1])
    dataset = Path(args[args.index("--dataset-root") + 1])
    paths = [BASE / "configs/local/hardware.json", dataset / "meta/info.json",
             Path(args[0]), BASE / "scripts/run_robot.py", Path(__file__),
             BASE / "src/cuk_robotics/teleoperation/inference.py"]
    paths.extend(policy.glob("*.json"))
    paths.extend(policy.glob("*.safetensors"))
    # Include configured calibration directory, including a nondefault local path.
    hardware_path = BASE / "configs/local/hardware.json"
    if hardware_path.is_file():
        hardware = json.loads(hardware_path.read_text(encoding="utf-8"))
        calibration = local_path(hardware["robot"].get("calibration_dir", "calibration/so101"))
        paths.extend(calibration.glob("*.json"))
    return (tuple(args), tuple(sorted(
        (str(p), p.stat().st_size, p.stat().st_mtime_ns) for p in paths if p.is_file())))


def discover_models(extra):
    candidates = [str(local_path(p)) for p in extra]
    root = BASE / "models"
    if root.is_dir():
        for child in sorted(root.iterdir()):
            if child.name.endswith("-original"):
                continue
            for folder in (child, child / "pretrained_model"):
                if (folder / "config.json").is_file() and (folder / "model.safetensors").is_file():
                    candidates.append(str(folder))
                    break
    return list(dict.fromkeys(candidates))


def run_console_session(log_path, args):
    """Run the existing CLI in this console, retaining Ctrl+C and normal teardown."""
    def console_text(stream, value):
        encoding = getattr(stream, "encoding", None)
        if encoding is None:
            return value
        return value.encode(encoding, errors="backslashreplace").decode(encoding)

    class Tee:
        def __init__(self, original, logfile):
            self.original, self.logfile = original, logfile

        def write(self, value):
            self.original.write(console_text(self.original, value))
            if not self.logfile.closed:
                self.logfile.write(value)
                self.logfile.flush()
            return len(value)

        def flush(self):
            self.original.flush()
            if not self.logfile.closed:
                self.logfile.flush()

        def __getattr__(self, name):
            return getattr(self.original, name)

    import traceback
    exit_code = 0
    log_path = Path(log_path)
    with log_path.open("w", encoding="utf-8") as logfile:
        stdout, stderr = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = Tee(stdout, logfile), Tee(stderr, logfile)
        try:
            print("실제 양팔 추론 / 기록·업로드 없음. 종료: 이 콘솔에서 Ctrl+C", flush=True)
            print("Ctrl+C 이후 공식 종료 절차를 기다리십시오. 복귀 옵션 사용 시 복귀 이동이 발생합니다.", flush=True)
            sys.argv = [str(BASE / "scripts/run_robot.py"), *args]
            runpy.run_path(str(BASE / "scripts/run_robot.py"), run_name="__main__")
        except KeyboardInterrupt:
            exit_code = 130
            print("Ctrl+C 종료 요청이 처리되었습니다.")
        except SystemExit as error:
            exit_code = 0 if error.code is None else error.code if isinstance(error.code, int) else 1
        except Exception:
            exit_code = 1
            traceback.print_exc()
        finally:
            print(f"프로세스 종료 코드: {exit_code}. 로그: {log_path}")
            sys.stdout, sys.stderr = stdout, stderr
    # Keep the console readable, and prevent starting a second session until dismissed.
    try:
        input(console_text(stdout, "장치 연결 해제 로그를 확인한 뒤 Enter를 눌러 콘솔을 닫으십시오. "))
    except (EOFError, KeyboardInterrupt):
        pass
    return exit_code


class InferenceGUI:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk, self.root = tk, ttk, root
        self.events = queue.Queue()
        self.busy, self.process, self.checked = False, None, None
        self.runs = BASE / "outputs/inference_gui"
        self.runs.mkdir(parents=True, exist_ok=True)
        try:
            settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            settings = {}
        self.models = discover_models(settings.get("models", []))
        self.python = tk.StringVar(value=settings.get("python", os.environ.get("CUK_ROBOTICS_PYTHON", sys.executable)))
        self.policy = tk.StringVar(value=settings.get("policy", self.models[0] if self.models else ""))
        self.task = tk.StringVar(value=settings.get("task", TASKS[-1].label))
        if self.task.get() not in [t.label for t in TASKS]:
            self.task.set(TASKS[-1].label)
        self.dataset = tk.StringVar(value=settings.get("datasets", {}).get(self.task.get(), self.selected_task().dataset))
        self.datasets = settings.get("datasets", {})
        self.duration, self.fps = tk.StringVar(value="100"), tk.StringVar(value="30")
        self.device = tk.StringVar(value="cuda")
        self.no_limit, self.return_initial, self.ready = tk.BooleanVar(), tk.BooleanVar(), tk.BooleanVar()
        self.status = tk.StringVar(value="점검 전 · 모델과 작업을 선택하십시오.")
        self._build()
        for variable in (self.python, self.policy, self.dataset, self.duration, self.fps,
                         self.device, self.no_limit, self.return_initial):
            variable.trace_add("write", self.changed)
        self.ready.trace_add("write", lambda *_: self.update_run_button())
        self.refresh_command()
        self.root.after(100, self.poll)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def selected_task(self):
        return next(t for t in TASKS if t.label == self.task.get())

    def _build(self):
        tk, ttk = self.tk, self.ttk
        self.root.title("SO-101 음료 제조 · 추론 실행기")
        self.root.geometry("1050x900")
        self.root.minsize(860, 780)
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", font=("Malgun Gothic", 10))
        style.configure("Title.TLabel", font=("Malgun Gothic", 18, "bold"))
        style.configure("Status.TLabel", foreground="#145a70", font=("Malgun Gothic", 10, "bold"))
        outer = ttk.Frame(self.root, padding=20)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="음료 제조 추론", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="모델 선택 → 작업 선택 → 환경 점검 → 명령 복사 또는 콘솔 실행").pack(anchor="w", pady=(3, 14))
        config = ttk.LabelFrame(outer, text="1. 실행 환경 및 모델", padding=10)
        config.pack(fill="x")
        config.columnconfigure(1, weight=1)
        for row, (label, variable, model) in enumerate((
                ("Python", self.python, False), ("정책 폴더", self.policy, True))):
            ttk.Label(config, text=label).grid(row=row, column=0, sticky="w", padx=(0, 10), pady=4)
            widget = ttk.Combobox(config, textvariable=variable, values=self.models) if model else ttk.Entry(config, textvariable=variable)
            widget.grid(row=row, column=1, sticky="ew", pady=4)
            ttk.Button(config, text="찾아보기", command=lambda v=variable, m=model: self.browse(v, m)).grid(row=row, column=2, padx=(8, 0))
        taskbox = ttk.LabelFrame(outer, text="2. 수행할 작업 · 한 번에 한 단계 실행", padding=10)
        taskbox.pack(fill="x", pady=10)
        for index, task in enumerate(TASKS):
            ttk.Radiobutton(taskbox, text=task.label, variable=self.task, value=task.label,
                            command=self.choose_task).grid(row=0, column=index, sticky="w", padx=(0, 12), pady=4)
        self.task_text = ttk.Label(taskbox, text=self.selected_task().text, wraplength=900)
        self.task_text.grid(row=1, column=0, columnspan=5, sticky="w", pady=(6, 10))
        datasetrow = ttk.Frame(taskbox)
        datasetrow.grid(row=2, column=0, columnspan=5, sticky="ew")
        taskbox.columnconfigure(0, weight=1)
        ttk.Label(datasetrow, text="검증용 데이터셋").pack(side="left", padx=(0, 10))
        ttk.Entry(datasetrow, textvariable=self.dataset).pack(side="left", fill="x", expand=True)
        ttk.Button(datasetrow, text="찾아보기", command=lambda: self.browse(self.dataset, True)).pack(side="left", padx=(8, 0))
        ttk.Label(taskbox, text="데이터셋은 입력 계약 확인용입니다. 재생·기록하지 않습니다. 젓기 기본값은 masked 통합본입니다.",
                  wraplength=900).grid(row=3, column=0, columnspan=5, sticky="w", pady=(6, 0))
        options = ttk.Frame(outer)
        options.pack(fill="x", pady=(0, 8))
        for label, var, width in (("시간(초)", self.duration, 8), ("목표 FPS", self.fps, 6)):
            ttk.Label(options, text=label).pack(side="left", padx=(0, 6))
            ttk.Entry(options, textvariable=var, width=width).pack(side="left", padx=(0, 18))
        ttk.Label(options, text="장치").pack(side="left", padx=(0, 6))
        ttk.Combobox(options, textvariable=self.device, values=("cuda", "cpu"), state="readonly", width=7).pack(side="left")
        advanced = ttk.Frame(outer)
        advanced.pack(fill="x")
        ttk.Checkbutton(advanced, text="상대 목표 차이 제한 해제", variable=self.no_limit).pack(side="left", padx=(0, 18))
        ttk.Checkbutton(advanced, text="종료 시 시작 관절 위치로 복귀 (그리퍼 포함)", variable=self.return_initial).pack(side="left")
        ttk.Label(outer, text="기본값: 기존 목표 차이 제한 유지 / 자동 복귀 없음. 시간 상한·Ctrl+C는 즉시 정지를 보장하지 않습니다.",
                  wraplength=950).pack(anchor="w", pady=(5, 10))
        actions = ttk.Frame(outer)
        actions.pack(fill="x")
        self.check_button = ttk.Button(actions, text="환경 점검 · 장치 연결 없음", command=self.check)
        self.check_button.pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="PowerShell 명령 복사", command=self.copy_command).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="검사 명령 복사", command=lambda: self.copy_command(True)).pack(side="left")
        ttk.Label(outer, textvariable=self.status, style="Status.TLabel", wraplength=950).pack(anchor="w", pady=10)
        ttk.Label(outer, text="실행하면 양팔 모터가 움직입니다. OBS 가상 카메라에 학습과 같은 마스크 장면을 출력하고,\n시작 자세·베이스 고정·양팔 주변 공간을 확인하십시오. 설정 점검은 실제 영상·배치·작업 성공을 판정하지 않습니다.",
                  wraplength=950).pack(anchor="w")
        readyrow = ttk.Frame(outer)
        readyrow.pack(fill="x", pady=8)
        ttk.Checkbutton(readyrow, text="OBS 입력·시작 자세·고정·주변 공간 확인", variable=self.ready).pack(side="left")
        self.run_button = ttk.Button(readyrow, text="선택 작업 실행 · 실제 양팔 구동", command=self.run, state="disabled")
        self.run_button.pack(side="right")
        ttk.Label(outer, text="별도 콘솔에서 실행합니다. 종료는 해당 콘솔에서 Ctrl+C → 장치 해제 로그 확인 → Enter. 기록·업로드 없음.",
                  wraplength=950).pack(anchor="w")
        notebook = ttk.Notebook(outer)
        notebook.pack(fill="both", expand=True, pady=(12, 0))
        self.command_view = tk.Text(notebook, height=5, wrap="word", font=("Consolas", 10))
        self.log_view = tk.Text(notebook, height=7, wrap="word", font=("Consolas", 10))
        notebook.add(self.log_view, text="환경 점검 결과")
        notebook.add(self.command_view, text="PowerShell 실행 명령")

    def browse(self, variable, directory):
        from tkinter import filedialog
        value = filedialog.askdirectory(parent=self.root) if directory else filedialog.askopenfilename(
            parent=self.root, title="로봇 환경의 python.exe 선택", filetypes=[("Python", "python.exe"), ("All", "*")])
        if value:
            variable.set(value)

    def choose_task(self):
        self.dataset.set(self.datasets.get(self.task.get(), self.selected_task().dataset))
        self.task_text.configure(text=self.selected_task().text)
        self.changed()

    def args(self):
        return infer_command(self.python.get(), self.policy.get(), self.dataset.get(), self.selected_task().text,
                             self.duration.get(), self.fps.get(), self.device.get(), self.no_limit.get(), self.return_initial.get())

    def changed(self, *_):
        self.checked = None
        self.ready.set(False)
        if not self.busy and self.process is None:
            self.status.set("설정 변경 · 환경 점검을 실행하십시오.")
        self.refresh_command()
        self.update_run_button()

    def refresh_command(self):
        try:
            value = powershell_command(self.args())
        except ValueError as error:
            value = str(error)
        self.command_view.configure(state="normal")
        self.command_view.delete("1.0", "end")
        self.command_view.insert("1.0", value)
        self.command_view.configure(state="disabled")

    def update_run_button(self):
        enabled = self.checked is not None and self.ready.get() and not self.busy and self.process is None
        self.run_button.configure(state="normal" if enabled else "disabled")

    def save(self):
        self.datasets[self.task.get()] = self.dataset.get()
        models = list(dict.fromkeys([self.policy.get(), *self.models]))
        SETTINGS.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS.write_text(json.dumps({"python": self.python.get(), "policy": self.policy.get(),
            "models": models, "task": self.task.get(), "datasets": self.datasets}, ensure_ascii=False, indent=2), encoding="utf-8")

    def copy_command(self, validate=False):
        from tkinter import messagebox
        try:
            args = self.args()
            if validate:
                args.append("--validate-only")
            self.root.clipboard_clear()
            self.root.clipboard_append(powershell_command(args))
            self.status.set("검사 명령을 복사했습니다. 장치 연결 없음." if validate else "실제 구동 명령을 복사했습니다. 실행 전 입력·배치를 확인하십시오.")
        except ValueError as error:
            messagebox.showerror("입력 확인", str(error), parent=self.root)

    def check(self):
        from tkinter import messagebox
        if self.busy or self.process is not None:
            return
        try:
            args = self.args()
            if not Path(args[0]).is_file():
                raise ValueError("선택한 Python 실행 파일이 없습니다.")
            stamp = configuration_stamp(args)
            self.save()
        except (ValueError, OSError, KeyError) as error:
            messagebox.showerror("점검 실패", str(error), parent=self.root)
            return
        self.busy, self.checked = True, None
        self.ready.set(False)
        self.check_button.configure(state="disabled")
        self.status.set("환경 점검 중 · 모터·카메라 연결 없음 / 가중치 로딩 없음")
        self.log_view.delete("1.0", "end")
        folder = self.runs / datetime.now().strftime("check_%Y%m%d_%H%M%S_%f")
        env = session_environment(folder)
        probe = ("import importlib.metadata as m, torch, cv2, serial, draccus, rerun; "
                 "print('LeRobot:',m.version('lerobot')); print('PyTorch:',torch.__version__); "
                 "print('CUDA available:',torch.cuda.is_available()); "
                 + ("assert torch.cuda.is_available(), 'CUDA unavailable; select CPU or fix environment'; " if self.device.get() == "cuda" else "")
                 + "print('Environment imports OK. No devices connected.')")

        def worker():
            try:
                flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                with (folder / "check.log").open("w", encoding="utf-8") as logfile:
                    for command in ([args[0], "-c", probe], [*args, "--validate-only"]):
                        with subprocess.Popen(command, cwd=BASE, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                creationflags=flags) as child:
                            for line in child.stdout:
                                logfile.write(line)
                                self.events.put(("log", line))
                            code = child.wait()
                        if code:
                            raise RuntimeError(f"점검 종료 코드 {code}. 로그: {folder / 'check.log'}")
                self.events.put(("checked", stamp))
            except Exception as error:
                self.events.put(("failed", str(error)))
        threading.Thread(target=worker, daemon=True).start()

    def run(self):
        from tkinter import messagebox
        try:
            args = self.args()
            if self.busy or self.process is not None or not self.ready.get() or self.checked != configuration_stamp(args):
                raise ValueError("선택한 설정의 환경 점검과 현장 준비 확인이 필요합니다.")
            self.save()
            folder = self.runs / datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")
            env = session_environment(folder)
            command = [args[0], str(BASE / "scripts/inference_gui.py"), "--console-session", str(folder / "rollout.log"), *args[2:]]
            flags = subprocess.CREATE_NEW_CONSOLE if os.name == "nt" else 0
            self.process = subprocess.Popen(command, cwd=BASE, env=env, creationflags=flags)
            self.checked = None
            self.ready.set(False)
            self.check_button.configure(state="disabled")
            self.status.set("실행 콘솔 열림 · 종료는 콘솔 Ctrl+C 후 연결 해제 확인 / Enter")
            self.log_view.insert("end", f"\n추론 로그: {folder / 'rollout.log'}\n")
        except (ValueError, OSError) as error:
            messagebox.showerror("실행 불가", str(error), parent=self.root)
        self.update_run_button()

    def poll(self):
        while True:
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "log":
                self.log_view.insert("end", value)
                self.log_view.see("end")
            else:
                self.busy = False
                self.check_button.configure(state="normal")
                if kind == "checked":
                    try:
                        unchanged = value == configuration_stamp(self.args())
                    except (ValueError, OSError, KeyError):
                        unchanged = False
                    self.checked = value if unchanged else None
                    self.status.set("환경 점검 통과 · 현장 준비 확인 후 실행할 수 있습니다. 가중치·실제 영상은 별도 확인 대상입니다."
                                    if unchanged else "점검 중 설정이 바뀌었습니다. 다시 점검하십시오.")
                else:
                    self.checked = None
                    self.status.set("환경 점검 실패 · 결과 로그를 확인하십시오.")
                    self.log_view.insert("end", value + "\n")
                self.update_run_button()
        if self.process is not None and self.process.poll() is not None:
            code = self.process.returncode
            self.process = None
            self.check_button.configure(state="normal")
            self.status.set(f"추론 콘솔 종료 (코드 {code}) · 다음 실행 전 환경 점검을 수행하십시오.")
            self.update_run_button()
        self.root.after(100, self.poll)

    def close(self):
        from tkinter import messagebox
        if self.busy or self.process is not None:
            messagebox.showinfo("진행 중", "점검 완료를 기다리거나, 실행 콘솔에서 Ctrl+C 후 종료 로그를 확인하고 Enter를 누르십시오.", parent=self.root)
            return
        self.root.destroy()


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--console-session":
        raise SystemExit(run_console_session(sys.argv[2], sys.argv[3:]))
    import tkinter as tk
    root = tk.Tk()
    InferenceGUI(root)
    root.mainloop()
