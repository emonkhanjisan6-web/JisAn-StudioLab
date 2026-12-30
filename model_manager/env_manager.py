import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from model_manager.status import clear_ready, env_dir, env_python, model_dir

TORCH_URL = "https://download.pytorch.org/whl/{idx}"

# PyTorch CUDA wheel indexes, newest first. Recent PyTorch releases only
# publish CUDA builds on the newest indexes (e.g. torch 2.16 is on cu132 /
# cu130, while cu128 tops out at torch 2.11), and Blackwell cards such as
# the RTX 5060 need cu128 or newer. Keep this list current.
KNOWN_TORCH_INDEXES = ["cu132", "cu130", "cu128", "cu126"]

TORCH_PACKAGES = ("torch", "torchaudio", "torchvision")


def merged_torch_indexes(configured):
    """Known-good indexes first, then any extra user-configured ones.

    Settings saved by older versions hold a stale index list (e.g.
    ["cu126", "cu128", "cu124"]) that no current PyTorch CUDA build exists
    on, so the known list is always merged in ahead of the saved one.
    Extra indexes the user added are preserved, in their relative order,
    after the known ones.
    """
    merged = list(KNOWN_TORCH_INDEXES)
    if isinstance(configured, (list, tuple)):
        for idx in configured:
            if isinstance(idx, str) and idx and idx not in merged:
                merged.append(idx)
    return merged


def torch_install_attempts(versions, indexes):
    """Ordered (index, specs, reinstall_flags, exact) install attempts.

    First pass: the exact installed version of each torch-family package
    on every index. If that version exists on no index (the usual failure
    when PyPI shipped a newer CPU build than any CUDA index carries),
    second pass: unpinned specs, i.e. the latest build each index has —
    possibly a downgrade, but a working CUDA build beats a CPU build.
    Only packages that are actually installed are included.
    """
    names = [n for n in TORCH_PACKAGES if n in versions]
    reinstall = []
    for name in names:
        reinstall += ["--reinstall-package", name]
    exact_specs = [f"{name}=={_clean_version(versions[name])}" for name in names]
    attempts = [(idx, exact_specs, reinstall, True) for idx in indexes]
    attempts += [(idx, list(names), reinstall, False) for idx in indexes]
    return attempts


class EnvError(Exception):
    pass


def _console_python():
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        alt = exe.with_name("python.exe")
        if alt.exists():
            return str(alt)
    return str(exe)


def uv_base():
    from system.frozen import bundled_uv, is_frozen

    if is_frozen():
        exe = bundled_uv()
        if exe is None:
            raise EnvError("The bundled uv tool was not found. Please reinstall JisAn StudioLab.")
        return [str(exe)]
    return [_console_python(), "-m", "uv"]


def uv_env(settings):
    env = os.environ.copy()
    env["UV_CACHE_DIR"] = str(settings.cache_dir / "uv")
    env["UV_PYTHON_INSTALL_DIR"] = str(settings.cache_dir / "python")
    env["UV_LINK_MODE"] = "copy"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _flags():
    return subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def run_stream(cmd, log, env, cwd=None, cancel=None):
    log("$ " + " ".join(str(c) for c in cmd))
    proc = subprocess.Popen(
        [str(c) for c in cmd],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        cwd=cwd,
        creationflags=_flags(),
    )
    for line in proc.stdout:
        line = line.rstrip()
        if line:
            log(line)
        if cancel and cancel.is_set():
            proc.kill()
            raise EnvError("Cancelled")
    return proc.wait()


def _capture(cmd, env):
    r = subprocess.run(
        [str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, creationflags=_flags()
    )
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def _clean_version(v):
    return v.split("+")[0]


def _torch_versions(py, env):
    code = (
        "import json, importlib.metadata as m\n"
        "out = {}\n"
        "for n in ('torch', 'torchaudio', 'torchvision'):\n"
        "    try:\n"
        "        out[n] = m.version(n)\n"
        "    except Exception:\n"
        "        pass\n"
        "print(json.dumps(out))\n"
    )
    rc, out, err = _capture([py, "-c", code], env)
    if rc != 0:
        return {}
    try:
        return json.loads(out.splitlines()[-1])
    except Exception:
        return {}


def _cuda_state(py, env):
    code = "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
    rc, out, err = _capture([py, "-c", code], env)
    return out.splitlines()[-1] if rc == 0 and out else f"torch import failed: {err[-300:]}"


def _is_link(path):
    """True for symlinks and Windows junctions (reparse points)."""
    try:
        return os.path.islink(path) or (hasattr(os.path, "isjunction") and os.path.isjunction(path))
    except OSError:
        return False


def find_managed_python(python_dir, version):
    """Concrete uv-managed interpreter for `version`, avoiding link dirs.

    uv keeps e.g. ``cpython-3.12-windows-x86_64-none`` as a junction to the
    concrete ``cpython-3.12.x-windows-x86_64-none`` folder. When the app was
    launched from the installer, Windows RedirectionGuard can refuse to
    traverse that junction ("untrusted mount point", os error 448), so the
    concrete folder's python.exe is used directly whenever it exists.
    """
    python_dir = Path(python_dir)
    if not python_dir.is_dir():
        return None
    candidates = []
    for child in python_dir.glob(f"cpython-{version}.*-*"):
        if _is_link(child):
            continue
        for exe_name in ("python.exe", "bin/python3", "bin/python"):
            exe = child / exe_name
            if exe.is_file():
                candidates.append(exe)
                break
    return sorted(candidates)[-1] if candidates else None


def remove_python_links(python_dir, log=None):
    """Remove junction/symlink entries in uv's python dir (links only)."""
    python_dir = Path(python_dir)
    removed = []
    if not python_dir.is_dir():
        return removed
    for child in python_dir.iterdir():
        if _is_link(child):
            try:
                os.rmdir(child)  # junctions / dir symlinks
            except OSError:
                try:
                    child.unlink()
                except OSError:
                    continue
            removed.append(child.name)
    if removed and log:
        log("[env] Removed unusable Python link folder(s): " + ", ".join(removed))
    return removed


def venv_attempts(version, target, concrete=None):
    """Ordered `uv venv` argument lists to try (without the uv executable).

    NOTE: the bundled uv's `venv` command has no `--copies` flag (that is a
    `python -m venv` flag) — passing it fails with "unexpected argument
    '--copies' found". Only flags uv actually supports are used here:
    `uv venv --python <version-or-path> <path>`.
    """
    attempts = []
    if concrete is not None:
        # Pointing at the concrete interpreter avoids uv's junction folder
        # (os error 448 under Windows RedirectionGuard).
        attempts.append(["venv", "--python", str(concrete), str(target)])
    attempts.append(["venv", "--python", str(version), str(target)])
    return attempts


def _try_venv_attempts(attempts, target, log, env, cancel=None):
    rc = 2
    for args in attempts:
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
        rc = run_stream(uv_base() + args, log, env, cancel=cancel)
        if rc == 0:
            return 0
        log(f"[env] uv venv failed (exit {rc}); trying the next way")
    return rc


def _create_venv(settings, model, target, log, env, cancel=None):
    python_dir = settings.cache_dir / "python"
    concrete = find_managed_python(python_dir, model.python)
    rc = _try_venv_attempts(venv_attempts(model.python, target, concrete), target, log, env, cancel)
    if rc == 0:
        return 0
    # Still failing (e.g. os error 448, untrusted mount point, when uv
    # follows its own junction). Drop the links, install/find the concrete
    # interpreter, and retry both forms again.
    log("[env] Environment creation failed; retrying without Python link folders")
    remove_python_links(python_dir, log)
    concrete = find_managed_python(python_dir, model.python)
    if concrete is None:
        run_stream(uv_base() + ["python", "install", model.python], log, env, cancel=cancel)
        remove_python_links(python_dir, log)
        concrete = find_managed_python(python_dir, model.python)
    return _try_venv_attempts(venv_attempts(model.python, target, concrete), target, log, env, cancel)


def install_env(settings, model, log, cancel=None):
    env = uv_env(settings)
    target = env_dir(settings, model)
    py = env_python(settings, model)
    mdir = model_dir(settings, model)
    settings.cache_dir.mkdir(parents=True, exist_ok=True)
    if target.exists() and py.exists() and _is_link(py):
        # Envs created by older versions link Scripts/python.exe to the
        # managed Python junction; under Windows RedirectionGuard that path
        # is unusable (os error 448). Recreate with a copied interpreter.
        log("[env] Existing environment uses a linked Python; recreating it")
        shutil.rmtree(target, ignore_errors=True)
    if target.exists() and not py.exists():
        shutil.rmtree(target, ignore_errors=True)
    if not py.exists():
        log(f"[env] Creating Python {model.python} environment for {model.name}")
        rc = _create_venv(settings, model, target, log, env, cancel=cancel)
        if rc != 0:
            raise EnvError(f"Could not create a Python {model.python} environment (exit {rc})")
    base = uv_base() + ["pip", "install", "--python", str(py)]
    cpu_only = settings.get("device") == "cpu"
    packages = [p for p in model.packages if not (cpu_only and p.startswith("nvidia-"))]
    if cpu_only:
        log("[env] CPU mode is on: GPU libraries will not be installed")
    if packages:
        log("[env] Installing packages: " + ", ".join(packages))
        rc = run_stream(base + packages, log, env, cancel=cancel)
        if rc != 0:
            raise EnvError(f"Package installation failed (exit {rc})")
    if model.requirements_file:
        req = mdir / model.requirements_file
        if req.exists():
            log(f"[env] Installing {model.requirements_file}")
            rc = run_stream(base + ["-r", str(req)], log, env, cwd=str(mdir), cancel=cancel)
            if rc != 0:
                raise EnvError(f"Requirements installation failed (exit {rc})")
        else:
            log(f"[env] {model.requirements_file} not found in the model folder, skipping")
    for pkg in model.no_deps_packages:
        log(f"[env] Installing without dependencies: {pkg}")
        rc = run_stream(base + ["--reinstall", "--no-deps", pkg], log, env, cancel=cancel)
        if rc != 0:
            raise EnvError(f"Installing {pkg} failed (exit {rc})")
    if model.torch and not cpu_only:
        _swap_torch_to_cuda(settings, py, env, log, cancel)


def _swap_torch_to_cuda(settings, py, env, log, cancel):
    versions = _torch_versions(py, env)
    if "torch" not in versions:
        log("[env] PyTorch is not installed in this environment, skipping CUDA step")
        return
    state = _cuda_state(py, env)
    log(f"[env] PyTorch state: {state}")
    if state.endswith("True"):
        return
    indexes = merged_torch_indexes(settings.get("torch_indexes"))
    log("[env] CUDA PyTorch indexes to try (newest first): " + ", ".join(indexes))
    for idx, specs, reinstall, exact in torch_install_attempts(versions, indexes):
        kind = "exact version" if exact else "latest available version"
        log(f"[env] Trying CUDA build of PyTorch ({kind}) from the {idx} index")
        cmd = uv_base() + ["pip", "install", "--python", str(py), "--no-deps"] + reinstall + ["--index-url", TORCH_URL.format(idx=idx)] + specs
        rc = run_stream(cmd, log, env, cancel=cancel)
        if rc == 0:
            state = _cuda_state(py, env)
            log(f"[env] PyTorch state: {state}")
            if state.endswith("True"):
                return
            # A CUDA build installed but the GPU is unusable with it (for
            # example the driver is too old for this CUDA version). An
            # older index may still work, so keep trying instead of
            # settling for the CPU.
            log(f"[env] The {idx} CUDA build installed but CUDA is not usable with it; trying the next index.")
    log(
        "[env] WARNING: could not get a working CUDA build of PyTorch, so this model will run on the CPU, "
        "which is much slower. If you have an NVIDIA GPU, update its driver (version 580 or newer is needed "
        "for CUDA 13 builds) and press Re-verify on this model to retry the CUDA install."
    )


def sharing_models(settings, catalog, model):
    from model_manager.status import files_complete

    return [
        m for m in catalog.values()
        if m.id != model.id and m.env_key == model.env_key and files_complete(model_dir(settings, m))
    ]


def delete_env(settings, model, catalog=None):
    clear_ready(model_dir(settings, model))
    if catalog is not None and sharing_models(settings, catalog, model):
        return False
    target = env_dir(settings, model)
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    return True


def delete_model_files(settings, model):
    d = model_dir(settings, model)
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
