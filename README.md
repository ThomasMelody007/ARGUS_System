# ARGUS System
**Windows system intelligence | ARGUS Intelligence | v1.0.1**

A lightweight Python desktop application for live system monitoring and reversible Windows management, developed by Thomas Melody.

## Install & run
Download the portable ZIP from the latest successful [Windows Actions build](https://github.com/ThomasMelody007/ARGUS_System/actions), extract the complete folder and run `ARGUS-System.exe`. Alternatively, install Python 3.11+ (with Tk), clone the repository, and run `INSTALL.bat` then `RUN.bat`. `BUILD.bat` builds the portable folder and `UPDATE.bat` performs a fast-forward update.

## Features
- Live CPU and RAM cards, clock, system info, per-thread usage, history charts and drive used/free capacity via psutil.
- GPU utilisation via NVIDIA SMI where installed and Windows GPU performance counters; driver and adapter information via CIM. Windows GPU load is the busiest engine, not an average of adapters.
- Real temperature readings via NVIDIA SMI and optional LibreHardwareMonitor or OpenHardwareMonitor WMI sensor providers. Run a compatible provider separately; unsupported hardware displays unavailable.
- Read-only disk/folder size analysis with cancellation and a 150,000-file cap; skips symlinks and reparse points.
- Startup registry and Startup folder inventory; current-user Run entries can be disabled and restored with an exact local recovery copy. Other entries are read-only.
- CPU SHA-256, RAM copy, and temporary-file storage benchmarks. Read throughput can be affected by OS caching. These are relative ARGUS v1 scores, not industry-standard GPU or gaming tests.
- Gaming power profiles select existing Windows power plans, verify activation and save the previous plan for restoration.
- Always-on-top desktop/borderless-game overlay; real FPS via external PresentMon CSV integration.
- Latest telemetry JSON export, benchmark CSV export, driver search and 1% low FPS with sufficient frame samples; no telemetry uploads.

## FPS setup
Run a compatible [Intel PresentMon](https://github.com/GameTechDev/PresentMon) capture with live per-frame CSV output, then connect that file in Gaming & FPS. The reader supports Application/ProcessName and MsBetweenPresents/FrameTime/FrameTimeMs (milliseconds). Enter the exact game process name to avoid mixing processes; otherwise the most frequently sampled application is selected. Data older than five seconds is marked unavailable. FPS is calculated from presentation intervals, not display refresh rate. No injection or exclusive fullscreen guarantee; PresentMon must be installed and running separately.

## Temperature setup
Start LibreHardwareMonitor with the WMI sensor namespace exposed (some hardware requires administrator access to the provider, not ARGUS). NVIDIA temperature readings are also acquired directly from NVIDIA SMI if available. Missing sensor values are never fabricated.

## Development & verification
`python -m pip install -r requirements.txt`
`python -m unittest discover -s tests -v`
`python -m compileall -q argus_system launcher.py`
`python -m argus_system --smoke` (requires a graphical desktop)
Windows Actions runs unit tests, launches the UI, packages the executable and launches the packaged UI before uploading the artifact. Physical GPU/sensor/game and registry changes still need on-device Windows verification.

See [CHANGELOG.md](CHANGELOG.md).
