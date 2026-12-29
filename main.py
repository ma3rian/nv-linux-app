import os
import re
import json
import time
import shutil
import threading
import subprocess
import webbrowser
import urllib.request
from collections import deque
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

BG_DARK = "#0f1115"
BG_SIDEBAR = "#161920"
BG_CARD = "#1c2029"
BG_PILL = "#14171d"
BG_INPUT = "#252a36"
NV_GREEN = "#76b900"
NV_GREEN_HOVER = "#89d600"
COL_TEMP = "#f5a623"
COL_POWER = "#38bdf8"
COL_VRAM = "#c084fc"
TEXT_MAIN = "#f0f2f5"
TEXT_MUTED = "#8e96a4"
BORDER = "#2c3240"

def draw_rounded_rect(canvas, x1, y1, x2, y2, r=14, **kwargs):
    r = min(r, max(1, (x2 - x1) / 2), max(1, (y2 - y1) / 2))
    pts = [
        x1+r, y1, x1+r, y1, x2-r, y1, x2-r, y1, x2, y1,
        x2, y1+r, x2, y1+r, x2, y2-r, x2, y2-r, x2, y2,
        x2-r, y2, x2-r, y2, x1+r, y2, x1+r, y2, x1, y2,
        x1, y2-r, x1, y2-r, x1, y1+r, x1, y1+r, x1, y1
    ]
    return canvas.create_polygon(pts, smooth=True, **kwargs)

class RoundedCard(tk.Canvas):
    def __init__(self, parent, bg_parent=BG_DARK, bg_card=BG_CARD, border=BORDER, radius=16, pad=16, auto_height=True, **kwargs):
        super().__init__(parent, bg=bg_parent, highlightthickness=0, bd=0, **kwargs)
        self.bg_card = bg_card
        self.border = border
        self.radius = radius
        self.pad = pad
        self.auto_height = auto_height
        self.inner = tk.Frame(self, bg=bg_card)
        self.win_id = self.create_window(pad, pad, window=self.inner, anchor="nw")
        self.bind("<Configure>", self._on_resize)
        if auto_height:
            self.inner.bind("<Configure>", self._on_inner_resize)

    def _on_inner_resize(self, _e=None):
        req_h = self.inner.winfo_reqheight() + self.pad * 2
        if abs(self.winfo_height() - req_h) > 2:
            self.configure(height=req_h)

    def _on_resize(self, e):
        w, h = max(24, e.width), max(24, e.height)
        self.delete("bg_shape")
        draw_rounded_rect(self, 1, 1, w - 2, h - 2, r=self.radius, fill=self.bg_card, outline=self.border, width=1.5, tags="bg_shape")
        self.tag_lower("bg_shape")
        self.itemconfig(self.win_id, width=max(10, w - self.pad * 2))
        if not self.auto_height:
            self.itemconfig(self.win_id, height=max(10, h - self.pad * 2))

class RoundedButton(tk.Canvas):
    def __init__(self, parent, text, command=None, bg_parent=BG_CARD, bg_btn=NV_GREEN, bg_hover=NV_GREEN_HOVER, fg="#000000", width=120, height=32, radius=10, font=("Inter", 9, "bold")):
        super().__init__(parent, width=width, height=height, bg=bg_parent, highlightthickness=0, bd=0, cursor="hand2")
        self.text = text
        self.command = command
        self.bg_btn = bg_btn
        self.bg_hover = bg_hover
        self.fg = fg
        self.radius = radius
        self.font = font
        self.disabled = False
        self._draw(self.bg_btn)
        self.bind("<Enter>", lambda e: self._draw(self.bg_hover) if not self.disabled else None)
        self.bind("<Leave>", lambda e: self._draw(self.bg_btn) if not self.disabled else None)
        self.bind("<Button-1>", self._on_click)
        self.bind("<Configure>", lambda e: self._draw(self.bg_btn))

    def _draw(self, fill_col):
        w = max(20, self.winfo_width() if self.winfo_width() > 1 else int(self["width"]))
        h = max(20, self.winfo_height() if self.winfo_height() > 1 else int(self["height"]))
        self.delete("all")
        draw_rounded_rect(self, 1, 1, w - 1, h - 1, r=self.radius, fill=fill_col, outline="")
        self.create_text(w / 2, h / 2, text=self.text, fill=self.fg, font=self.font)

    def _on_click(self, _e):
        if not self.disabled and self.command:
            self.command()

    def set_state(self, text=None, disabled=False):
        if text is not None:
            self.text = text
        self.disabled = disabled
        self._draw(BG_INPUT if disabled else self.bg_btn)

class NvidiaLinuxApp:
    def __init__(self, root):
        self.root = root
        self.root.title("NVIDIA App — Linux Edition")
        self.root.geometry("1120x720")
        self.root.configure(bg=BG_DARK)
        self.root.minsize(900, 620)

        self.temp_history = deque([0] * 60, maxlen=60)
        self.util_history = deque([0] * 60, maxlen=60)
        self.min_pl, self.max_pl, self.def_pl = 100, 350, 250

        self.setup_styles()
        self.build_layout()
        self.detect_limits()
        self.show_page("Info")
        threading.Thread(target=self.poll_telemetry, daemon=True).start()
        threading.Thread(target=self.watch_game_processes, daemon=True).start()

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background=BG_DARK)
        style.configure("Card.TFrame", background=BG_CARD)
        style.configure("TLabel", background=BG_CARD, foreground=TEXT_MAIN, font=("Inter", 10))
        style.configure("Title.TLabel", background=BG_DARK, foreground=TEXT_MAIN, font=("Inter", 18, "bold"))
        style.configure("CardTitle.TLabel", background=BG_CARD, foreground=TEXT_MAIN, font=("Inter", 11, "bold"))
        style.configure("Muted.TLabel", background=BG_CARD, foreground=TEXT_MUTED, font=("Inter", 9))
        style.configure("Horizontal.TScale", background=BG_CARD, troughcolor=BG_INPUT)

    def make_card(self, parent, title="", subtitle="", pad=14):
        rc = RoundedCard(parent, bg_parent=BG_DARK, bg_card=BG_CARD, border=BORDER, radius=14, pad=pad)
        if title:
            ttk.Label(rc.inner, text=title, style="CardTitle.TLabel").pack(anchor="w")
        if subtitle:
            ttk.Label(rc.inner, text=subtitle, style="Muted.TLabel").pack(anchor="w", pady=(2, 8))
        return rc

    def build_layout(self):
        self.sidebar = tk.Frame(self.root, bg=BG_SIDEBAR, width=225)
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
        for item in ["Info", "System", "Graphics", "Performance"]:
            btn = RoundedButton(
                self.sidebar, text=item, bg_parent=BG_SIDEBAR, bg_btn=BG_SIDEBAR,
                bg_hover=BG_CARD, fg=TEXT_MUTED, width=192, height=38, radius=10,
                font=("Inter", 11, "bold"), command=lambda p=item: self.show_page(p)
            )
            btn.pack(fill="x", padx=16, pady=3)
            self.nav_buttons[item] = btn

        bottom_box = tk.Frame(self.sidebar, bg=BG_SIDEBAR)
        bottom_box.pack(side="bottom", fill="x", padx=16, pady=16)
        self.status_bar = tk.Label(bottom_box, text="Driver: Detecting...", bg=BG_SIDEBAR, fg=TEXT_MUTED, font=("Inter", 8), wraplength=185, justify="left")
        self.status_bar.pack(anchor="w", pady=(0, 8))
        self.upd_btn = RoundedButton(bottom_box, text="Check for Updates", bg_parent=BG_SIDEBAR, bg_btn=BG_INPUT, bg_hover=BORDER, fg=TEXT_MAIN, width=192, height=32, radius=10, command=self.check_for_updates)
        self.upd_btn.pack(fill="x")

        self.main = tk.Frame(self.root, bg=BG_DARK, padx=26, pady=20)
        self.main.pack(side="right", fill="both", expand=True)
        self.header_lbl = ttk.Label(self.main, text="Info", style="Title.TLabel")
        self.header_lbl.pack(anchor="w", pady=(0, 14))

        self.pages = {p: tk.Frame(self.main, bg=BG_DARK) for p in ["Info", "System", "Graphics", "Performance"]}
        self.build_info_page()
        self.build_system_page()
        self.build_graphics_page()
        self.build_performance_page()

    def show_page(self, name):
        self.header_lbl.config(text=name)
        for k, btn in self.nav_buttons.items():
            btn.bg_btn = BG_CARD if k == name else BG_SIDEBAR
            btn.fg = NV_GREEN if k == name else TEXT_MUTED
            btn._draw(btn.bg_btn)
        for frame in self.pages.values():
            frame.pack_forget()
        self.pages[name].pack(fill="both", expand=True)

    def build_info_page(self):
        p = self.pages["Info"]
        hero = self.make_card(p, "GeForce RTX Control Center (CachyOS Wayland)", "Hardware telemetry, per-game 3D driver profiles, and NVML tuning.")
        hero.pack(fill="x", pady=(0, 12))
        self.gpu_name_lbl = tk.Label(hero.inner, text="Detecting NVIDIA GPU...", bg=BG_CARD, fg=NV_GREEN, font=("Inter", 14, "bold"))
        self.gpu_name_lbl.pack(anchor="w", pady=(4, 2))
        self.driver_info_lbl = tk.Label(hero.inner, text="Querying nvidia-smi...", bg=BG_CARD, fg=TEXT_MUTED, font=("Inter", 9))
        self.driver_info_lbl.pack(anchor="w")

        quick = tk.Frame(p, bg=BG_DARK, height=175)
        quick.pack(fill="x", pady=(0, 12))
        quick.pack_propagate(False)
        cards = [
            ("Per-Game 3D Profiles", "22 NVIDIA Control Panel settings for Global & custom games", "Graphics"),
            ("Performance Tuning", "Adjust Power Limit (W), Clock Offsets, and Fan Control", "Performance"),
            ("System Telemetry", "Live Temperature, Clocks, Power Draw, and VRAM", "System")
        ]
        for (title, desc, target), (rx, rw) in zip(cards, [(0.0, 0.32), (0.34, 0.32), (0.68, 0.32)]):
            c = RoundedCard(quick, bg_parent=BG_DARK, bg_card=BG_CARD, border=BORDER, radius=16, pad=16, auto_height=False)
            c.place(relx=rx, rely=0.0, relwidth=rw, relheight=1.0)
            c.inner.pack_propagate(False)
            tl = tk.Label(c.inner, text=title, bg=BG_CARD, fg=TEXT_MAIN, font=("Inter", 11, "bold"), anchor="w", justify="left")
            tl.pack(anchor="w", fill="x")
            sub = tk.Label(c.inner, text=desc, bg=BG_CARD, fg=TEXT_MUTED, font=("Inter", 9), anchor="w", justify="left", wraplength=180)
            sub.pack(anchor="w", fill="x", pady=(6, 0))
            RoundedButton(c.inner, text="Open", width=110, height=32, radius=10, command=lambda t=target: self.show_page(t)).pack(side="bottom", anchor="center")
            def _on_card_cfg(e, t_lbl=tl, s_lbl=sub):
                inner_w = max(80, e.width - 36)
                f_sz = 10 if inner_w > 260 else 9
                t_lbl.configure(wraplength=inner_w)
                s_lbl.configure(wraplength=inner_w, font=("Inter", f_sz))
            c.bind("<Configure>", _on_card_cfg)

        bot = tk.Frame(p, bg=BG_DARK)
        bot.pack(fill="both", expand=True)
        bot.columnconfigure(0, weight=1, uniform="info_bot")
        bot.columnconfigure(1, weight=1, uniform="info_bot")
        bot.rowconfigure(0, weight=1)

        pill_card = RoundedCard(bot, bg_parent=BG_DARK, bg_card=BG_PILL, border=BORDER, radius=16, pad=16, auto_height=False)
        pill_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        hdr_pill = tk.Frame(pill_card.inner, bg=BG_PILL)
        hdr_pill.pack(anchor="w", pady=(0, 8))
        dot = tk.Canvas(hdr_pill, width=12, height=12, bg=BG_PILL, highlightthickness=0)
        dot.pack(side="left", padx=(0, 6))
        dot.create_oval(2, 2, 10, 10, fill="#10b981", outline="")
        tk.Label(hdr_pill, text="CACHYOS LIVE TELEMETRY", bg=BG_PILL, fg="#10b981", font=("Monospace", 10, "bold")).pack(side="left")
        self.cachy_bar_lbl = tk.Label(pill_card.inner, text="Loading live system telemetry...", bg=BG_PILL, fg=TEXT_MAIN, font=("Monospace", 10), justify="left", anchor="w")
        self.cachy_bar_lbl.pack(anchor="w", fill="x")

        info_card = RoundedCard(bot, bg_parent=BG_DARK, bg_card=BG_CARD, border=BORDER, radius=16, pad=16, auto_height=False)
        info_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        ttk.Label(info_card.inner, text="Hardware & Driver Summary", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(info_card.inner, text="Live NVML & CachyOS Wayland status", style="Muted.TLabel").pack(anchor="w", pady=(2, 8))
        self.sys_summary_lbl = tk.Label(info_card.inner, text="Detecting...", bg=BG_CARD, fg=TEXT_MAIN, font=("Inter", 10), justify="left", anchor="w")
        self.sys_summary_lbl.pack(anchor="w", fill="x")

    def build_system_page(self):
        p = self.pages["System"]
        grid = tk.Frame(p, bg=BG_DARK, height=96)
        grid.pack(fill="x", pady=(0, 12))
        grid.pack_propagate(False)

        self.metric_labels = {}
        self.metric_titles = []
        specs = [
            ("temp", "GPU Temp", "-- °C", COL_TEMP, 0.0),
            ("util", "GPU Util", "-- %", NV_GREEN, 0.255),
            ("power", "Power Draw", "-- / -- W", COL_POWER, 0.51),
            ("vram", "VRAM Usage", "-- / -- MiB", COL_VRAM, 0.765)
        ]
        for key, title, default, color, rx in specs:
            c = RoundedCard(grid, bg_parent=BG_DARK, bg_card=BG_CARD, border=BORDER, radius=14, pad=12, auto_height=False)
            c.place(relx=rx, rely=0.0, relwidth=0.235, relheight=1.0)
            t_lbl = tk.Label(c.inner, text=title, bg=BG_CARD, fg=TEXT_MUTED, font=("Inter", 10, "bold"), anchor="w")
            t_lbl.pack(anchor="w", fill="x")
            v_lbl = tk.Label(c.inner, text=default, bg=BG_CARD, fg=color, font=("Inter", 15, "bold"), anchor="w")
            v_lbl.pack(anchor="w", fill="x", pady=(6, 0))
            self.metric_titles.append(t_lbl)
            self.metric_labels[key] = v_lbl

        def _scale_sys_cards(e):
            card_w = max(90, int(e.width * 0.235) - 24)
            t_size = max(8, min(10, card_w // 14))
            v_size = max(10, min(15, card_w // 11))
            for tl in self.metric_titles:
                tl.configure(font=("Inter", t_size, "bold"))
            for vl in self.metric_labels.values():
                vl.configure(font=("Inter", v_size, "bold"))
        grid.bind("<Configure>", _scale_sys_cards)

        mid_wrap = tk.Frame(p, bg=BG_DARK, height=98)
        mid_wrap.pack(fill="x", pady=(0, 12))
        mid_wrap.pack_propagate(False)
        details = RoundedCard(mid_wrap, bg_parent=BG_DARK, bg_card=BG_CARD, border=BORDER, radius=14, pad=14, auto_height=False)
        details.place(relx=0.0, rely=0.0, relwidth=1.0, relheight=1.0)
        ttk.Label(details.inner, text="Hardware Clocks & Thermal Details", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(details.inner, text="Real-time NVML sensor telemetry", style="Muted.TLabel").pack(anchor="w", pady=(2, 6))
        self.clocks_lbl = tk.Label(details.inner, text="Graphics: -- MHz  |  Memory: -- MHz  |  Fan: -- %  |  P-State: --", bg=BG_CARD, fg=TEXT_MAIN, font=("Inter", 10), anchor="w")
        self.clocks_lbl.pack(anchor="w", fill="x")
        def _scale_clocks(e):
            f_sz = 10 if e.width > 640 else (9 if e.width > 500 else 8)
            self.clocks_lbl.configure(font=("Inter", f_sz))
        details.bind("<Configure>", _scale_clocks)

        graph_card = RoundedCard(p, bg_parent=BG_DARK, bg_card=BG_CARD, border=BORDER, radius=14, pad=14)
        graph_card.pack(fill="both", expand=True)
        ttk.Label(graph_card.inner, text="Live Telemetry Graph (60s History)", style="CardTitle.TLabel").pack(anchor="w")
        legend = tk.Frame(graph_card.inner, bg=BG_CARD)
        legend.pack(anchor="w", pady=(2, 10))
        tk.Label(legend, text="GPU Utilization (%)", bg=BG_CARD, fg=NV_GREEN, font=("Inter", 9, "bold")).pack(side="left")
        tk.Label(legend, text="   |   ", bg=BG_CARD, fg=TEXT_MUTED, font=("Inter", 9)).pack(side="left")
        tk.Label(legend, text="Temperature (°C)", bg=BG_CARD, fg=COL_TEMP, font=("Inter", 9, "bold")).pack(side="left")
        self.canvas = tk.Canvas(graph_card.inner, bg=BG_DARK, height=200, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

    def build_graphics_page(self):
        p = self.pages["Graphics"]
        top = RoundedCard(p, bg_parent=BG_DARK, bg_card=BG_CARD, border=BORDER, radius=14, pad=14)
        top.pack(fill="both", expand=True)
        inner_top = top.inner

        prof_bar = tk.Frame(inner_top, bg=BG_CARD, pady=4)
        prof_bar.pack(fill="x")
        tk.Label(prof_bar, text="Active Profile:", bg=BG_CARD, fg=TEXT_MAIN, font=("Inter", 10, "bold")).pack(side="left", padx=(0, 8))
        self.profile_var = tk.StringVar(value="Global")
        self.profile_cb = ttk.Combobox(prof_bar, textvariable=self.profile_var, values=["Global"], state="readonly", width=22)
        self.profile_cb.pack(side="left", padx=(0, 8))
        self.profile_cb.bind("<<ComboboxSelected>>", lambda e: self.load_selected_profile())
        RoundedButton(prof_bar, text="+ Add Game Profile", width=148, height=30, radius=10, command=self.add_game_profile).pack(side="left", padx=(0, 6))
        RoundedButton(prof_bar, text="Delete", bg_btn=BG_INPUT, bg_hover=BORDER, fg=TEXT_MAIN, width=78, height=30, radius=10, command=self.delete_game_profile).pack(side="left", padx=(0, 12))
        self.auto_detect_var = tk.BooleanVar(value=True)
        tk.Checkbutton(prof_bar, text="Auto-Switch on Game Launch", variable=self.auto_detect_var, bg=BG_CARD, fg=NV_GREEN, selectcolor=BG_INPUT, activebackground=BG_CARD, font=("Inter", 9, "bold"), cursor="hand2").pack(side="right")

        exe_bar = tk.Frame(inner_top, bg=BG_CARD, pady=4)
        exe_bar.pack(fill="x")
        tk.Label(exe_bar, text="Process / Exe Match:", bg=BG_CARD, fg=TEXT_MUTED, font=("Inter", 9, "bold")).pack(side="left", padx=(0, 8))
        self.exe_var = tk.StringVar(value="* (All Applications)")
        self.exe_entry = ttk.Entry(exe_bar, textvariable=self.exe_var, width=32)
        self.exe_entry.pack(side="left", padx=(0, 8))
        self.auto_status_lbl = tk.Label(exe_bar, text="Watcher: Global Profile Active", bg=BG_CARD, fg=TEXT_MUTED, font=("Inter", 9))
        self.auto_status_lbl.pack(side="right")

        hdr = tk.Frame(inner_top, bg=BG_INPUT, padx=12, pady=8)
        hdr.pack(fill="x", pady=(6, 0))
        tk.Label(hdr, text="Feature", bg=BG_INPUT, fg=TEXT_MAIN, font=("Inter", 10, "bold"), width=38, anchor="w").pack(side="left")
        tk.Label(hdr, text="Setting", bg=BG_INPUT, fg=TEXT_MAIN, font=("Inter", 10, "bold"), anchor="w").pack(side="left", padx=10)

        wrap = tk.Frame(inner_top, bg=BG_DARK)
        wrap.pack(fill="both", expand=True)
        canvas = tk.Canvas(wrap, bg=BG_DARK, highlightthickness=0, height=300)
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

        bar = tk.Frame(inner_top, bg=BG_CARD, pady=8)
        bar.pack(fill="x")
        RoundedButton(bar, text="Apply & Save Profile", width=165, height=32, radius=10, command=self.save_graphics_profile).pack(side="left", padx=(0, 8))
        RoundedButton(bar, text="Restore Defaults", bg_btn=BG_INPUT, bg_hover=BORDER, fg=TEXT_MAIN, width=135, height=32, radius=10, command=self.restore_gfx_defaults).pack(side="left")
        self.gfx_status = ttk.Label(bar, text="Steam: nvidia-run %command%", style="Muted.TLabel")
        self.gfx_status.pack(side="right")
        self.refresh_profile_list()

    def build_performance_page(self):
        p = self.pages["Performance"]
        card = self.make_card(p, "GPU Power Limit & Persistence Control", "Hardware wattage limit & persistence mode via nvidia-smi")
        card.pack(fill="x", pady=(0, 12))
        self.pl_val_lbl = tk.Label(card.inner, text="Target Power Limit: 250 W", bg=BG_CARD, fg=NV_GREEN, font=("Inter", 11, "bold"))
        self.pl_val_lbl.pack(anchor="w", pady=(4, 4))
        self.pl_slider = ttk.Scale(card.inner, from_=100, to=450, orient="horizontal", command=self.on_slider_move)
        self.pl_slider.set(250)
        self.pl_slider.pack(fill="x", pady=(0, 10))
        btn_row = tk.Frame(card.inner, bg=BG_CARD)
        btn_row.pack(anchor="w")
        RoundedButton(btn_row, text="Apply Power Limit", width=150, height=32, radius=10, command=self.apply_power_limit).pack(side="left", padx=(0, 8))
        RoundedButton(btn_row, text="Reset Power", bg_btn=BG_INPUT, bg_hover=BORDER, fg=TEXT_MAIN, width=115, height=32, radius=10, command=self.reset_power_limit).pack(side="left", padx=(0, 8))
        RoundedButton(btn_row, text="Enable Persistence Mode", bg_btn=BG_INPUT, bg_hover=BORDER, fg=TEXT_MAIN, width=185, height=32, radius=10, command=self.enable_persistence).pack(side="left")

        oc_card = self.make_card(p, "GPU Clock Offset Tuning (Wayland NVML)", "Graphics Core and Memory clock offsets (-300 to +1500 MHz)")
        oc_card.pack(fill="x", pady=(0, 12))
        self.core_off_lbl = tk.Label(oc_card.inner, text="Graphics Core Clock Offset: +0 MHz", bg=BG_CARD, fg=NV_GREEN, font=("Inter", 11, "bold"))
        self.core_off_lbl.pack(anchor="w", pady=(4, 2))
        self.core_slider = ttk.Scale(oc_card.inner, from_=-300, to=300, orient="horizontal", command=self.on_core_move)
        self.core_slider.set(0)
        self.core_slider.pack(fill="x", pady=(0, 8))
        self.mem_off_lbl = tk.Label(oc_card.inner, text="Memory Clock Offset: +0 MHz", bg=BG_CARD, fg=NV_GREEN, font=("Inter", 11, "bold"))
        self.mem_off_lbl.pack(anchor="w", pady=(2, 2))
        self.mem_slider = ttk.Scale(oc_card.inner, from_=-500, to=1500, orient="horizontal", command=self.on_mem_move)
        self.mem_slider.set(0)
        self.mem_slider.pack(fill="x", pady=(0, 10))
        oc_btns = tk.Frame(oc_card.inner, bg=BG_CARD)
        oc_btns.pack(anchor="w")
        RoundedButton(oc_btns, text="Apply Clock Offsets", width=155, height=32, radius=10, command=self.apply_clock_offsets).pack(side="left", padx=(0, 8))
        RoundedButton(oc_btns, text="Reset Clocks (0 MHz)", bg_btn=BG_INPUT, bg_hover=BORDER, fg=TEXT_MAIN, width=165, height=32, radius=10, command=self.reset_clock_offsets).pack(side="left")

        fan_card = self.make_card(p, "GPU Fan Control (Wayland NVML)", "Set manual fan speed (30%–100%) or restore automatic VBIOS fan curve")
        fan_card.pack(fill="x", pady=(0, 10))
        self.fan_val_lbl = tk.Label(fan_card.inner, text="Manual Fan Speed: 50 % (Auto Mode)", bg=BG_CARD, fg=NV_GREEN, font=("Inter", 11, "bold"))
        self.fan_val_lbl.pack(anchor="w", pady=(4, 2))
        self.fan_slider = ttk.Scale(fan_card.inner, from_=30, to=100, orient="horizontal", command=self.on_fan_move)
        self.fan_slider.set(50)
        self.fan_slider.pack(fill="x", pady=(0, 10))
        fan_btns = tk.Frame(fan_card.inner, bg=BG_CARD)
        fan_btns.pack(anchor="w")
        RoundedButton(fan_btns, text="Apply Manual Fan", width=145, height=32, radius=10, command=self.apply_fan_speed).pack(side="left", padx=(0, 8))
        RoundedButton(fan_btns, text="Auto Fan Curve (VBIOS)", bg_btn=BG_INPUT, bg_hover=BORDER, fg=TEXT_MAIN, width=175, height=32, radius=10, command=self.reset_fan_auto).pack(side="left")

        self.perf_status = ttk.Label(p, text="Status: Ready", style="Muted.TLabel")
        self.perf_status.pack(anchor="w", pady=(4, 0))

    def _exe_map_path(self):
        cfg_dir = os.path.expanduser("~/.config/nvidia-linux-app")
        os.makedirs(cfg_dir, exist_ok=True)
        return os.path.join(cfg_dir, "exe_map.json")

    def _load_exe_map(self):
        ep = self._exe_map_path()
        if os.path.exists(ep):
            try:
                return json.load(open(ep))
            except Exception:
                pass
        return {}

    def _sync_exe_ui(self):
        name = self.profile_var.get()
        if name == "Global":
            self.exe_entry.config(state="normal")
            self.exe_var.set("* (All Applications)")
            self.exe_entry.config(state="disabled")
        else:
            self.exe_entry.config(state="normal")
            emap = self._load_exe_map()
            default_exe = re.sub(r"[^a-zA-Z0-9._-]+", "", name.lower())
            self.exe_var.set(emap.get(name, default_exe))

    def watch_game_processes(self):
        active_game = None
        while True:
            try:
                if self.auto_detect_var.get():
                    emap = self._load_exe_map()
                    matched_prof = None
                    if emap:
                        ps = subprocess.run(["ps", "-eo", "comm,args"], capture_output=True, text=True)
                        proc_blob = ps.stdout.lower()
                        for prof_name, exe_pat in emap.items():
                            pat = exe_pat.strip().lower()
                            if pat and pat in proc_blob:
                                matched_prof = prof_name
                                break
                    if matched_prof != active_game:
                        active_game = matched_prof
                        target = active_game or "Global"
                        self.root.after(0, lambda t=target: self._activate_auto_profile(t))
            except Exception:
                pass
            time.sleep(2)

    def _activate_auto_profile(self, prof_name):
        _, pdir = self._profiles_path()
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", prof_name.strip().lower()).strip("-") or "global"
        src_env = os.path.join(pdir, f"{slug}.env")
        active_env = os.path.expanduser("~/.config/nvidia-linux-app/profile.env")
        if prof_name != "Global" and os.path.exists(src_env):
            shutil.copyfile(src_env, active_env)
            self.auto_status_lbl.config(text=f"Auto-Active: {prof_name}", foreground=NV_GREEN)
            subprocess.Popen(["notify-send", "-a", "NVIDIA App", "NVIDIA Profile Activated", f"Switched to {prof_name}"])
        else:
            global_env = os.path.join(pdir, "global.env")
            if os.path.exists(global_env):
                shutil.copyfile(global_env, active_env)
            self.auto_status_lbl.config(text="Watcher: Global Profile Active", foreground=TEXT_MUTED)

    def _profiles_path(self):
        cfg_dir = os.path.expanduser("~/.config/nvidia-linux-app/profiles")
        os.makedirs(cfg_dir, exist_ok=True)
        return os.path.join(os.path.dirname(cfg_dir), "profiles.json"), cfg_dir

    def _load_all_profiles(self):
        jpath, _ = self._profiles_path()
        if os.path.exists(jpath):
            try:
                return json.load(open(jpath))
            except Exception:
                pass
        return {"Global": {f: d for f, _, d in self.gfx_specs}}

    def refresh_profile_list(self):
        data = self._load_all_profiles()
        names = ["Global"] + sorted([k for k in data.keys() if k != "Global"])
        self.profile_cb.config(values=names)
        if self.profile_var.get() not in names:
            self.profile_var.set("Global")
        self.load_selected_profile()

    def load_selected_profile(self):
        name = self.profile_var.get()
        data = self._load_all_profiles()
        defaults = {f: d for f, _, d in self.gfx_specs}
        saved = data.get(name, defaults)
        for feat, _, default in self.gfx_specs:
            self.gfx_vars[feat].set(saved.get(feat, default))
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.strip().lower()).strip("-") or "global"
        cmd_hint = "nvidia-run %command%" if name == "Global" else f"nvidia-run --profile {slug} %command%"
        self.gfx_status.config(text=f"Steam Launch Option: {cmd_hint}", foreground=TEXT_MUTED)
        self._sync_exe_ui()

    def add_game_profile(self):
        name = simpledialog.askstring("New Game Profile", "Enter Game Name (e.g. Cyberpunk 2077, CS2):")
        if not name or not name.strip():
            return
        name = name.strip()
        data = self._load_all_profiles()
        if name not in data:
            data[name] = {k: v.get() for k, v in self.gfx_vars.items()}
            jpath, _ = self._profiles_path()
            json.dump(data, open(jpath, "w"), indent=2)
        self.profile_var.set(name)
        self.refresh_profile_list()
        self.save_graphics_profile()

    def delete_game_profile(self):
        name = self.profile_var.get()
        if name == "Global":
            messagebox.showinfo("NVIDIA App", "Global profile cannot be deleted. Use Restore Defaults instead.")
            return
        if messagebox.askyesno("Delete Profile", f"Delete game profile: {name}?"):
            data = self._load_all_profiles()
            data.pop(name, None)
            jpath, pdir = self._profiles_path()
            json.dump(data, open(jpath, "w"), indent=2)
            slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.lower()).strip("-")
            env_f = os.path.join(pdir, f"{slug}.env")
            if os.path.exists(env_f):
                os.remove(env_f)
            self.profile_var.set("Global")
            self.refresh_profile_list()

    def restore_gfx_defaults(self):
        for feat, opts, default in self.gfx_specs:
            self.gfx_vars[feat].set(default)
        self.gfx_status.config(text="Restored defaults (click Apply & Save Profile)", foreground=TEXT_MUTED)

    def save_graphics_profile(self):
        name = self.profile_var.get()
        if name != "Global":
            emap = self._load_exe_map()
            emap[name] = self.exe_var.get().strip()
            json.dump(emap, open(self._exe_map_path(), "w"), indent=2)
        g = {k: v.get() for k, v in self.gfx_vars.items()}
        jpath, pdir = self._profiles_path()
        data = self._load_all_profiles()
        data[name] = g
        json.dump(data, open(jpath, "w"), indent=2)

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
            f"# Profile: {name}",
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

        slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.strip().lower()).strip("-") or "global"
        target_env = os.path.join(pdir, f"{slug}.env")
        with open(target_env, "w") as f:
            f.write("\n".join(env_lines) + "\n")
        if name == "Global":
            with open(os.path.expanduser("~/.config/nvidia-linux-app/profile.env"), "w") as f:
                f.write("\n".join(env_lines) + "\n")

        bin_dir = os.path.expanduser("~/.local/bin")
        os.makedirs(bin_dir, exist_ok=True)
        run_path = os.path.join(bin_dir, "nvidia-run")
        script_lines = [
            "#!/usr/bin/env bash",
            "PROF=~/.config/nvidia-linux-app/profile.env",
            "if [[ \"$1\" == \"--profile\" && -n \"$2\" ]]; then",
            "  PROF=~/.config/nvidia-linux-app/profiles/$2.env",
            "  shift 2",
            "fi",
            "[[ -f \"$PROF\" ]] && source \"$PROF\"",
            "exec \"$@\""
        ]
        with open(run_path, "w") as f:
            f.write("\n".join(script_lines) + "\n")
        os.chmod(run_path, 0o755)
        hint = "nvidia-run %command%" if name == "Global" else f"nvidia-run --profile {slug} %command%"
        self.gfx_status.config(text=f"Saved [{name}]! Steam: {hint}", foreground=NV_GREEN)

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

    def on_core_move(self, val):
        mhz = int(round(float(val) / 5.0) * 5)
        sign = "+" if mhz >= 0 else ""
        self.core_off_lbl.config(text=f"Graphics Core Clock Offset: {sign}{mhz} MHz")

    def on_mem_move(self, val):
        mhz = int(round(float(val) / 10.0) * 10)
        sign = "+" if mhz >= 0 else ""
        self.mem_off_lbl.config(text=f"Memory Clock Offset: {sign}{mhz} MHz")

    def on_fan_move(self, val):
        pct = int(round(float(val)))
        self.fan_val_lbl.config(text=f"Manual Fan Speed: {pct} %")

    def apply_power_limit(self):
        w = str(int(float(self.pl_slider.get())))
        res = subprocess.run(["pkexec", "/usr/bin/nvidia-smi", "-pl", w], capture_output=True, text=True)
        if res.returncode == 0:
            self.perf_status.config(text=f"Applied {w}W power limit successfully.", foreground=NV_GREEN)
        else:
            self.perf_status.config(text=res.stderr.strip() or "Failed to set power limit.", foreground="#ff5c5c")

    def reset_power_limit(self):
        self.pl_slider.set(self.def_pl)
        self.apply_power_limit()

    def enable_persistence(self):
        res = subprocess.run(["pkexec", "/usr/bin/nvidia-smi", "-pm", "1"], capture_output=True, text=True)
        if res.returncode == 0:
            self.perf_status.config(text="Persistence mode enabled (-pm 1).", foreground=NV_GREEN)
        else:
            self.perf_status.config(text=res.stderr.strip() or "Failed to enable persistence mode.", foreground="#ff5c5c")

    def apply_clock_offsets(self):
        core_mhz = int(round(float(self.core_slider.get()) / 5.0) * 5)
        mem_mhz = int(round(float(self.mem_slider.get()) / 10.0) * 10)
        py_cmd = (
            "import ctypes; "
            "nv = ctypes.CDLL(\"libnvidia-ml.so.1\"); "
            "nv.nvmlInit_v2(); "
            "h = ctypes.c_void_p(); "
            "nv.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(h)); "
            f"r1 = nv.nvmlDeviceSetGpcClkVfOffset(h, {core_mhz}); "
            f"r2 = nv.nvmlDeviceSetMemClkVfOffset(h, {mem_mhz}); "
            "nv.nvmlShutdown(); "
            "exit(0 if (r1 == 0 and r2 == 0) else 1)"
        )
        res = subprocess.run(["pkexec", "/usr/bin/python3", "-c", py_cmd], capture_output=True, text=True)
        if res.returncode == 0:
            self.perf_status.config(text=f"Applied Core {core_mhz:+} MHz & Memory {mem_mhz:+} MHz via NVML.", foreground=NV_GREEN)
        else:
            self.perf_status.config(text=res.stderr.strip() or "Failed to apply NVML clock offset.", foreground="#ff5c5c")

    def reset_clock_offsets(self):
        self.core_slider.set(0)
        self.mem_slider.set(0)
        self.on_core_move(0)
        self.on_mem_move(0)
        self.apply_clock_offsets()

    def apply_fan_speed(self):
        pct = int(round(float(self.fan_slider.get())))
        py_cmd = (
            "import ctypes; "
            "nv = ctypes.CDLL(\"libnvidia-ml.so.1\"); "
            "nv.nvmlInit_v2(); "
            "h = ctypes.c_void_p(); "
            "cnt = ctypes.c_uint(); "
            "nv.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(h)); "
            "nv.nvmlDeviceGetNumFans(h, ctypes.byref(cnt)); "
            f"rcs = [nv.nvmlDeviceSetFanSpeed_v2(h, i, {pct}) for i in range(max(1, cnt.value))]; "
            "nv.nvmlShutdown(); "
            "exit(0 if all(r == 0 for r in rcs) else 1)"
        )
        res = subprocess.run(["pkexec", "/usr/bin/python3", "-c", py_cmd], capture_output=True, text=True)
        if res.returncode == 0:
            self.fan_val_lbl.config(text=f"Manual Fan Speed: {pct} % (Active)")
            self.perf_status.config(text=f"Set all GPU fans to {pct}% via NVML.", foreground=NV_GREEN)
        else:
            self.perf_status.config(text=res.stderr.strip() or "Failed to set manual fan speed.", foreground="#ff5c5c")

    def reset_fan_auto(self):
        py_cmd = (
            "import ctypes; "
            "nv = ctypes.CDLL(\"libnvidia-ml.so.1\"); "
            "nv.nvmlInit_v2(); "
            "h = ctypes.c_void_p(); "
            "cnt = ctypes.c_uint(); "
            "nv.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(h)); "
            "nv.nvmlDeviceGetNumFans(h, ctypes.byref(cnt)); "
            "rcs = [nv.nvmlDeviceSetDefaultFanSpeed_v2(h, i) for i in range(max(1, cnt.value))]; "
            "nv.nvmlShutdown(); "
            "exit(0 if all(r == 0 for r in rcs) else 1)"
        )
        res = subprocess.run(["pkexec", "/usr/bin/python3", "-c", py_cmd], capture_output=True, text=True)
        if res.returncode == 0:
            pct = int(round(float(self.fan_slider.get())))
            self.fan_val_lbl.config(text=f"Manual Fan Speed: {pct} % (Auto VBIOS Mode)")
            self.perf_status.config(text="Restored automatic VBIOS fan curve.", foreground=NV_GREEN)
        else:
            self.perf_status.config(text=res.stderr.strip() or "Failed to restore automatic fan mode.", foreground="#ff5c5c")

    def check_for_updates(self):
        self.upd_btn.set_state("Checking...", True)
        threading.Thread(target=self._run_update_check, daemon=True).start()

    def _run_update_check(self):
        cachy_url = "https://cachyos.org"
        cur_drv = "Unknown"
        q = subprocess.run(["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], capture_output=True, text=True)
        if q.returncode == 0 and q.stdout.strip():
            cur_drv = q.stdout.strip().splitlines()[0].strip()
        drv_msg = f"Installed NVIDIA Driver: {cur_drv}\nNo pending driver updates found in CachyOS repos."
        has_upd = False
        try:
            res = subprocess.run(["checkupdates"], capture_output=True, text=True, timeout=10)
            nv_lines = [l for l in res.stdout.splitlines() if "nvidia" in l.lower()]
            if nv_lines:
                has_upd = True
                drv_msg = f"Installed Driver: {cur_drv}\n\nUpdates available in CachyOS:\n" + "\n".join(nv_lines)
        except Exception:
            pass
        def _finish():
            self.upd_btn.set_state("Check for Updates", False)
            full_msg = f"{drv_msg}\n\nOpen CachyOS Official NVIDIA Packages page now?"
            title = "CachyOS NVIDIA Update Available" if has_upd else "CachyOS NVIDIA Driver Check"
            if messagebox.askyesno(title, full_msg):
                webbrowser.open(cachy_url)
        self.root.after(0, _finish)

    def _read_host_stats(self):
        try:
            load1 = os.getloadavg()[0]
            cores = os.cpu_count() or 1
            cpu_pct = min(100, int((load1 / cores) * 100))
            cpu_temp = "--"
            for hw in os.listdir("/sys/class/hwmon"):
                npath = f"/sys/class/hwmon/{hw}/name"
                if os.path.exists(npath) and open(npath).read().strip() in ("k10temp", "coretemp", "zenpower"):
                    tpath = f"/sys/class/hwmon/{hw}/temp1_input"
                    if os.path.exists(tpath):
                        cpu_temp = f"{int(open(tpath).read().strip()) / 1000:.1f}"
                        break
            mhz = "--"
            fpath = "/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq"
            if os.path.exists(fpath):
                mhz = str(int(int(open(fpath).read().strip()) / 1000))
            mem = {}
            for line in open("/proc/meminfo"):
                k, v = line.split(":")
                mem[k] = int(v.strip().split()[0])
            ram_tot = mem["MemTotal"] / (1024 * 1024)
            ram_used = (mem["MemTotal"] - mem["MemAvailable"]) / (1024 * 1024)
            st = os.statvfs("/")
            disk_free = (st.f_bavail * st.f_frsize) / (1024 ** 3)
            return cpu_pct, cpu_temp, mhz, ram_used, ram_tot, disk_free
        except Exception:
            return 0, "--", "--", 0.0, 0.0, 0.0

    def draw_graph(self):
        c = self.canvas
        c.delete("all")
        w = c.winfo_width() or 760
        h = c.winfo_height() or 200
        for y in range(0, h, 40):
            c.create_line(0, y, w, y, fill=BORDER)
        for hist, col in [(self.util_history, NV_GREEN), (self.temp_history, COL_TEMP)]:
            if len(hist) > 1:
                step = w / (len(hist) - 1)
                pts = []
                for i, val in enumerate(hist):
                    x = i * step
                    y = h - (min(max(val, 0), 100) / 100.0) * (h - 16) - 8
                    pts.extend([x, y])
                c.create_line(pts, fill=col, width=2, smooth=True)

    def poll_telemetry(self):
        q = "name,driver_version,pci.bus_id,temperature.gpu,utilization.gpu,power.draw,power.limit,memory.used,memory.total,clocks.current.graphics,clocks.current.memory,fan.speed,pstate"
        while True:
            res = subprocess.run(["nvidia-smi", f"--query-gpu={q}", "--format=csv,noheader,nounits"], capture_output=True, text=True)
            host = self._read_host_stats()
            if res.returncode == 0 and res.stdout.strip():
                parts = [x.strip() for x in res.stdout.strip().splitlines()[0].split(",")]
                if len(parts) >= 13:
                    gname, drv, bus, temp, util, pdraw, plim, mused, mtot, gclk, mclk, fan, pstate = parts[:13]
                    try:
                        self.temp_history.append(float(temp))
                        self.util_history.append(float(util))
                    except ValueError:
                        pass
                    self.root.after(0, lambda d=parts[:13], hs=host: self.update_ui(d, hs))
            time.sleep(1)

    def update_ui(self, d, hs):
        gname, drv, bus, temp, util, pdraw, plim, mused, mtot, gclk, mclk, fan, pstate = d
        cpu_pct, cpu_temp, mhz, ram_used, ram_tot, disk_free = hs
        self.metric_labels["temp"].config(text=f"{temp} °C")
        self.metric_labels["util"].config(text=f"{util} %")
        self.metric_labels["power"].config(text=f"{pdraw}/{plim} W")
        self.metric_labels["vram"].config(text=f"{mused}/{mtot} M")
        self.clocks_lbl.config(text=f"Graphics: {gclk} MHz  |  Memory: {mclk} MHz  |  Fan: {fan} %  |  P-State: {pstate}")
        self.cachy_bar_lbl.config(text=f"CPU   {cpu_pct}% ({cpu_temp}°C · {mhz}MHz)\nGPU   {util}% ({temp}°C · {pdraw}W)\nRAM   {ram_used:.1f} / {ram_tot:.1f} GB\nDISK  {disk_free:.1f} GB free")
        sess = os.environ.get("XDG_SESSION_TYPE", "wayland").upper()
        self.sys_summary_lbl.config(text=f"GPU: {gname}  (PCI Bus {bus})\nDriver Version: {drv}   |   Session: {sess}\nPower Draw: {pdraw} W / {plim} W   |   VRAM: {mused} MiB / {mtot} MiB   |   P-State: {pstate}")
        self.draw_graph()

if __name__ == "__main__":
    root = tk.Tk()
    app = NvidiaLinuxApp(root)
    root.mainloop()
