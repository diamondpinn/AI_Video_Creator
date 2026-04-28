import os
import subprocess
import requests
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import re
from datetime import timedelta, datetime
import urllib.parse
from PIL import Image, ImageDraw, ImageFont

# ==================== CONFIG ====================
PIPER_PATH = r"C:\Users\Admin\Desktop\piper\piper\bin\piper.exe"
PIPER_VOICE_PATH = r"C:\Users\Admin\Desktop\piper\piper\bin\en_GB-alan-medium.onnx"
FFMPEG_PATH = "ffmpeg"
FFPROBE_PATH = "ffprobe"
OUTPUT_DIR = "ProfessionalVideos"
YOUTUBE_MUSIC_DIR = r"C:\Youtube music library"
MIN_IMAGES = 80            # Minimum images → ~3 sec per image → 7‑9 min video
# =================================================

class FacelessVideoCreator:
    """Main GUI + pipeline for creating a faceless YouTube video from a
    manually‑written script."""
    def __init__(self, root):
        self.root = root
        self.root.title("Faceless YouTube Video Builder")
        self.root.geometry("1200x850")
        self.root.configure(bg="#2c3e50")
        self._setup_styles()
        self._build_ui()
        self._find_background_music()

    # -------------------------------------------------------------------------
    # UI SETUP
    # -------------------------------------------------------------------------
    def _setup_styles(self):
        style = ttk.Style()
        style.configure("Dark.TFrame", background="#2c3e50")
        style.configure("Light.TLabel", background="#2c3e50", foreground="#ecf0f1")
        style.configure("Header.TLabel", background="#2c3e50",
                        foreground="#3498db", font=("Arial", 16, "bold"))
        style.configure("Accent.TButton", background="#3498db",
                        foreground="white", font=("Arial", 10, "bold"))
        style.configure("Large.TButton", background="#e74c3c",
                        foreground="white", font=("Arial", 12, "bold"))
        style.configure("Horizontal.TProgressbar", background="#3498db")

    def _build_ui(self):
        main = ttk.Frame(self.root, padding="20", style="Dark.TFrame")
        main.grid(row=0, column=0, sticky="nsew")

        # Header
        ttk.Label(main, text="Faceless YouTube Video Builder",
                  font=("Arial", 16, "bold"), style="Header.TLabel")\
            .grid(row=0, column=0, columnspan=2, pady=(0, 15))

        # Script input
        script_frame = ttk.Frame(main, style="Dark.TFrame")
        script_frame.grid(row=1, column=0, columnspan=2,
                         sticky="ew", pady=(0, 10))
        ttk.Label(script_frame, text="Paste Your Script:",
                  style="Light.TLabel").pack(anchor="w")
        self.script_box = scrolledtext.ScrolledText(
            script_frame, height=16, width=95,
            font=("Consolas", 9), bg="#34495e", fg="#ecf0f1",
            insertbackground="white")
        self.script_box.pack(fill="both", expand=True, pady=(0, 5))
        ttk.Button(script_frame, text="Load Example Script",
                   command=self._load_example_script,
                   style="Accent.TButton").pack(anchor="w")

        # Settings
        settings = ttk.Frame(main, style="Dark.TFrame")
        settings.grid(row=2, column=0, columnspan=2,
                     sticky="ew", pady=10)

        ttk.Label(settings, text="Visual Style:", style="Light.TLabel")\
            .grid(row=0, column=0, sticky="w", pady=5)
        self.style_var = tk.StringVar(
            value="corporate, professional, modern office, 4k, cinematic lighting")
        ttk.Entry(settings, textvariable=self.style_var, width=60)\
            .grid(row=0, column=1, sticky="ew", pady=5, padx=10)

        ttk.Label(settings, text="Presenter (for image prompts):",
                  style="Light.TLabel")\
            .grid(row=1, column=0, sticky="w", pady=5)
        self.char_var = tk.StringVar(
            value="professional business executive, 40s, confident, modern office")
        ttk.Entry(settings, textvariable=self.char_var, width=60)\
            .grid(row=1, column=1, sticky="ew", pady=5, padx=10)

        ttk.Label(settings, text="Background Music:", style="Light.TLabel")\
            .grid(row=2, column=0, sticky="w", pady=5)
        self.music_var = tk.StringVar()
        music_box = ttk.Frame(settings, style="Dark.TFrame")
        music_box.grid(row=2, column=1, sticky="ew", pady=5, padx=10)
        ttk.Entry(music_box, textvariable=self.music_var, width=45)\
            .pack(side="left", fill="x", expand=True)
        ttk.Button(music_box, text="Browse",
                   command=self._browse_music, style="Accent.TButton")\
            .pack(side="right", padx=(10, 0))

        # Generate button
        self.run_btn = ttk.Button(main, text="🚀 CREATE VIDEO FROM SCRIPT",
                                  command=self.run_pipeline,
                                  style="Large.TButton")
        self.run_btn.grid(row=3, column=0, columnspan=2, pady=20)

        # Progress & status
        prog = ttk.Frame(main, style="Dark.TFrame")
        prog.grid(row=4, column=0, columnspan=2,
                 sticky="ew", pady=(0, 10))
        self.progress = ttk.Progressbar(prog, mode="determinate",
                                         style="Horizontal.TProgressbar")
        self.progress.pack(fill="x", pady=(0, 5))
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(prog, textvariable=self.status_var,
                  style="Light.TLabel").pack(anchor="w")

        # Log area
        log_frame = ttk.Frame(main, style="Dark.TFrame")
        log_frame.grid(row=5, column=0, columnspan=2,
                       sticky="nsew", pady=(0, 10))
        ttk.Label(log_frame, text="Production Log:",
                  style="Light.TLabel").pack(anchor="w")
        self.log_box = scrolledtext.ScrolledText(
            log_frame, height=15, width=95,
            font=("Consolas", 9), bg="#34495e", fg="#ecf0f1",
            insertbackground="white")
        self.log_box.pack(fill="both", expand=True)

        # Grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main.columnconfigure(1, weight=1)
        main.rowconfigure(5, weight=1)

    # -------------------------------------------------------------------------
    # LOGGING & PROGRESS HELPERS
    # -------------------------------------------------------------------------
    def _log(self, msg):
        t = datetime.now().strftime("%H:%M:%S")
        self.log_box.insert(tk.END, f"[{t}] {msg}\n")
        self.log_box.see(tk.END)
        self.root.update_idletasks()

    def _progress(self, pct, txt=None):
        self.progress['value'] = pct
        if txt:
            self.status_var.set(txt)
        self.root.update_idletasks()

    # -------------------------------------------------------------------------
    # MUSIC FINDING / BROWSING
    # -------------------------------------------------------------------------
    def _find_background_music(self):
        try:
            mdir = Path(YOUTUBE_MUSIC_DIR)
            if mdir.exists():
                files = list(mdir.glob("*.mp3")) + list(mdir.glob("*.wav"))
                if files:
                    self.music_var.set(str(files[0]))
                    self._log(f"🎵 Found background music: {files[0].name}")
                else:
                    self._log("⚠️ No music files found in music library.")
            else:
                self._log("⚠️ Music library folder not found.")
        except Exception as e:
            self._log(f"⚠️ Music search error: {e}")

    def _browse_music(self):
        fp = filedialog.askopenfilename(
            title="Select Background Music",
            filetypes=[("Audio", "*.mp3 *.wav *.ogg"), ("All", "*.*")])
        if fp:
            self.music_var.set(fp)
            self._log(f"🎵 Selected music: {Path(fp).name}")

    # -------------------------------------------------------------------------
    # EXAMPLE SCRIPT LOADER
    # -------------------------------------------------------------------------
    def _load_example_script(self):
        example = """[SCENE: Modern office, sleek glass walls, a laptop open with a spreadsheet.]
Welcome back, productivity junkies! Today we’re tearing apart the myth that *more* apps equal *more* work. Spoiler: they don’t.

[SCENE: Close‑up of a phone buzzing with 12 notifications.]
Did you know the average person checks their phone **150 times** a day? That’s roughly **once every 6 seconds**. No wonder you can’t finish a single report.

[SCENE: Cartoon brain with a “SNOOZE” button flashing.]
Let’s talk about the *Snooze Button*. It promises “just five more minutes” of bliss, then hands you a cold slice of regret at 9 am.

[SCENE: Split screen – left: chaotic desktop, right: clean notebook.]
Research shows a **single‑task workflow** boosts output by **40 %**. Turns out, writing a to‑do list on paper isn’t a relic – it’s a weapon.

[SCENE: Person in a coffee shop, headphones on, deep focus.]
Enter the *Flow State*. One hour in flow = four hours of average work. It’s like finding the cheat code for adulthood.

[SCENE: Call‑to‑action with bold text “TRY ONE WEEK OFFLINE”.]
Here’s your challenge: ditch every productivity app for **ONE WEEK**. Use a paper notebook. Record your output. Comment below with your results, and I’ll feature the most shocking transformation in the next video.

[SCENE: End screen – Subscribe button, bell icon, social links.]
If you liked this sarcastic reality‑check, smash that **Subscribe** button, ring the bell, and share the video with that friend who lives in 27 tabs. See you next time!"""
        self.script_box.delete("1.0", tk.END)
        self.script_box.insert(tk.END, example)

    # -------------------------------------------------------------------------
    # CORE PIPELINE
    # -------------------------------------------------------------------------
    def run_pipeline(self):
        """Main entry point – everything runs from the pasted script."""
        self.run_btn.config(state="disabled")
        self._progress(0, "Initializing…")
        try:
            # -------------------------------------------------------------
            # 1️⃣ Load & validate script
            # -------------------------------------------------------------
            raw_script = self.script_box.get("1.0", tk.END).strip()
            if not raw_script:
                messagebox.showerror("Error", "Paste a script first.")
                return

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            out_dir = Path(OUTPUT_DIR) / f"video_{timestamp}"
            out_dir.mkdir(parents=True, exist_ok=True)
            assets = out_dir / "assets"
            assets.mkdir(exist_ok=True)

            # Save raw script for debugging
            (assets / "script.txt").write_text(raw_script, encoding="utf-8")
            self._log(f"📝 Script loaded – {len(raw_script.split())} words")

            # -------------------------------------------------------------
            # 2️⃣ Parse script → scenes (with automatic sub‑splitting)
            # -------------------------------------------------------------
            self._update_step(1, "Parsing script…")
            scenes = self._parse_and_expand_scenes(raw_script)
            self._log(f"✅ Parsed into {len(scenes)} scenes "
                      f"(≥ {MIN_IMAGES} images ensured)")

            # -------------------------------------------------------------
            # 3️⃣ Thumbnail (static, not counting toward image total)
            # -------------------------------------------------------------
            self._update_step(2, "Generating thumbnail…")
            thumb_path = self._generate_thumbnail("Faceless Video", assets)
            self._log(f"✅ Thumbnail saved → {thumb_path.name}")

            # -------------------------------------------------------------
            # 4️⃣ TTS audio for each scene
            # -------------------------------------------------------------
            self._update_step(3, "Generating voice‑over…")
            audio_files, audio_durations = self._generate_audio(scenes, assets)
            total_audio = sum(audio_durations)
            self._log(f"✅ Voice‑over ready – total "
                      f"{timedelta(seconds=int(total_audio))}")

            # -------------------------------------------------------------
            # 5️⃣ Images (one per scene → ≥80 images)
            # -------------------------------------------------------------
            self._update_step(4, "Generating images…")
            img_files = self._generate_images(scenes, assets)
            self._log(f"✅ {len(img_files)} images generated")

            # -------------------------------------------------------------
            # 6️⃣ Assemble video (image + audio + zoom/fade)
            # -------------------------------------------------------------
            self._update_step(5, "Creating video…")
            seg_files = self._make_video_segments(img_files, audio_files,
                                                  scenes, assets)
            raw_video = out_dir / "raw_video.mp4"
            self._concatenate(seg_files, raw_video)
            self._log("✅ Video concatenated")

            # -------------------------------------------------------------
            # 7️⃣ Background music (ducking)
            # -------------------------------------------------------------
            self._update_step(6, "Adding background music…")
            final_video = out_dir / "final_video.mp4"
            self._add_music(raw_video, final_video)

            # -------------------------------------------------------------
            # FINISH
            # -------------------------------------------------------------
            self._log("\n🎉 **Production complete!**")
            self._log(f"📁 Video saved at: {final_video}")
            self._log(f"⏱️ Final length: {self._get_video_duration(final_video)}")
            self._progress(100, "Finished!")
            os.startfile(out_dir)   # Open folder for quick access

        except Exception as exc:
            self._log(f"❌ **Error**: {exc}")
            self._progress(0, "Failed")
            messagebox.showerror("Error", str(exc))
        finally:
            self.run_btn.config(state="normal")

    # -------------------------------------------------------------------------
    # Helper: update progress step label
    # -------------------------------------------------------------------------
    def _update_step(self, step_no, text):
        pct = (step_no / 6) * 100
        self._progress(pct, text)

    # -------------------------------------------------------------------------
    # 2️⃣ SCRIPT PARSING & EXPANSION (ensures ≥ MIN_IMAGES)
    # -------------------------------------------------------------------------
    def _parse_and_expand_scenes(self, script):
        """
        1️⃣ Parse `[SCENE: …]` blocks.
        2️⃣ Compute an estimated duration for each block (words → seconds).
        3️⃣ Break long blocks into ~3‑second sub‑chunks so that we end up
           with at least MIN_IMAGES images (≈ 3 sec per image → 7‑9 min video).
        Returns a list of dicts:
            {'description': str, 'narration': str, 'duration': float}
        """
        raw_scenes = []
        cur = {"description": "", "narration": ""}

        for line in script.split("\n"):
            line = line.strip()
            if not line:
                continue

            # Detect a scene header
            header = re.match(r"\[SCENE[:\s]*([^\]]*)\]", line, re.IGNORECASE)
            if header:
                if cur["narration"]:
                    raw_scenes.append(cur)
                cur = {"description": header.group(1).strip(),
                       "narration": ""}
            else:
                cur["narration"] = (cur["narration"] + " " + line).strip()

        if cur["narration"]:
            raw_scenes.append(cur)

        # -----------------------------------------------------------------
        # Estimate how many 3‑second images we already have
        # -----------------------------------------------------------------
        secs_per_word = 60 / 150            # 150 wpm ⇒ 0.4 s per word
        est_images = sum(
            max(1, int((len(s["narration"].split()) * secs_per_word) // 3))
            for s in raw_scenes
        )
        needed = max(MIN_IMAGES, est_images)

        # -----------------------------------------------------------------
        # Desired total seconds (≈3 s per final image)
        # -----------------------------------------------------------------
        target_seconds = needed * 3

        # -----------------------------------------------------------------
        # Distribute target seconds proportionally across raw scenes
        # -----------------------------------------------------------------
        total_words = sum(len(s["narration"].split()) for s in raw_scenes)
        expanded = []
        for s in raw_scenes:
            words = s["narration"].split()
            # Proportional seconds for this scene
            scene_seconds = max(
                3,
                (len(words) / total_words) * target_seconds
            )
            # Max words per 3‑second chunk
            max_words = max(1, int(scene_seconds / secs_per_word))
            for i in range(0, len(words), max_words):
                chunk = " ".join(words[i:i + max_words])
                expanded.append({
                    "description": s["description"],
                    "narration": chunk,
                    "duration": max(3, len(chunk.split()) * secs_per_word)
                })

        # -----------------------------------------------------------------
        # Safety net – if we somehow still have < MIN_IMAGES, pad blanks
        # -----------------------------------------------------------------
        while len(expanded) < MIN_IMAGES:
            expanded.append({
                "description": "Abstract visual.",
                "narration": "Hold on for a moment while we keep the rhythm.",
                "duration": 3
            })
        return expanded

    # -------------------------------------------------------------------------
    # 3️⃣ THUMBNAIL GENERATION
    # -------------------------------------------------------------------------
    def _generate_thumbnail(self, topic, folder):
        prompt = (f"YouTube thumbnail for a faceless video about “{topic}”. "
                  "High contrast, bold text, professional, eye‑catching, 4k.")
        url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}?width=1280&height=720&nologo=true"
        out = folder / "thumbnail.png"
        try:
            r = requests.get(url, timeout=60)
            r.raise_for_status()
            out.write_bytes(r.content)
        except Exception:
            self._create_placeholder_image(out, "THUMBNAIL")
        return out

    # -------------------------------------------------------------------------
    # 4️⃣ AUDIO (PIPER TTS)
    # -------------------------------------------------------------------------
    def _generate_audio(self, scenes, assets_dir):
        audio_dir = assets_dir / "audio"
        audio_dir.mkdir(exist_ok=True)
        files = []
        durations = []

        for idx, sc in enumerate(scenes):
            txt = self._clean_tts(sc["narration"])
            out = audio_dir / f"scene_{idx:04d}.wav"
            cmd = [
                PIPER_PATH,
                "--model", PIPER_VOICE_PATH,
                "--output_file", str(out),
                "--noise-scale", "0.667",
                "--noise-w", "0.8",
                "--length-scale", "1.0",
                "--sentence-silence", "0.2"
            ]
            try:
                proc = subprocess.Popen(
                    cmd, stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    text=True, encoding="utf-8")
                proc.communicate(input=txt, timeout=120)

                dur = self._probe_duration(out) if out.exists() else 5.0
                files.append(out)
                durations.append(dur)
                self._log(f"🔊 Audio {idx+1}/{len(scenes)} – "
                          f"{timedelta(seconds=int(dur))}")
            except Exception as e:
                self._log(f"❌ Audio error (scene {idx+1}): {e}")
                out.touch()
                files.append(out)
                durations.append(5.0)
        return files, durations

    def _clean_tts(self, txt):
        txt = re.sub(r'\(.*?\)', '', txt)   # strip stage directions
        txt = re.sub(r'\*+', '', txt)       # strip markdown asterisks
        txt = re.sub(r'\s+', ' ', txt)
        return txt.strip()

    def _probe_duration(self, path):
        cmd = [
            FFPROBE_PATH, "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path)
        ]
        try:
            out = subprocess.run(cmd, capture_output=True,
                                 text=True, timeout=12)
            return float(out.stdout.strip())
        except Exception:
            return 5.0

    # -------------------------------------------------------------------------
    # 5️⃣ IMAGE GENERATION
    # -------------------------------------------------------------------------
    def _generate_images(self, scenes, assets_dir):
        img_dir = assets_dir / "images"
        img_dir.mkdir(exist_ok=True)
        files = []
        char = self.char_var.get()
        style = self.style_var.get()

        for idx, sc in enumerate(scenes):
            desc = sc["description"] or "Cinematic visual"
            prompt = f"{char}, {desc}, {style}, cinematic, 4k, professional photography"
            url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}?width=1280&height=720&nologo=true"
            out = img_dir / f"scene_{idx:04d}.png"
            try:
                r = requests.get(url, timeout=90)
                r.raise_for_status()
                out.write_bytes(r.content)
                self._log(f"✅ Image {idx+1}/{len(scenes)} generated")
            except Exception:
                self._log(f"❌ Image error (scene {idx+1}), using placeholder")
                self._create_placeholder_image(out, f"Scene {idx+1}")
            files.append(out)
        return files

    def _create_placeholder_image(self, path, text):
        img = Image.new('RGB', (1280, 720), (30, 40, 60))
        draw = ImageDraw.Draw(img)
        try:
            fnt = ImageFont.truetype("arial.ttf", 48)
        except Exception:
            fnt = ImageFont.load_default()
        draw.text((640, 360), text, font=fnt,
                  fill=(200, 200, 200), anchor="mm")
        img.save(path)

    # -------------------------------------------------------------------------
    # 6️⃣ VIDEO SEGMENTS (Ken Burns zoom + fade)
    # -------------------------------------------------------------------------
    def _make_video_segments(self, images, audios, scenes, assets_dir):
        seg_dir = assets_dir / "segments"
        seg_dir.mkdir(exist_ok=True)
        seg_files = []

        for i, (img, aud, sc) in enumerate(zip(images, audios, scenes)):
            out = seg_dir / f"segment_{i:04d}.mp4"
            dur = sc["duration"]
            # Ken‑Burns (slow zoom) + fade‑in/out
            zoom = (
                f"zoompan=z='min(zoom+0.0015,1.1)':"
                f"d={int(dur*25)}:"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1280x720,"
                f"fade=t=in:st=0:d=0.5,fade=t=out:st={dur-0.5}:d=0.5"
            )
            cmd = [
                FFMPEG_PATH,
                "-loop", "1",
                "-i", str(img),
                "-i", str(aud),
                "-vf", zoom,
                "-t", str(dur),
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "20",
                "-c:a", "aac",
                "-b:a", "192k",
                "-shortest",
                "-y", str(out)
            ]
            try:
                res = subprocess.run(cmd, capture_output=True,
                                     text=True, timeout=120)
                if res.returncode != 0:
                    raise RuntimeError(res.stderr)
                seg_files.append(out)
                self._log(f"🎥 Segment {i+1}/{len(scenes)} ready")
            except Exception as e:
                self._log(f"❌ Segment error (scene {i+1}): {e}")

        return seg_files

    def _concatenate(self, seg_files, out_path):
        lst = out_path.parent / "concat.txt"
        with open(lst, "w", encoding="utf-8") as f:
            for p in seg_files:
                f.write(f"file '{p.resolve().as_posix()}'\n")
        cmd = [
            FFMPEG_PATH,
            "-f", "concat",
            "-safe", "0",
            "-i", str(lst),
            "-c", "copy",
            "-y", str(out_path)
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if res.returncode != 0:
            raise RuntimeError(f"Concat failed: {res.stderr}")

    # -------------------------------------------------------------------------
    # 7️⃣ BACKGROUND MUSIC (ducking)
    # -------------------------------------------------------------------------
    def _add_music(self, video_in, video_out):
        music_path = self.music_var.get()
        if not music_path or not Path(music_path).exists():
            self._log("⚠️ No background music – voice‑only video.")
            # just copy the input → output
            Path(video_in).rename(video_out)
            return

        # Duck music to 30% volume, keep voice at 100%
        filter_str = "[1:a]volume=0.3[m];[0:a][m]amix=inputs=2:duration=first"
        cmd = [
            FFMPEG_PATH,
            "-i", str(video_in),
            "-stream_loop", "-1",
            "-i", str(music_path),
            "-filter_complex", filter_str,
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            "-y", str(video_out)
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if res.returncode != 0:
            self._log(f"⚠️ Music mix failed – keeping voice‑only video. {res.stderr}")
            Path(video_in).rename(video_out)
        else:
            self._log("✅ Background music added (ducked)")

    # -------------------------------------------------------------------------
    # UTIL: video duration (for final log)
    # -------------------------------------------------------------------------
    def _get_video_duration(self, vid_path):
        secs = self._probe_duration(vid_path)
        return str(timedelta(seconds=int(secs)))

# ==============================================================
# Run the app
# ==============================================================
if __name__ == "__main__":
    root = tk.Tk()
    app = FacelessVideoCreator(root)
    root.mainloop()
