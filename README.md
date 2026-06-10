# 🎵 Music Player

A Python-based music player built with **Tkinter** and **Pygame**, featuring a dark-themed GUI, playlist management, and full playback controls.

## Features

- 🎧 Play MP3, WAV, OGG, FLAC, M4A files
- 📂 Add individual files or entire folders to the playlist
- ⏯ Play / Pause / Stop / Previous / Next controls
- 🔊 Volume slider (0–100%)
- ⏩ Seek bar with elapsed & remaining time display
- 🎨 Dark purple-themed GUI
- 🔁 Auto-advance to next track when a song ends
- ✕ Remove individual tracks or clear the entire playlist

## Requirements

- Python 3.8+
- pygame
- mutagen (optional — enables accurate track duration)

## Installation

```bash
pip install -r requirements.txt
```

## Run

```bash
python music_player.py
```

## Usage

| Action | How |
|---|---|
| Add files | Click **+ Add Files** and select audio files |
| Add folder | Click **+ Add Folder** to load all audio from a directory |
| Play / Pause | Click ▶ / ⏸ or double-click a track in the playlist |
| Seek | Drag the progress bar |
| Volume | Drag the 🔊 slider |
| Remove track | Select a track → click **✕ Remove** |
| Clear all | Click **🗑 Clear All** |
