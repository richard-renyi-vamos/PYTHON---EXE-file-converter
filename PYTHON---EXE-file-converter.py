#!/usr/bin/env python3 """ py2exe_builder.py

Small, cross‑platform helper that uses PyInstaller to package a Python script into a Windows .exe (or a folder app). Run this on Windows for best results.

Key features

Auto‑installs PyInstaller if missing

One‑file or one‑folder builds

Optional icon, windowed mode (no console), UAC admin, name override

Add data files/folders and hidden imports

Clean reproducible output folders


Examples

Basic one‑file EXE (in ./dist)

python py2exe_builder.py my_app.py --onefile

With name, icon, GUI mode (no console), and extra data

python py2exe_builder.py my_app.py --onefile --name MyApp 
--icon assets/app.ico 
--windowed 
--add-data "assets/img;assets/img" 
--add-data "config.yaml;." 
--hidden-import "pkg_resources.py2_warn"

One‑folder build (faster startup, easier to debug)

python py2exe_builder.py my_app.py --onedir --name MyAppDev

Notes

Use Windows path separators (\) in paths. For --add-data, use "SRC;DEST" on Windows and "SRC:DEST" on macOS/Linux. This helper auto-adjusts the separator based on your OS.

Building Windows EXEs from non‑Windows hosts can work via Wine/CI but is unsupported here; run on Windows for simplicity.

If your app uses tkinter/Qt/wx/pygame/etc., make sure the runtime libs are available; PyInstaller usually bundles them automatically.


License: MIT """ from future import annotations

import argparse import os import platform import shutil import subprocess import sys from pathlib import Path from typing import List

def log(msg: str) -> None: print(f"[py2exe] {msg}")

def ensure_pyinstaller(python_exe: str = sys.executable) -> str: """Return path to pyinstaller executable; install if missing.""" exe_name = "pyinstaller.exe" if os.name == "nt" else "pyinstaller" path = shutil.which("pyinstaller") if path: return path log("PyInstaller not found. Installing with pip…") try: subprocess.check_call([python_exe, "-m", "pip", "install", "--upgrade", "pip"])  # keep pip healthy subprocess.check_call([python_exe, "-m", "pip", "install", "pyinstaller"]) except subprocess.CalledProcessError as e: raise SystemExit(f"Failed to install PyInstaller (pip exit code {e.returncode}).") path = shutil.which("pyinstaller") if not path: raise SystemExit("PyInstaller installed but not found on PATH. Try reopening your shell.") return path

def norm_add_data(entry: str) -> str: """ Normalize an --add-data entry to the correct separator for the current OS. PyInstaller expects 'SRC;DEST' on Windows and 'SRC:DEST' elsewhere. We accept either form and rewrite accordingly. """ if ";" in entry: src, dest = entry.split(";", 1) elif ":" in entry: src, dest = entry.split(":", 1) else: raise argparse.ArgumentTypeError( "--add-data expects 'SRC;DEST' (Windows) or 'SRC:DEST' (Unix)" ) sep = ";" if os.name == "nt" else ":" return f"{src}{sep}{dest}"

def build( script: Path, *, name: str | None, onefile: bool, windowed: bool, icon: Path | None, add_data: List[str], hidden_imports: List[str], distpath: Path, workpath: Path, specpath: Path, uac_admin: bool, clean: bool, ) -> Path: pyinstaller = ensure_pyinstaller()

cmd = [
    pyinstaller,
    str(script),
    "--noconfirm",
    f"--distpath={distpath}",
    f"--workpath={workpath}",
    f"--specpath={specpath}",
]

if clean:
    cmd.append("--clean")
if onefile:
    cmd.append("--onefile")
else:
    cmd.append("--onedir")
if windowed:
    cmd.append("--windowed")
if name:
    cmd.append(f"--name={name}")
if icon:
    cmd.append(f"--icon={icon}")
if uac_admin:
    cmd.append("--uac-admin")

for item in add_data:
    cmd.extend(["--add-data", norm_add_data(item)])
for mod in hidden_imports:
    cmd.extend(["--hidden-import", mod])

# Ensure output directories exist
distpath.mkdir(parents=True, exist_ok=True)
workpath.mkdir(parents=True, exist_ok=True)
specpath.mkdir(parents=True, exist_ok=True)

log("Invoking PyInstaller…")
log(" ".join(cmd))

try:
    subprocess.check_call(cmd)
except subprocess.CalledProcessError as e:
    raise SystemExit(f"PyInstaller failed with exit code {e.returncode}.")

# Figure out where the EXE is
exe_name = name or script.stem
if onefile:
    out = distpath / (exe_name + (".exe" if os.name == "nt" or platform.system() == "Windows" else ""))
else:
    out = distpath / exe_name
if not out.exists():
    # Fallback search
    candidates = list(distpath.glob("**/*" + (".exe" if platform.system() == "Windows" else "")))
    if candidates:
        out = max(candidates, key=lambda p: p.stat().st_mtime)
log(f"Build complete: {out}")
return out

def parse_args(argv: List[str]) -> argparse.Namespace: p = argparse.ArgumentParser( description="Package a Python script into a Windows executable using PyInstaller.", formatter_class=argparse.ArgumentDefaultsHelpFormatter, ) p.add_argument("script", type=Path, help="Path to the entry-point .py script")

mode = p.add_mutually_exclusive_group()
mode.add_argument("--onefile", action="store_true", help="Create a single-file executable")
mode.add_argument("--onedir", action="store_true", help="Create a one-folder app")

p.add_argument("--name", help="Name of the app/exe (defaults to script name)")
p.add_argument("--windowed", action="store_true", help="No console window (GUI apps)")
p.add_argument("--icon", type=Path, help="Path to .ico file for the executable")
p.add_argument(
    "--add-data",
    action="append",
    default=[],
    help="Additional data to include: 'SRC;DEST' on Windows or 'SRC:DEST' on Unix. Repeatable.",
)
p.add_argument(
    "--hidden-import",
    action="append",
    default=[],
    help="Hidden import/module to include explicitly. Repeatable.",
)
p.add_argument("--uac-admin", action="store_true", help="Request admin privileges at launch (Windows)")
p.add_argument("--clean", action="store_true", help="Clean PyInstaller cache and remove temporary files")

p.add_argument("--distpath", type=Path, default=Path("dist"), help="Output directory for built app")
p.add_argument("--workpath", type=Path, default=Path("build"), help="PyInstaller build work directory")
p.add_argument("--specpath", type=Path, default=Path("."), help="Where to write the .spec file")

args = p.parse_args(argv)
if not args.onefile and not args.onedir:
    # Default to onefile for convenience
    args.onefile = True
return args

def main(argv: List[str] | None = None) -> int: args = parse_args(sys.argv[1:] if argv is None else argv) script: Path = args.script if not script.exists(): log(f"Entry script not found: {script}") return 2

try:
    out = build(
        script,
        name=args.name,
        onefile=args.onefile,
        windowed=args.windowed,
        icon=args.icon,
        add_data=args.add_data,
        hidden_imports=args.hidden_import,
        distpath=args.distpath,
        workpath=args.workpath,
        specpath=args.specpath,
        uac_admin=args.uac_admin,
        clean=args.clean,
    )
except SystemExit as e:
    log(str(e))
    return 1

# Print a friendly next-step
if platform.system() == "Windows":
    if args.onefile:
        log(f"Your EXE is ready: {out}")
    else:
        log(f"Your app folder is ready: {out}")
else:
    log("Build finished on a non‑Windows OS. For a native .exe, run this on Windows.")
return 0

if name == "main": raise SystemExit(main())

