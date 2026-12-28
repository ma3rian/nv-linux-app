import os
import time
import json
import webbrowser
import urllib.request
import threading
import subprocess
from collections import deque
import tkinter as tk
from tkinter import ttk, messagebox

BG_DARK = "#0f1115"
BG_SIDEBAR = "#161920"
BG_CARD = "#1c2029"
BG_INPUT = "#252a36"
NV_GREEN = "#76b900"
NV_GREEN_HOVER = "#89d600"
TEXT_MAIN = "#f0f2f5"
TEXT_MUTED = "#8e96a4"
BORDER = "#2c3240"

class NvidiaLinuxApp:
    def __init__(self, root):
        self.root = root
        self.root.title("NVIDIA App — Linux Edition")
        self.root.geometry("1080x680")
        self.root.configure(bg=BG_DARK)
        self.root.minsize(960, 600)

        self.temp_history = deque([0] * 60, maxlen=60)
        self.util_history = deque([0] * 60, maxlen=60)
        self.min_pl, self.max_pl, self.def_pl = 100, 350, 250

        self.setup_styles()
        self.build_layout()
        self.detect_limits()
        self.show_page("Graphics")
        threading.Thread(target=self.poll_telemetry, daemon=True).start()

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background=BG_DARK)
        style.configure("Card.TFrame", background=BG_CARD)
        style.configure("TLabel", background=BG_CARD, foreground=TEXT_MAIN, font=("Inter", 10))
        style.configure("Title.TLabel", background=BG_DARK, foreground=TEXT_MAIN, font=("Inter", 18, "bold"))
        style.configure("CardTitle.TLabel", background=BG_CARD, foreground=TEXT_MAIN, font=("Inter", 12, "bold"))
        style.configure("Muted.TLabel", background=BG_CARD, foreground=TEXT_MUTED, font=("Inter", 9))
        style.configure("Metric.TLabel", background=BG_CARD, foreground=NV_GREEN, font=("Inter", 20, "bold"))
        style.configure("NV.TButton", background=NV_GREEN, foreground="#000000", font=("Inter", 10, "bold"), borderwidth=0, padding=(14, 7))
        style.map("NV.TButton", background=[("active", NV_GREEN_HOVER)])
        style.configure("Secondary.TButton", background=BG_INPUT, foreground=TEXT_MAIN, font=("Inter", 10), borderwidth=0, padding=(12, 7))
        style.map("Secondary.TButton", background=[("active", BORDER)])
        style.configure("Horizontal.TScale", background=BG_CARD, troughcolor=BG_INPUT)

    def build_layout(self):
        self.sidebar = tk.Frame(self.root, bg=BG_SIDEBAR, width=220)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        brand = tk.Frame(self.sidebar, bg=BG_SIDEBAR, pady=20, padx=18)
        brand.pack(fill="x")
        logo = tk.Canvas(brand, width=42, height=30, bg=NV_GREEN, highlightthickness=0)
        logo.pack(side="left", padx=(0, 10))
        logo.create_arc(4, 3, 38, 27, start=0, extent=180, style="arc", outline="#0f1115", width=2.5)
        logo.create_arc(7, 7, 35, 23, start=180, extent=180, style="arc", outline="#0f1115", width=2.5)
        logo.create_arc(11, 10, 31, 20, start=0, extent=180, style="arc", outline="#0f1115", width=2.2)
        logo.create_oval(18, 12, 24, 18, fill="#0f1115", outline="")
        tk.Label(brand, text="NVIDIA APP", bg=BG_SIDEBAR, fg=TEXT_MAIN, font=("Inter", 13, "bold")).pack(side="left")

        self.nav_buttons = {}
        for item in ["Home", "System", "Graphics", "Performance", "Settings"]:
            btn = tk.Button(
                self.sidebar, text=f"  {item}", anchor="w", bg=BG_SIDEBAR, fg=TEXT_MUTED,
                activebackground=BG_CARD, activeforeground=TEXT_MAIN, relief="flat", bd=0,
                font=("Inter", 11, "bold"), padx=20, pady=12, cursor="hand2",
                command=lambda p=item: self.show_page(p)
            )
            btn.pack(fill="x", pady=2)
            self.nav_buttons[item] = btn

        bottom_box = tk.Frame(self.sidebar, bg=BG_SIDEBAR)
        bottom_box.pack(side="bottom", fill="x", padx=16, pady=16)
        self.status_bar = tk.Label(bottom_box, text="Driver: Detecting...", bg=BG_SIDEBAR, fg=TEXT_MUTED, font=("Inter", 8), wraplength=185, justify="left")
        self.status_bar.pack(anchor="w", pady=(0, 8))
        self.upd_btn = ttk.Button(bottom_box, text="Check for Updates", style="Secondary.TButton", command=self.check_for_updates)
        self.upd_btn.pack(fill="x")

        self.main = tk.Frame(self.root, bg=BG_DARK, padx=28, pady=22)
        self.main.pack(side="right", fill="both", expand=True)
        self.header_lbl = ttk.Label(self.main, text="Graphics", style="Title.TLabel")
        self.header_lbl.pack(anchor="w", pady=(0, 16))

        self.pages = {p: tk.Frame(self.main, bg=BG_DARK) for p in ["Home", "System", "Graphics", "Performance", "Settings"]}
        self.build_home_page()
        self.build_system_page()
        self.build_graphics_page()
        self.build_performance_page()
        self.build_settings_page()

    def show_page(self, name):
        self.header_lbl.config(text=name)
        for k, btn in self.nav_buttons.items():
            btn.config(bg=BG_CARD if k == name else BG_SIDEBAR, fg=NV_GREEN if k == name else TEXT_MUTED)
        for frame in self.pages.values():
            frame.pack_forget()
        self.pages[name].pack(fill="both", expand=True)

    def make_card(self, parent, title, subtitle=""):
        card = tk.Frame(parent, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=18, pady=14)
        ttk.Label(card, text=title, style="CardTitle.TLabel").pack(anchor="w")
        if subtitle:
            ttk.Label(card, text=subtitle, style="Muted.TLabel").pack(anchor="w", pady=(2, 10))
        return card

    def build_home_page(self):
        p = self.pages["Home"]
        hero = self.make_card(p, "GeForce RTX Control Center (CachyOS Wayland)", "Hardware telemetry, 3D driver profiles, and power tuning.")
        hero.pack(fill="x", pady=(0, 16))
        self.gpu_name_lbl = tk.Label(hero, text="Detecting NVIDIA GPU...", bg=BG_CARD, fg=NV_GREEN, font=("Inter", 14, "bold"))
        self.gpu_name_lbl.pack(anchor="w", pady=(6, 4))
        self.driver_info_lbl = ttk.Label(hero, text="Querying nvidia-smi...", style="Muted.TLabel")
        self.driver_info_lbl.pack(anchor="w")

        quick = tk.Frame(p, bg=BG_DARK)
        quick.pack(fill="x")
        for title, desc, target in [
            ("3D Graphics Settings", "22 NVIDIA Control Panel settings (AF, AA, Reflex, FPS Cap, VRR)", "Graphics"),
            ("Performance Tuning", "Adjust GPU Power Limit (W) and Persistence Mode", "Performance"),
            ("System Telemetry", "Live Temperature, Clocks, Power Draw, and VRAM", "System")
        ]:
            c = self.make_card(quick, title, desc)
            c.pack(side="left", fill="both", expand=True, padx=6)
            ttk.Button(c, text="Open", style="NV.TButton", command=lambda t=target: self.show_page(t)).pack(anchor="w", pady=(10, 0))

    def build_system_page(self):
        p = self.pages["System"]
        grid = tk.Frame(p, bg=BG_DARK)
        grid.pack(fill="x", pady=(0, 14))
        self.metric_labels = {}
        for idx, (key, title, default) in enumerate([
            ("temp", "GPU Temperature", "-- °C"),
            ("util", "GPU Utilization", "-- %"),
            ("power", "Power Draw", "-- W"),
            ("vram", "VRAM Usage", "-- / -- MiB")
        ]):
            c = self.make_card(grid, title)
            c.grid(row=0, column=idx, sticky="nsew", padx=5)
            grid.columnconfigure(idx, weight=1)
            lbl = ttk.Label(c, text=default, style="Metric.TLabel")
            lbl.pack(anchor="w", pady=(8, 0))
            self.metric_labels[key] = lbl

        details = self.make_card(p, "Hardware Clocks & Thermal Details", "Real-time NVML sensor telemetry")
        details.pack(fill="x", pady=(0, 14))
        self.clocks_lbl = tk.Label(details, text="Graphics Clock: -- MHz   |   Memory Clock: -- MHz   |   Fan Speed: -- %   |   P-State: --", bg=BG_CARD, fg=TEXT_MAIN, font=("Inter", 10))
        self.clocks_lbl.pack(anchor="w", pady=(6, 0))

        graph_card = self.make_card(p, "Live Telemetry Graph (60s History)", "Green: GPU Utilization (%)   |   Amber: Temperature (°C)")
        graph_card.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(graph_card, bg=BG_DARK, height=200, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, pady=(8, 0))

    def build_graphics_page(self):
        p = self.pages["Graphics"]
        top = self.make_card(p, "3D & Driver Settings (NVIDIA Control Panel Mode)", "Click any Setting dropdown to customize Linux OpenGL / Vulkan / DXVK driver parameters")
        top.pack(fill="both", expand=True)

        hdr = tk.Frame(top, bg=BG_INPUT, padx=12, pady=8)
        hdr.pack(fill="x", pady=(6, 0))
        tk.Label(hdr, text="Feature", bg=BG_INPUT, fg=TEXT_MAIN, font=("Inter", 10, "bold"), width=38, anchor="w").pack(side="left")
        tk.Label(hdr, text="Setting", bg=BG_INPUT, fg=TEXT_MAIN, font=("Inter", 10, "bold"), anchor="w").pack(side="left", padx=10)

        wrap = tk.Frame(top, bg=BG_DARK)
        wrap.pack(fill="both", expand=True)
        canvas = tk.Canvas(wrap, bg=BG_DARK, highlightthickness=0, height=340)
        sb = ttk.Scrollbar(wrap, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=BG_DARK)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        def _on_wheel(e):
            if getattr(e, "num", None) == 4 or getattr(e, "delta", 0) > 0:
                canvas.yview_scroll(-2, "units")
            elif getattr(e, "num", None) == 5 or getattr(e, "delta", 0) < 0:
                canvas.yview_scroll(2, "units")
        for seq in ("<Button-4>", "<Button-5>", "<MouseWheel>"):
            canvas.bind_all(seq, lambda e: _on_wheel(e) if self.pages["Graphics"].winfo_ismapped() else None)

        self.gfx_specs = [
            ("Image Scaling (NIS / FSR)", ["Application-controlled", "On (Sharpen)"], "Application-controlled"),
            ("Anisotropic filtering", ["Application-controlled", "Off", "2x", "4x", "8x", "16x"], "16x"),
            ("Antialiasing - FXAA", ["Off", "On"], "Off"),
            ("Antialiasing - Gamma correction", ["On", "Off"], "On"),
            ("Antialiasing - Mode", ["Application-controlled", "Enhance the application setting", "Override any application setting"], "Application-controlled"),
            ("Antialiasing - Setting", ["Application-controlled", "2x MSAA", "4x MSAA", "8x MSAA"], "Application-controlled"),
            ("CUDA - GPUs", ["All", "GPU 0 Only"], "All"),
            ("CUDA - Sysmem Fallback Policy", ["Driver Default", "Prefer No Sysmem Fallback"], "Driver Default"),
            ("Low Latency Mode (NVIDIA Reflex)", ["Off", "On", "Ultra"], "On"),
            ("Max Frame Rate", ["Off", "60 FPS", "120 FPS", "144 FPS", "165 FPS", "240 FPS"], "Off"),
            ("Monitor Technology", ["G-SYNC Compatible", "Fixed Refresh"], "G-SYNC Compatible"),
            ("OpenGL rendering GPU", ["Auto-select", "NVIDIA GeForce GPU"], "NVIDIA GeForce GPU"),
            ("Power management mode", ["Normal", "Prefer maximum performance", "Adaptive"], "Prefer maximum performance"),
            ("Shader Cache Size", ["Driver Default", "Unlimited (Skip Cleanup)", "Disabled"], "Unlimited (Skip Cleanup)"),
            ("Texture filtering - Anisotropic sample opt.", ["Off", "On"], "On"),
            ("Texture filtering - Negative LOD bias", ["Allow", "Clamp"], "Clamp"),
            ("Texture filtering - Quality", ["High quality", "Quality", "Performance", "High performance"], "Quality"),
            ("Texture filtering - Trilinear optimization", ["On", "Off"], "On"),
            ("Threaded optimization", ["Auto", "On", "Off"], "Auto"),
            ("Triple buffering", ["Off", "On"], "Off"),
            ("Vertical sync", ["Use the 3D application setting", "Off", "On", "Fast (Adaptive)"], "Use the 3D application setting"),
            ("MangoHud Performance Overlay", ["Off", "On (FPS + Frametime)"], "Off")
        ]

        self.gfx_vars = {}
        for idx, (feat, opts, default) in enumerate(self.gfx_specs):
            row_bg = BG_CARD if idx % 2 == 0 else "#181c24"
            row = tk.Frame(inner, bg=row_bg, padx=12, pady=6)
            row.pack(fill="x")
            tk.Label(row, text=feat, bg=row_bg, fg=TEXT_MAIN, font=("Inter", 10), width=38, anchor="w").pack(side="left")
            var = tk.StringVar(value=default)
            cb = ttk.Combobox(row, textvariable=var, values=opts, state="readonly", width=32)
            cb.pack(side="left", padx=10)
            for seq in ("<Button-4>", "<Button-5>", "<MouseWheel>"):
                cb.bind(seq, lambda e, fn=_on_wheel: (fn(e), "break")[1])
            self.gfx_vars[feat] = var

        bar = tk.Frame(top, bg=BG_CARD, pady=10)
        bar.pack(fill="x")
        ttk.Button(bar, text="Apply & Save 3D Settings", style="NV.TButton", command=self.save_graphics_profile).pack(side="left", padx=(0, 8))
        ttk.Button(bar, text="Restore Defaults", style="Secondary.TButton", command=self.restore_gfx_defaults).pack(side="left")
        self.gfx_status = ttk.Label(bar, text="Profile: ~/.config/nvidia-linux-app/profile.env", style="Muted.TLabel")
        self.gfx_status.pack(side="right")

    def build_performance_page(self):
        p = self.pages["Performance"]
        card = self.make_card(p, "GPU Power Limit & Persistence Control", "Uses PolicyKit (pkexec) authentication to apply hardware limits via nvidia-smi")
        card.pack(fill="x", pady=(0, 14))
        self.pl_val_lbl = tk.Label(card, text="Target Power Limit: 250 W", bg=BG_CARD, fg=NV_GREEN, font=("Inter", 12, "bold"))
        self.pl_val_lbl.pack(anchor="w", pady=(8, 4))
        self.pl_slider = ttk.Scale(card, from_=100, to=450, orient="horizontal", command=self.on_slider_move)
        self.pl_slider.set(250)
        self.pl_slider.pack(fill="x", pady=(0, 12))
        btn_row = tk.Frame(card, bg=BG_CARD)
        btn_row.pack(anchor="w")
        ttk.Button(btn_row, text="Apply Power Limit", style="NV.TButton", command=self.apply_power_limit).pack(side="left", padx=(0, 8))
        ttk.Button(btn_row, text="Reset to Default", style="Secondary.TButton", command=self.reset_power_limit).pack(side="left", padx=(0, 8))
        ttk.Button(btn_row, text="Enable Persistence Mode", style="Secondary.TButton", command=self.enable_persistence).pack(side="left")
        self.perf_status = ttk.Label(card, text="Status: Ready", style="Muted.TLabel")
        self.perf_status.pack(anchor="w", pady=(12, 0))

    def build_settings_page(self):
        p = self.pages["Settings"]
        card = self.make_card(p, "NVIDIA App — System & Wayland Diagnostics", "CachyOS / KDE Plasma 6 environment status")
        card.pack(fill="x")
        self.diag_text = tk.Text(card, height=14, bg=BG_DARK, fg=TEXT_MAIN, font=("Monospace", 9), relief="flat", padx=10, pady=10)
        self.diag_text.pack(fill="x", pady=(8, 10))
        ttk.Button(card, text="Refresh Diagnostics", style="NV.TButton", command=self.refresh_diag).pack(anchor="w")
        self.refresh_diag()

    def restore_gfx_defaults(self):
        for feat, opts, default in self.gfx_specs:
            self.gfx_vars[feat].set(default)
        self.gfx_status.config(text="Restored defaults (click Apply to save)", foreground=TEXT_MUTED)

    def save_graphics_profile(self):
        g = {k: v.get() for k, v in self.gfx_vars.items()}
        af_map = {"Application-controlled": None, "Off": "0", "2x": "1", "4x": "2", "8x": "3", "16x": "4"}
        aa_map = {"Application-controlled": None, "2x MSAA": "1", "4x MSAA": "5", "8x MSAA": "7"}
        fps_val = g["Max Frame Rate"].split()[0] if g["Max Frame Rate"] != "Off" else "0"
        vsync_map = {"Use the 3D application setting": None, "Off": "0", "On": "1", "Fast (Adaptive)": "0"}
        gsync = 1 if g["Monitor Technology"] == "G-SYNC Compatible" else 0
        sc_en = 0 if g["Shader Cache Size"] == "Disabled" else 1
        sc_unlim = 1 if "Unlimited" in g["Shader Cache Size"] else 0
        threaded = 0 if g["Threaded optimization"] == "Off" else 1
        fxaa = 1 if g["Antialiasing - FXAA"] == "On" else 0
        llm = g["Low Latency Mode (NVIDIA Reflex)"]
        max_frames = 1 if llm == "Ultra" else (2 if llm == "On" else 0)
        mhud = 1 if "On" in g["MangoHud Performance Overlay"] else 0
        prime = 1 if g["OpenGL rendering GPU"] == "NVIDIA GeForce GPU" else 0
        cuda_dev = "0" if g["CUDA - GPUs"] == "GPU 0 Only" else "0,1,2,3"
        env_lines = [
            "# Generated by NVIDIA App — Linux Edition",
            f"export __GL_GSYNC_ALLOWED={gsync}",
            f"export __GL_VRR_ALLOWED={gsync}",
            f"export __GL_SHADER_DISK_CACHE={sc_en}",
            f"export __GL_SHADER_DISK_CACHE_SKIP_CLEANUP={sc_unlim}",
            f"export __GL_THREADED_OPTIMIZATIONS={threaded}",
            f"export __GL_AllowFXAA={fxaa}",
            f"export __GL_MaxFramesAllowed={max_frames}",
            f"export DXVK_FRAME_RATE={fps_val}",
            f"export MANGOHUD={mhud}",
            f"export __NV_PRIME_RENDER_OFFLOAD={prime}",
            f"export CUDA_VISIBLE_DEVICES={cuda_dev}"
        ]
        af_val = af_map.get(g["Anisotropic filtering"])
        if af_val is not None:
            env_lines.append(f"export __GL_LOG_MAX_ANISO={af_val}")
        aa_val = aa_map.get(g["Antialiasing - Setting"])
        if aa_val is not None:
            env_lines.append(f"export __GL_FSAA_MODE={aa_val}")
        vs_val = vsync_map.get(g["Vertical sync"])
        if vs_val is not None:
            env_lines.append(f"export __GL_SYNC_TO_VBLANK={vs_val}")

        cfg_dir = os.path.expanduser("~/.config/nvidia-linux-app")
        os.makedirs(cfg_dir, exist_ok=True)
        with open(os.path.join(cfg_dir, "profile.env"), "w") as f:
            f.write("\n".join(env_lines) + "\n")

        bin_dir = os.path.expanduser("~/.local/bin")
        os.makedirs(bin_dir, exist_ok=True)
        run_path = os.path.join(bin_dir, "nvidia-run")
        with open(run_path, "w") as f:
            f.write("#!/usr/bin/env bash\nsource ~/.config/nvidia-linux-app/profile.env\nexec \"$@\"\n")
        os.chmod(run_path, 0o755)
        self.gfx_status.config(text="Saved! Use: nvidia-run <game> (or Steam: nvidia-run %command%)", foreground=NV_GREEN)

    def detect_limits(self):
        res = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,power.min_limit,power.max_limit,power.default_limit", "--format=csv,noheader,nounits"], capture_output=True, text=True)
        if res.returncode == 0 and res.stdout.strip():
            parts = [x.strip() for x in res.stdout.strip().splitlines()[0].split(",")]
            if len(parts) >= 5:
                self.gpu_name_lbl.config(text=parts[0])
                self.driver_info_lbl.config(text=f"NVIDIA Driver {parts[1]}  •  Power Range: {parts[2]}W – {parts[3]}W (Default {parts[4]}W)")
                self.status_bar.config(text=f"{parts[0]}\nDriver {parts[1]}")
                try:
                    self.min_pl, self.max_pl, self.def_pl = int(float(parts[2])), int(float(parts[3])), int(float(parts[4]))
                    self.pl_slider.config(from_=self.min_pl, to=self.max_pl)
                    self.pl_slider.set(self.def_pl)
                    self.pl_val_lbl.config(text=f"Target Power Limit: {self.def_pl} W (Range: {self.min_pl}W - {self.max_pl}W)")
                except ValueError:
                    pass

    def on_slider_move(self, val):
        w = int(float(val))
        self.pl_val_lbl.config(text=f"Target Power Limit: {w} W (Range: {self.min_pl}W - {self.max_pl}W)")

    def apply_power_limit(self):
        w = str(int(float(self.pl_slider.get())))
        res = subprocess.run(["pkexec", "nvidia-smi", "-pl", w], capture_output=True, text=True)
        if res.returncode == 0:
            self.perf_status.config(text=f"Applied {w}W power limit successfully.", foreground=NV_GREEN)
        else:
            self.perf_status.config(text=res.stderr.strip() or "Authorization cancelled or unsupported.", foreground="#ff5c5c")

    def reset_power_limit(self):
        self.pl_slider.set(self.def_pl)
        self.apply_power_limit()

    def enable_persistence(self):
        res = subprocess.run(["pkexec", "nvidia-smi", "-pm", "1"], capture_output=True, text=True)
        if res.returncode == 0:
            self.perf_status.config(text="Persistence mode enabled (-pm 1).", foreground=NV_GREEN)
        else:
            self.perf_status.config(text=res.stderr.strip() or "Failed to enable persistence mode.", foreground="#ff5c5c")

    def check_for_updates(self):
        self.upd_btn.config(text="Checking...", state="disabled")
        threading.Thread(target=self._run_update_check, daemon=True).start()

    def _run_update_check(self):
        app_ver = "v1.0.0"
        repo_url = "https://github.com"
        api_url = "https://github.com"
        app_msg = f"NVIDIA App ({app_ver}): Up to date."
        has_release = False
        try:
            req = urllib.request.Request(api_url, headers={"User-Agent": "nvidia-linux-app"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode())
                tag = data.get("tag_name", "")
                if tag and tag != app_ver:
                    app_msg = f"New NVIDIA App release available: {tag}"
                    has_release = True
                else:
                    app_msg = f"NVIDIA App ({tag or app_ver}): Latest version installed."
        except Exception:
            app_msg = f"NVIDIA App ({app_ver}): No published releases yet on GitHub."

        drv_msg = "NVIDIA Driver: Up to date."
        try:
            res = subprocess.run(["checkupdates"], capture_output=True, text=True, timeout=10)
            nv_lines = [l for l in res.stdout.splitlines() if "nvidia" in l.lower()]
            if nv_lines:
                drv_msg = "Driver updates available:\n" + "\n".join(nv_lines)
        except Exception:
            pass

        def _finish():
            self.upd_btn.config(text="Check for Updates", state="normal")
            full_msg = f"{app_msg}\n\n{drv_msg}\n\nOpen GitHub Releases page now?"
            title = "Updates Available" if has_release else "Update Check Complete"
            if messagebox.askyesno(title, full_msg):
                webbrowser.open(repo_url)

        self.root.after(0, _finish)

    def refresh_diag(self):
        res = subprocess.run(["nvidia-smi"], capture_output=True, text=True)
        self.diag_text.delete("1.0", tk.END)
        self.diag_text.insert(tk.END, res.stdout if res.returncode == 0 else res.stderr)

    def draw_graph(self):
        c = self.canvas
        c.delete("all")
        w = c.winfo_width() or 760
        h = c.winfo_height() or 200
        for y in range(0, h, 40):
            c.create_line(0, y, w, y, fill=BORDER)
        if len(self.util_history) > 1:
            step = w / (len(self.util_history) - 1)
            u_pts, t_pts = [], []
            for i, (u, t) in enumerate(zip(self.util_history, self.temp_history)):
                x = i * step
                u_pts.extend([x, h - (min(u, 100) / 100.0) * (h - 16) - 8])
                t_pts.extend([x, h - (min(t, 100) / 100.0) * (h - 16) - 8])
            c.create_line(u_pts, fill=NV_GREEN, width=2, smooth=True)
            c.create_line(t_pts, fill="#f5a623", width=2, smooth=True)

    def poll_telemetry(self):
        q = "temperature.gpu,utilization.gpu,power.draw,power.limit,memory.used,memory.total,clocks.current.graphics,clocks.current.memory,fan.speed,pstate"
        while True:
            res = subprocess.run(["nvidia-smi", f"--query-gpu={q}", "--format=csv,noheader,nounits"], capture_output=True, text=True)
            if res.returncode == 0 and res.stdout.strip():
                parts = [x.strip() for x in res.stdout.strip().splitlines()[0].split(",")]
                if len(parts) >= 10:
                    temp, util, pdraw, plim, mused, mtot, gclk, mclk, fan, pstate = parts[:10]
                    try:
                        self.temp_history.append(float(temp))
                        self.util_history.append(float(util))
                    except ValueError:
                        pass
                    self.root.after(0, lambda t=temp, u=util, pd=pdraw, pl=plim, mu=mused, mt=mtot, gc=gclk, mc=mclk, fn=fan, ps=pstate: self.update_ui(t, u, pd, pl, mu, mt, gc, mc, fn, ps))
            time.sleep(1)

    def update_ui(self, temp, util, pdraw, plim, mused, mtot, gclk, mclk, fan, pstate):
        self.metric_labels["temp"].config(text=f"{temp} °C")
        self.metric_labels["util"].config(text=f"{util} %")
        self.metric_labels["power"].config(text=f"{pdraw} / {plim} W")
        self.metric_labels["vram"].config(text=f"{mused} / {mtot} MiB")
        self.clocks_lbl.config(text=f"Graphics Clock: {gclk} MHz   |   Memory Clock: {mclk} MHz   |   Fan Speed: {fan} %   |   Performance State: {pstate}")
        self.draw_graph()

if __name__ == "__main__":
    root = tk.Tk()
    app = NvidiaLinuxApp(root)
    root.mainloop()
