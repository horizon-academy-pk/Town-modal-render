"""Render script.txt line by line through VoiceStudio (VoxCPM2) with a style per line.

script.txt format:  style | text      (style optional; '---' = chapter pause)
VoxCPM2 controllable cloning reads a "(style)text" prefix.
Env: KEY, VID, GAP (s between lines), CHAPTER_GAP (s at '---').
"""
import json, os, subprocess, sys, urllib.request

KEY, VID = os.environ["KEY"], os.environ["VID"]
GAP = float(os.environ.get("GAP", "0.25"))
CH = float(os.environ.get("CHAPTER_GAP", "0.7"))
URL = f"http://127.0.0.1:3900/elevenlabs/v1/text-to-speech/{VID}?output_format=mp3_44100_128"

os.makedirs("parts", exist_ok=True)
items = []
for raw in open("voiceclone/script.txt", encoding="utf-8"):
    line = raw.strip()
    if not line:
        continue
    if line == "---":
        items.append(("gap", CH)); continue
    style, text = ("", line)
    if "|" in line:
        style, text = [x.strip() for x in line.split("|", 1)]
    items.append(("say", style, text))


def silence(path, sec):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                    "-t", f"{sec}", "-c:a", "pcm_s16le", path], check=True)


files, n = [], 0
for it in items:
    if it[0] == "gap":
        p = f"parts/g{n:03d}.wav"; silence(p, it[1]); files.append(p); n += 1; continue
    _, style, text = it
    full = f"({style}){text}" if style else text
    body = json.dumps({"text": full, "model_id": "voxcpm2"}).encode()
    req = urllib.request.Request(URL, data=body, method="POST", headers={
        "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
    mp3 = f"parts/l{n:03d}.mp3"
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=1800) as r, open(mp3, "wb") as f:
                f.write(r.read())
            break
        except Exception as e:  # one retry, then fail loudly
            print("retry", n, e, flush=True)
            if attempt: raise
    wav = f"parts/l{n:03d}.wav"
    # trim the engine's leading/trailing silence so pacing stays tight
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp3, "-af",
                    "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
                    "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse",
                    "-ac", "1", "-ar", "44100", "-c:a", "pcm_s16le", wav], check=True)
    files.append(wav); n += 1
    g = f"parts/g{n:03d}.wav"; silence(g, GAP); files.append(g); n += 1
    print(f"line {n}: [{style}] {text[:60]}", flush=True)

with open("parts/list.txt", "w") as f:
    for p in files:
        f.write(f"file '{os.path.abspath(p)}'\n")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "parts/list.txt",
                "-c:a", "pcm_s16le", "raw.wav"], check=True)
print("done raw.wav")
