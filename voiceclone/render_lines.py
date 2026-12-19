"""Render script.txt line by line through VoiceStudio (VoxCPM2) with a style per line.

script.txt format:  style | text      (style optional; '---' = chapter pause)
VoxCPM2 controllable cloning reads a "(style)text" prefix.
Env: KEY, VID, GAP (s between lines), CHAPTER_GAP (s at '---').
"""
import json, os, subprocess, sys, urllib.request

MODE = os.environ.get("MODE", "shard")  # shard | merge
SHARD, SHARDS = int(os.environ.get("SHARD", "0")), int(os.environ.get("SHARDS", "1"))
KEY, VID = os.environ.get("KEY", ""), os.environ.get("VID", "")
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


says = [i for i, it in enumerate(items) if it[0] == "say"]
# balance shards by text length (contiguous blocks)
total = sum(len(items[i][2]) for i in says) or 1
owner, acc = {}, 0
for i in says:
    owner[i] = min(SHARDS - 1, int(acc * SHARDS / total)); acc += len(items[i][2])

if MODE == "shard":
    for i in says:
        if owner[i] != SHARD:
            continue
        _, style, text = items[i]
        full = f"({style}){text}" if style else text
        body = json.dumps({"text": full, "model_id": "voxcpm2"}).encode()
        req = urllib.request.Request(URL, data=body, method="POST", headers={
            "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
        mp3 = f"parts/l{i:03d}.mp3"
        for attempt in range(2):
            try:
                with urllib.request.urlopen(req, timeout=1800) as r, open(mp3, "wb") as f:
                    f.write(r.read())
                break
            except Exception as e:
                print("retry", i, e, flush=True)
                if attempt: raise
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp3, "-af",
                        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
                        "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse",
                        "-ac", "1", "-ar", "44100", "-c:a", "pcm_s16le", f"parts/l{i:03d}.wav"], check=True)
        os.remove(mp3)
        print(f"line {i}: [{style}] {text[:60]}", flush=True)
    sys.exit(0)

# merge: stitch all shard outputs in script order with pauses
files = []
silence("parts/gap.wav", GAP); silence("parts/chap.wav", CH)
for i, it in enumerate(items):
    if it[0] == "gap":
        files.append("parts/chap.wav")
    else:
        p = f"parts/l{i:03d}.wav"
        if not os.path.exists(p):
            sys.exit(f"missing {p}")
        files += [p, "parts/gap.wav"]
with open("parts/list.txt", "w") as f:
    for p in files:
        f.write(f"file '{os.path.abspath(p)}'\n")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "parts/list.txt",
                "-c:a", "pcm_s16le", "raw.wav"], check=True)
print("done raw.wav")
