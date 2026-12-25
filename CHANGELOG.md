# ARGUS System changelog

## v1.0.1 — Monitoring and usability polish
- Per-logical-processor usage, free storage, driver filtering, benchmark CSV export.
- Frame time and 1% low FPS in the overlay (minimum 100 valid frames).
- Better horizontal scrolling, retained selection and graph sampling.
- Scan restart guard, stale telemetry handling and capture replacement protection.
- Expanded automated tests and Windows packaging checks.

## v1.0.0 — Initial Windows desktop application
| Stage | Feature |
|---|---|
| 1 | Original dark Python desktop UI and ARGUS branding |
| 2 | Live CPU, GPU, memory and drive metrics with sparklines |
| 3 | NVIDIA and optional LibreHardwareMonitor temperature sources |
| 4 | Hardware and Windows driver information |
| 5 | Bounded storage analysis and cancellation |
| 6 | Current-user startup disable/restore with recovery copy |
| 7 | CPU, RAM and temporary-file storage benchmarks |
| 8 | Reversible Windows power-plan profiles |
| 9 | Real PresentMon CSV FPS and always-on-top overlay (external capture required) |
| 10 | Local telemetry export, unit tests, Windows packaging and smoke test workflow |

### Future enhancements
- v1.1.0: more GPU-specific monitoring, per-core and process views, long-term recording.
- v1.2.0: integrated supported FPS capture workflow and per-game profiles.
- v1.3.0: GPU compute/graphics benchmark and benchmark result history.
- v1.4.0: expanded startup management and detailed diagnostics.

Limitations: GPU and temperature support depends on drivers and sensor providers; live FPS requires an external PresentMon capture. No GPU benchmark or driver installation in v1.0.0.
