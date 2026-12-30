"""Turns slide images into a 9:16 Reel with ffmpeg, with an optional voiceover."""
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from .design import BG

RW, RH = 1080, 1920


def to_vertical(img):
    """Place a 4:5 slide on a 9:16 brand-coloured frame."""
    frame = Image.new("RGB", (RW, RH), BG)
    frame.paste(img.convert("RGB"), (0, (RH - img.height) // 2))
    return frame


def make_reel(slide_imgs, out_path, seconds_per_slide=3.2, voice_mp3=None, bgm_style="pulse", bgm_seed=None):
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg is not installed")
    out_path = Path(out_path)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        frames = []
        for i, img in enumerate(slide_imgs):
            p = td / f"f{i:02d}.jpg"
            to_vertical(img).save(p, quality=92)
            frames.append(p)
        dur = seconds_per_slide
        if voice_mp3:
            probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                    "default=nw=1:nk=1", str(voice_mp3)], capture_output=True, text=True)
            try:
                dur = max(seconds_per_slide, (float(probe.stdout.strip()) + 0.8) / len(frames))
            except ValueError:
                pass
        fade = 0.4
        inputs, filt = [], []
        for i, f in enumerate(frames):
            inputs += ["-loop", "1", "-t", f"{dur + fade:.2f}", "-i", str(f)]
            filt.append(f"[{i}:v]scale={RW}:{RH},format=yuv420p,setsar=1[v{i}]")
        last = "v0"
        offset = dur
        for i in range(1, len(frames)):
            nxt = f"x{i}"
            filt.append(f"[{last}][v{i}]xfade=transition=fade:duration={fade}:offset={offset:.2f}[{nxt}]")
            last = nxt
            offset += dur
        total = dur * len(frames) + fade
        music = None
        if bgm_style:  # owner's rule: no silent Reels or Shorts (music composed in code, see bgm.py)
            from .bgm import write_wav
            music = write_wav(td / "bgm.wav", total + 0.1, seed=bgm_seed or out_path.parent.name, style=bgm_style)
        n = len(frames)
        if voice_mp3 and music:  # voice on top, music ducked well under it
            inputs += ["-i", str(voice_mp3), "-i", str(music)]
            filt.append(f"[{n}:a]apad[vo];[{n + 1}:a]volume=0.35[mu];[vo][mu]amix=inputs=2:duration=longest:normalize=0[aout]")
            audio = ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
        elif voice_mp3:
            inputs += ["-i", str(voice_mp3)]
            audio = ["-map", f"{n}:a", "-c:a", "aac", "-b:a", "160k", "-af", "apad"]
        elif music:
            inputs += ["-i", str(music)]
            audio = ["-map", f"{n}:a", "-c:a", "aac", "-b:a", "192k"]
        else:  # silent track: some players and Instagram prefer a video with audio
            inputs += ["-f", "lavfi", "-t", f"{total:.2f}", "-i", "anullsrc=r=44100:cl=stereo"]
            audio = ["-map", f"{n}:a", "-c:a", "aac", "-b:a", "96k"]
        cmd = (["ffmpeg", "-y", "-loglevel", "error"] + inputs +
               ["-filter_complex", ";".join(filt), "-map", f"[{last}]"] + audio +
               ["-t", f"{total:.2f}", "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_path)])
        subprocess.run(cmd, check=True)
        cover = out_path.with_name("cover.jpg")
        to_vertical(slide_imgs[0]).save(cover, quality=92)
    return out_path, cover, total
