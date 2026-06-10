# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════╗
║          🎵  Neon Music Player               ║
║   Tkinter + Pygame-CE + Pillow               ║
╚══════════════════════════════════════════════╝
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import pygame
import os
import time
import math
import random

from PIL import Image, ImageDraw, ImageTk, ImageFilter, ImageFont

# ── pygame mixer init ─────────────────────────────────────────────────────────
pygame.mixer.init()

SUPPORTED_FORMATS = (".mp3", ".wav", ".ogg", ".flac", ".m4a")

# ── Palette ───────────────────────────────────────────────────────────────────
BG          = "#0f0f1a"
BG2         = "#16162a"
CARD        = "#1e1e35"
CARD2       = "#252540"
ACCENT      = "#7c3aed"
ACCENT2     = "#a855f7"
ACCENT3     = "#c084fc"
NEON_PINK   = "#ec4899"
NEON_CYAN   = "#06b6d4"
TEXT        = "#f1f5f9"
TEXT_DIM    = "#94a3b8"
TEXT_MUTED  = "#475569"
GREEN       = "#22c55e"
WARN        = "#f59e0b"

ART_SIZE    = 180   # album art canvas px
EQ_BARS     = 16    # equalizer bar count


# ── Helpers ───────────────────────────────────────────────────────────────────

def hex_to_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def lerp_color(c1, c2, t):
    r = int(c1[0] + (c2[0]-c1[0])*t)
    g = int(c1[1] + (c2[1]-c1[1])*t)
    b = int(c1[2] + (c2[2]-c1[2])*t)
    return (r, g, b)

def fmt_time(seconds: float) -> str:
    s = max(0, int(seconds))
    m, s = divmod(s, 60)
    return f"{m}:{s:02d}"


# ── Album-art generator ───────────────────────────────────────────────────────

def make_default_art(size=ART_SIZE, title="") -> Image.Image:
    """Generate a vibrant gradient disc art when no cover is embedded."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # gradient background circle
    for r in range(size//2, 0, -1):
        t = r / (size//2)
        c = lerp_color(hex_to_rgb(ACCENT2), hex_to_rgb(NEON_PINK), 1-t)
        draw.ellipse(
            [size//2 - r, size//2 - r, size//2 + r, size//2 + r],
            fill=(*c, 255)
        )

    # outer ring
    ring = 6
    draw.ellipse([ring, ring, size-ring, size-ring], outline=hex_to_rgb(ACCENT3)+(200,), width=3)

    # inner disc (vinyl look)
    inner = size // 3
    cx = cy = size // 2
    for r in range(inner, 8, -4):
        alpha = int(180 * (1 - r/inner))
        draw.ellipse([cx-r, cy-r, cx+r, cy+r], outline=(0,0,0, alpha), width=1)

    # center hole
    hole = 10
    draw.ellipse([cx-hole, cy-hole, cx+hole, cy+hole], fill=(15, 15, 26, 255))

    # soft glow
    img_blur = img.copy().filter(ImageFilter.GaussianBlur(8))
    img = Image.alpha_composite(img_blur, img)

    # music note
    note_size = size // 3
    note_img = Image.new("RGBA", (note_size, note_size), (0,0,0,0))
    nd = ImageDraw.Draw(note_img)
    ns = note_size
    # draw a simple ♪ shape using polygons
    nd.ellipse([ns//5, ns//2, ns//2, ns*3//4], fill=(255,255,255,200))
    nd.rectangle([ns//3, ns//6, ns//3+ns//12, ns*3//4], fill=(255,255,255,200))
    nd.ellipse([ns//2, ns//4, ns*4//5, ns//2], fill=(255,255,255,200))
    nd.rectangle([ns*2//3, ns//8, ns*2//3+ns//12, ns//2], fill=(255,255,255,200))
    note_img = note_img.filter(ImageFilter.GaussianBlur(1))
    paste_x = cx - note_size//2
    paste_y = cy - note_size//2
    img.paste(note_img, (paste_x, paste_y), note_img)

    return img.convert("RGB")


def make_album_art_from_tags(path: str, size=ART_SIZE):
    """Try to extract embedded cover art from audio tags."""
    try:
        from mutagen.id3 import ID3
        from mutagen.flac import FLAC
        from mutagen.mp4 import MP4
        import io

        ext = os.path.splitext(path)[1].lower()
        data = None

        if ext == ".mp3":
            tags = ID3(path)
            for tag in tags.values():
                if hasattr(tag, "data"):
                    data = tag.data
                    break
        elif ext == ".flac":
            audio = FLAC(path)
            if audio.pictures:
                data = audio.pictures[0].data
        elif ext in (".m4a", ".mp4"):
            tags = MP4(path)
            if "covr" in tags:
                data = bytes(tags["covr"][0])

        if data:
            img = Image.open(io.BytesIO(data)).convert("RGB")
            img = img.resize((size, size), Image.LANCZOS)
            # rounded corners
            mask = Image.new("L", (size, size), 0)
            md = ImageDraw.Draw(mask)
            md.rounded_rectangle([0,0,size,size], radius=20, fill=255)
            img.putalpha(mask)
            return img
    except Exception:
        pass
    return None


def make_rounded_art(img: Image.Image, size=ART_SIZE, radius=20) -> Image.Image:
    img = img.resize((size, size), Image.LANCZOS).convert("RGBA")
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0,0,size,size], radius=radius, fill=255)
    img.putalpha(mask)
    return img


# ── Animated equalizer canvas ─────────────────────────────────────────────────

class EqualizerCanvas(tk.Canvas):
    """Draws animated neon EQ bars that bounce when music plays."""

    def __init__(self, parent, **kw):
        super().__init__(parent, **kw)
        self._bars   = [0.0] * EQ_BARS
        self._target = [0.0] * EQ_BARS
        self._active = False
        self._animate()

    def set_active(self, active: bool):
        self._active = active
        if not active:
            self._target = [0.02] * EQ_BARS

    def _animate(self):
        if self._active:
            for i in range(EQ_BARS):
                if random.random() < 0.4:
                    self._target[i] = random.uniform(0.15, 1.0)
                self._bars[i] += (self._target[i] - self._bars[i]) * 0.25
                self._target[i] *= 0.88
        else:
            for i in range(EQ_BARS):
                self._bars[i] *= 0.85

        self._draw()
        self.after(60, self._animate)

    def _draw(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 2 or h < 2:
            return

        bar_w   = (w - EQ_BARS - 1) / EQ_BARS
        spacing = 1
        colors  = [ACCENT2, ACCENT3, NEON_PINK, ACCENT, NEON_CYAN]

        for i, val in enumerate(self._bars):
            x0 = i * (bar_w + spacing) + spacing
            bh = max(3, val * (h - 4))
            y0 = h - bh
            x1 = x0 + bar_w
            y1 = h

            # gradient: pick color based on height
            t = val
            idx1 = int(t * (len(colors)-1))
            idx2 = min(idx1+1, len(colors)-1)
            tf   = t * (len(colors)-1) - idx1
            c1 = hex_to_rgb(colors[idx1])
            c2 = hex_to_rgb(colors[idx2])
            c  = lerp_color(c1, c2, tf)
            col = f"#{c[0]:02x}{c[1]:02x}{c[2]:02x}"

            self.create_rectangle(x0, y0, x1, y1, fill=col, outline="", width=0)
            # top glow cap
            self.create_rectangle(x0, y0, x1, y0+3, fill="white", outline="", width=0)


# ── Round button helper ───────────────────────────────────────────────────────

class RoundButton(tk.Canvas):
    """A pill/circle button drawn on a canvas for a modern look."""

    def __init__(self, parent, text, command, size=48, bg_col=CARD2,
                 fg_col=TEXT, hover_col=ACCENT, font_size=16, **kw):
        super().__init__(parent, width=size, height=size,
                         bg=kw.pop("bg", BG), highlightthickness=0, **kw)
        self._text      = text
        self._command   = command
        self._size      = size
        self._bg        = bg_col
        self._fg        = fg_col
        self._hover     = hover_col
        self._font_size = font_size
        self._hovered   = False
        self._draw()
        self.bind("<Enter>",          self._on_enter)
        self.bind("<Leave>",          self._on_leave)
        self.bind("<Button-1>",       self._on_click)
        self.bind("<ButtonRelease-1>",self._on_release)

    def _draw(self, pressed=False):
        self.delete("all")
        s = self._size
        col = self._hover if self._hovered else self._bg
        if pressed:
            col = ACCENT
        r = s // 2
        self.create_oval(2, 2, s-2, s-2, fill=col, outline=ACCENT2 if self._hovered else TEXT_MUTED, width=1)
        self.create_text(r, r, text=self._text, fill=self._fg,
                         font=("Segoe UI Emoji", self._font_size))

    def _on_enter(self, _):
        self._hovered = True
        self._draw()
        self.configure(cursor="hand2")

    def _on_leave(self, _):
        self._hovered = False
        self._draw()

    def _on_click(self, _):
        self._draw(pressed=True)

    def _on_release(self, _):
        self._draw()
        if self._command:
            self._command()

    def update_text(self, text):
        self._text = text
        self._draw()


# ── Main application ──────────────────────────────────────────────────────────

class MusicPlayer:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Neon Music Player")
        self.root.geometry("820x680")
        self.root.minsize(700, 600)
        self.root.configure(bg=BG)
        self.root.resizable(True, True)

        # state
        self.playlist:          list[str] = []
        self.current_index:     int       = -1
        self.is_playing:        bool      = False
        self.is_paused:         bool      = False
        self.song_length:       float     = 0.0
        self._play_start_time:  float     = 0.0
        self._seek_offset:      float     = 0.0
        self.seek_var           = tk.DoubleVar()
        self.volume_var         = tk.DoubleVar(value=70)
        self._default_art_img:  ImageTk.PhotoImage | None = None
        self._current_art_img:  ImageTk.PhotoImage | None = None

        self._build_ui()
        self._set_volume(70)
        self._show_default_art()
        self._poll_progress()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        style = ttk.Style()
        style.theme_use("clam")

        # ── Header bar ──────────────────────────────────────────────────────
        header = tk.Frame(self.root, bg=BG2, height=52)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(header, text="🎵", bg=BG2, fg=ACCENT2,
                 font=("Segoe UI Emoji", 22)).pack(side="left", padx=16)
        tk.Label(header, text="NEON", bg=BG2, fg=ACCENT2,
                 font=("Helvetica", 18, "bold")).pack(side="left")
        tk.Label(header, text=" MUSIC PLAYER", bg=BG2, fg=TEXT_DIM,
                 font=("Helvetica", 13)).pack(side="left")

        # track count badge
        self.track_count_var = tk.StringVar(value="0 tracks")
        tk.Label(header, textvariable=self.track_count_var,
                 bg=ACCENT, fg="white",
                 font=("Helvetica", 9, "bold"), padx=8, pady=2).pack(side="right", padx=16, pady=14)

        # ── Main content: left panel + right panel ──────────────────────────
        content = tk.Frame(self.root, bg=BG)
        content.pack(fill="both", expand=True, padx=0, pady=0)

        # LEFT: album art + controls
        left = tk.Frame(content, bg=BG, width=280)
        left.pack(side="left", fill="y", padx=0)
        left.pack_propagate(False)

        self._build_left_panel(left)

        # separator
        tk.Frame(content, bg=CARD2, width=1).pack(side="left", fill="y")

        # RIGHT: playlist
        right = tk.Frame(content, bg=BG)
        right.pack(side="left", fill="both", expand=True)

        self._build_right_panel(right)

        # ── Status bar ──────────────────────────────────────────────────────
        status_bar = tk.Frame(self.root, bg=BG2, height=28)
        status_bar.pack(fill="x", side="bottom")
        status_bar.pack_propagate(False)

        self.status_var = tk.StringVar(value="Ready — Add some music to get started")
        tk.Label(status_bar, textvariable=self.status_var,
                 bg=BG2, fg=TEXT_MUTED,
                 font=("Helvetica", 9), anchor="w", padx=12).pack(fill="both", expand=True)

    def _build_left_panel(self, parent):
        # ── Album art ───────────────────────────────────────────────────────
        art_frame = tk.Frame(parent, bg=BG, pady=18)
        art_frame.pack(fill="x")

        art_outer = tk.Frame(art_frame, bg=ACCENT, padx=3, pady=3)
        art_outer.pack()
        art_inner = tk.Frame(art_outer, bg=BG)
        art_inner.pack()

        self.art_canvas = tk.Canvas(art_inner, width=ART_SIZE, height=ART_SIZE,
                                    bg=CARD, highlightthickness=0)
        self.art_canvas.pack()

        # ── Song info ────────────────────────────────────────────────────────
        info_frame = tk.Frame(parent, bg=BG, pady=4)
        info_frame.pack(fill="x", padx=16)

        self.song_title_var = tk.StringVar(value="No track selected")
        tk.Label(info_frame, textvariable=self.song_title_var,
                 bg=BG, fg=TEXT,
                 font=("Helvetica", 12, "bold"),
                 wraplength=240, justify="center", anchor="center").pack(fill="x")

        self.file_var = tk.StringVar(value="")
        tk.Label(info_frame, textvariable=self.file_var,
                 bg=BG, fg=TEXT_DIM,
                 font=("Helvetica", 8),
                 wraplength=240, justify="center").pack(fill="x")

        # ── Equalizer ───────────────────────────────────────────────────────
        eq_frame = tk.Frame(parent, bg=BG, pady=4)
        eq_frame.pack(fill="x", padx=20)

        self.eq = EqualizerCanvas(eq_frame, height=36, bg=BG, highlightthickness=0)
        self.eq.pack(fill="x")

        # ── Progress bar ────────────────────────────────────────────────────
        prog_frame = tk.Frame(parent, bg=BG, pady=4)
        prog_frame.pack(fill="x", padx=16)

        time_row = tk.Frame(prog_frame, bg=BG)
        time_row.pack(fill="x")
        self.elapsed_var = tk.StringVar(value="0:00")
        self.remain_var  = tk.StringVar(value="0:00")
        tk.Label(time_row, textvariable=self.elapsed_var,
                 bg=BG, fg=ACCENT3, font=("Helvetica", 9, "bold")).pack(side="left")
        tk.Label(time_row, textvariable=self.remain_var,
                 bg=BG, fg=TEXT_DIM, font=("Helvetica", 9)).pack(side="right")

        style = ttk.Style()
        style.configure("Seek.Horizontal.TScale",
                         background=BG, troughcolor=CARD2,
                         sliderrelief="flat", sliderlength=14,
                         troughrelief="flat")
        style.map("Seek.Horizontal.TScale",
                  background=[("active", BG)],
                  troughcolor=[("active", CARD2)])

        self.seek_slider = ttk.Scale(prog_frame, from_=0, to=100,
                                     orient="horizontal",
                                     variable=self.seek_var,
                                     style="Seek.Horizontal.TScale",
                                     command=self._on_seek_move)
        self.seek_slider.pack(fill="x", pady=(2, 0))
        self.seek_slider.bind("<ButtonRelease-1>", self._on_seek_release)

        # ── Control buttons ──────────────────────────────────────────────────
        ctrl_frame = tk.Frame(parent, bg=BG, pady=10)
        ctrl_frame.pack()

        self.btn_prev = RoundButton(ctrl_frame, "⏮", self.prev_track, size=44, bg=BG)
        self.btn_prev.pack(side="left", padx=4)

        self.btn_play = RoundButton(ctrl_frame, "▶", self.play_pause, size=56,
                                    bg_col=ACCENT, hover_col=ACCENT2, font_size=20, bg=BG)
        self.btn_play.pack(side="left", padx=4)

        self.btn_stop = RoundButton(ctrl_frame, "⏹", self.stop, size=44, bg=BG)
        self.btn_stop.pack(side="left", padx=4)

        self.btn_next = RoundButton(ctrl_frame, "⏭", self.next_track, size=44, bg=BG)
        self.btn_next.pack(side="left", padx=4)

        # ── Volume ───────────────────────────────────────────────────────────
        vol_frame = tk.Frame(parent, bg=BG, pady=4)
        vol_frame.pack(fill="x", padx=16)

        vol_row = tk.Frame(vol_frame, bg=BG)
        vol_row.pack(fill="x")
        tk.Label(vol_row, text="🔈", bg=BG, fg=TEXT_DIM,
                 font=("Segoe UI Emoji", 10)).pack(side="left")

        style.configure("Vol.Horizontal.TScale",
                         background=BG, troughcolor=CARD2,
                         sliderrelief="flat", sliderlength=12)
        vol_slider = ttk.Scale(vol_row, from_=0, to=100, orient="horizontal",
                                variable=self.volume_var,
                                style="Vol.Horizontal.TScale",
                                command=lambda v: self._set_volume(float(v)))
        vol_slider.pack(side="left", fill="x", expand=True, padx=6)

        tk.Label(vol_row, text="🔊", bg=BG, fg=TEXT_DIM,
                 font=("Segoe UI Emoji", 10)).pack(side="left")

        self.vol_label = tk.Label(vol_frame, text="70%", bg=BG, fg=ACCENT3,
                                  font=("Helvetica", 9, "bold"))
        self.vol_label.pack()

    def _build_right_panel(self, parent):
        # toolbar
        toolbar = tk.Frame(parent, bg=BG2, pady=8)
        toolbar.pack(fill="x")

        tk.Label(toolbar, text="PLAYLIST", bg=BG2, fg=ACCENT2,
                 font=("Helvetica", 10, "bold"), padx=12).pack(side="left")

        btn_style = dict(relief="flat", cursor="hand2",
                         font=("Helvetica", 9, "bold"), padx=10, pady=4, bd=0)

        def make_btn(parent, text, cmd, bg=ACCENT, fg="white", hover=ACCENT2):
            b = tk.Button(parent, text=text, command=cmd,
                          bg=bg, fg=fg, activebackground=hover,
                          activeforeground="white", **btn_style)
            b.pack(side="left", padx=3, pady=0)
            return b

        make_btn(toolbar, "+ Files",  self.add_files)
        make_btn(toolbar, "+ Folder", self.add_folder)
        make_btn(toolbar, "✕ Remove", self.remove_selected, bg=CARD2, fg=TEXT_DIM, hover=NEON_PINK)
        make_btn(toolbar, "🗑 Clear",  self.clear_playlist,  bg=CARD2, fg=TEXT_DIM, hover=WARN)

        # search bar
        search_frame = tk.Frame(parent, bg=BG, pady=6)
        search_frame.pack(fill="x", padx=12)

        tk.Label(search_frame, text="🔍", bg=BG, fg=TEXT_DIM,
                 font=("Segoe UI Emoji", 10)).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", self._filter_playlist)
        search_entry = tk.Entry(search_frame, textvariable=self.search_var,
                                bg=CARD, fg=TEXT, insertbackground=TEXT,
                                relief="flat", font=("Helvetica", 10),
                                bd=0)
        search_entry.pack(side="left", fill="x", expand=True, padx=6, ipady=4)

        # playlist listbox
        pl_frame = tk.Frame(parent, bg=BG)
        pl_frame.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        scrollbar = tk.Scrollbar(pl_frame, bg=CARD2, troughcolor=BG,
                                 activebackground=ACCENT, relief="flat", width=8)
        scrollbar.pack(side="right", fill="y")

        self.playlist_box = tk.Listbox(
            pl_frame,
            bg=CARD, fg=TEXT,
            selectbackground=ACCENT, selectforeground="white",
            font=("Helvetica", 10),
            relief="flat", bd=0,
            activestyle="none",
            yscrollcommand=scrollbar.set,
            cursor="hand2",
            selectmode="single"
        )
        self.playlist_box.pack(fill="both", expand=True)
        scrollbar.config(command=self.playlist_box.yview)
        self.playlist_box.bind("<Double-Button-1>", self._on_double_click)
        self.playlist_box.bind("<Return>",           self._on_double_click)

    # ── Album art rendering ───────────────────────────────────────────────────

    def _show_default_art(self):
        img = make_default_art(ART_SIZE)
        img = make_rounded_art(img, ART_SIZE, radius=20)
        self._default_art_img = ImageTk.PhotoImage(img)
        self.art_canvas.create_image(0, 0, anchor="nw", image=self._default_art_img)

    def _show_art_for(self, path: str):
        art = make_album_art_from_tags(path, ART_SIZE)
        if art is None:
            title = os.path.splitext(os.path.basename(path))[0]
            art = make_default_art(ART_SIZE, title)
        art = make_rounded_art(art, ART_SIZE, radius=20)
        self._current_art_img = ImageTk.PhotoImage(art)
        self.art_canvas.delete("all")
        self.art_canvas.create_image(0, 0, anchor="nw", image=self._current_art_img)

    # ── Playback ──────────────────────────────────────────────────────────────

    def play_pause(self):
        if not self.playlist:
            messagebox.showinfo("No tracks", "Add some music files first.")
            return

        if self.is_playing and not self.is_paused:
            self._seek_offset += time.time() - self._play_start_time
            pygame.mixer.music.pause()
            self.is_paused = True
            self.btn_play.update_text("▶")
            self.eq.set_active(False)
            self.status_var.set("⏸  Paused")
        elif self.is_paused:
            pygame.mixer.music.unpause()
            self.is_paused = False
            self._play_start_time = time.time()
            self.btn_play.update_text("⏸")
            self.eq.set_active(True)
            self.status_var.set(f"▶  Playing: {os.path.basename(self.playlist[self.current_index])}")
        else:
            if self.current_index == -1:
                self.current_index = 0
            self._load_and_play(self.current_index)

    def _load_and_play(self, index: int):
        if index < 0 or index >= len(self.playlist):
            return
        path = self.playlist[index]
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
        except Exception as exc:
            messagebox.showerror("Playback Error", str(exc))
            return

        self.current_index    = index
        self.is_playing       = True
        self.is_paused        = False
        self._play_start_time = time.time()
        self._seek_offset     = 0.0

        # track length via mutagen
        try:
            from mutagen import File as MuFile
            audio = MuFile(path)
            self.song_length = audio.info.length if audio else 0
        except Exception:
            self.song_length = 0

        name  = os.path.basename(path)
        title = os.path.splitext(name)[0]
        self.song_title_var.set(title)
        self.file_var.set(name)
        self.btn_play.update_text("⏸")
        self.eq.set_active(True)
        self.status_var.set(f"▶  Playing: {name}")
        self._highlight_current()
        self._show_art_for(path)

        self.seek_var.set(0)
        self.elapsed_var.set("0:00")
        self.remain_var.set(fmt_time(self.song_length) if self.song_length else "--:--")

    def stop(self):
        pygame.mixer.music.stop()
        self.is_playing = False
        self.is_paused  = False
        self.btn_play.update_text("▶")
        self.eq.set_active(False)
        self.seek_var.set(0)
        self.elapsed_var.set("0:00")
        self.status_var.set("⏹  Stopped")

    def next_track(self):
        if not self.playlist:
            return
        self._load_and_play((self.current_index + 1) % len(self.playlist))

    def prev_track(self):
        if not self.playlist:
            return
        self._load_and_play((self.current_index - 1) % len(self.playlist))

    # ── Volume ────────────────────────────────────────────────────────────────

    def _set_volume(self, value: float):
        pygame.mixer.music.set_volume(float(value) / 100.0)
        self.vol_label.configure(text=f"{int(float(value))}%")

    # ── Seek ──────────────────────────────────────────────────────────────────

    def _on_seek_move(self, value):
        if self.song_length > 0:
            pos = float(value) / 100.0 * self.song_length
            self.elapsed_var.set(fmt_time(pos))

    def _on_seek_release(self, event):
        if self.song_length > 0 and self.is_playing:
            pos = self.seek_var.get() / 100.0 * self.song_length
            pygame.mixer.music.play(start=pos)
            self._seek_offset     = pos
            self._play_start_time = time.time()
            if self.is_paused:
                pygame.mixer.music.pause()

    # ── Progress poll ─────────────────────────────────────────────────────────

    def _poll_progress(self):
        if self.is_playing and not self.is_paused:
            elapsed = self._seek_offset + (time.time() - self._play_start_time)
            if self.song_length > 0:
                pct = min(elapsed / self.song_length * 100, 100)
                self.seek_var.set(pct)
                self.elapsed_var.set(fmt_time(elapsed))
                self.remain_var.set(fmt_time(max(self.song_length - elapsed, 0)))
            if not pygame.mixer.music.get_busy():
                self.next_track()
        self.root.after(500, self._poll_progress)

    # ── Playlist ──────────────────────────────────────────────────────────────

    def add_files(self):
        files = filedialog.askopenfilenames(
            title="Select Audio Files",
            filetypes=[("Audio Files", "*.mp3 *.wav *.ogg *.flac *.m4a"),
                       ("All Files", "*.*")]
        )
        for f in files:
            self._add_to_playlist(f)
        self._update_track_count()

    def add_folder(self):
        folder = filedialog.askdirectory(title="Select Music Folder")
        if not folder:
            return
        added = 0
        for root_dir, _, files in os.walk(folder):
            for fname in sorted(files):
                if fname.lower().endswith(SUPPORTED_FORMATS):
                    self._add_to_playlist(os.path.join(root_dir, fname))
                    added += 1
        self.status_var.set(f"Added {added} file(s) — {len(self.playlist)} total")
        self._update_track_count()

    def _add_to_playlist(self, path: str):
        if path not in self.playlist:
            self.playlist.append(path)
            idx  = len(self.playlist)
            name = os.path.splitext(os.path.basename(path))[0]
            self.playlist_box.insert("end", f"  {idx:02d}.  {name}")
            # alternate row colours
            row_bg = CARD if len(self.playlist) % 2 == 0 else CARD2
            self.playlist_box.itemconfigure("end", background=row_bg)

    def remove_selected(self):
        sel = self.playlist_box.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx == self.current_index:
            self.stop()
            self.current_index = -1
        elif idx < self.current_index:
            self.current_index -= 1
        self.playlist.pop(idx)
        self.playlist_box.delete(idx)
        self._update_track_count()

    def clear_playlist(self):
        if messagebox.askyesno("Clear Playlist", "Remove all tracks?"):
            self.stop()
            self.playlist.clear()
            self.playlist_box.delete(0, "end")
            self.current_index = -1
            self.song_title_var.set("No track selected")
            self.file_var.set("")
            self._show_default_art()
            self.status_var.set("Playlist cleared")
            self._update_track_count()

    def _update_track_count(self):
        n = len(self.playlist)
        self.track_count_var.set(f"{n} track{'s' if n != 1 else ''}")
        self.status_var.set(f"{n} track(s) in playlist")

    def _highlight_current(self):
        self.playlist_box.selection_clear(0, "end")
        if 0 <= self.current_index < self.playlist_box.size():
            self.playlist_box.selection_set(self.current_index)
            self.playlist_box.see(self.current_index)

    def _on_double_click(self, event):
        sel = self.playlist_box.curselection()
        if sel:
            self._load_and_play(sel[0])

    def _filter_playlist(self, *_):
        query = self.search_var.get().lower()
        self.playlist_box.delete(0, "end")
        for i, path in enumerate(self.playlist):
            name = os.path.splitext(os.path.basename(path))[0]
            if query in name.lower():
                self.playlist_box.insert("end", f"  {i+1:02d}.  {name}")
                row_bg = CARD if (self.playlist_box.size()) % 2 == 0 else CARD2
                self.playlist_box.itemconfigure("end", background=row_bg)
                if i == self.current_index:
                    self.playlist_box.selection_set("end")


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    root = tk.Tk()
    # try to set a nice window icon using Pillow
    try:
        icon = make_default_art(64)
        icon_tk = ImageTk.PhotoImage(icon)
        root.iconphoto(True, icon_tk)
    except Exception:
        pass

    MusicPlayer(root)
    root.mainloop()
    pygame.mixer.quit()


if __name__ == "__main__":
    main()
