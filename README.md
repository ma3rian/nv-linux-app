# NVIDIA App — Linux Edition (v1.4.0)

A rounded dark-mode NVIDIA App & Control Panel GUI for Arch / CachyOS Wayland featuring:
- **Unified Info Dashboard:** Live vertical CachyOS system telemetry (`CPU`, `GPU`, `RAM`, `DISK`) alongside hardware & driver summary.
- **System Telemetry:** Responsive rounded cards for GPU Temperature, Utilization, Power Draw, VRAM, Clocks, and a 60s color-coded history graph.
- **Graphics & Per-Game Profiles:** 22 NVIDIA Control Panel (`nvidia.cpl`) 3D settings with automatic game-process detection and `nvidia-run` wrapper.
- **Performance Tuning (Wayland NVML):** Hardware Power Limit (`W`), Graphics Core & Memory clock offsets (`MHz`), and manual/VBIOS fan control.

## Quick Install on Arch / CachyOS
```bash
git clone https://github.com
cd nv-linux-app
makepkg -si
```
