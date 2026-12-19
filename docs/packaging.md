# WAVE-001 · P0 · Release → Supervisor
Base a74f5e6a543f1e309830eb77ac3252d28c6402f9. agent/release-wave-p0 → development.
Windows x64, fresh CPython 3.12.10 venv. Pins from [successful baseline job](https://github.com/h1r0i0/h1r0-wave-releases/actions/runs/50473321376/job/155739111300), including preinstalled packaging. No new runtime packages. CI still uses its existing floating install and EXE-only upload. Use these pins locally after approval.

    python -m pip install -r requirements-windows.txt
    python -m pip check
    python -c "import main; from miniplayer.ui.window import Player"
    python -m unittest discover -s tests -v
    ./build-windows.ps1

Use a fresh checkout. Discard output on any failure. The build hashes the EXE, writes a single-entry ZIP and streams the member back through SHA-256 before writing dist/SHA256.txt. Verify both hashes before extracting to an isolated profile. No publication.
Linux fixture tests PASS 2/2 (0.004 s), missing/empty input rejected, bytes and hashes matched, changed mtime did not change ZIP. Supervisor reviewed initial packaging diff. This establishes archive stability for the same input only.
Next compare independent Windows builds and licenses, retain logs and both manifests, test extracted launch and tray exit on clean Windows 10/11 without Python. Physical checks BLOCKED. No EXE identity claim.
