"""Prepare one private input bundle on the Actions runner, before allocating a GPU."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

BASE_ASSETS = "rigs faces sets bk sfx music hdr glb mixamo tex kenney avatars anims".split()


def relative_name(value):
    parts = value.split("/")
    if not parts or not all(re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", p) for p in parts):
        raise ValueError(f"Invalid relative path {value!r}")
    return Path(*parts)


def prepare(repo, dest, slug, mode, shots, pack):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", slug):
        raise ValueError("Enter a job folder name, e.g. episode01")
    folder = repo / "jobs" / slug
    job = json.loads((folder / "job.json").read_text())
    if job["slug"] != slug or job.get("bpy", "5.3.0") != "5.3.0":
        raise ValueError("Job slug or Blender version does not match the runner")
    name = relative_name(job.get("story", slug + ".json"))
    story = json.loads((folder / name).read_text())
    if job.get("fps"):
        story["fps"] = job["fps"]
    story.update(job.get("overrides", {}))
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", story.get("slug", slug)):
        raise ValueError("Invalid output slug")
    count = len(story["shots"])
    if not count:
        raise ValueError("Empty story")
    if shots:
        if not re.fullmatch(r"[0-9]+(,[0-9]+)*", shots):
            raise ValueError("Shots must be comma-separated zero-based numbers")
        selected = [int(s) for s in shots.split(",")]
        if selected != sorted(set(selected)) or selected[-1] >= count:
            raise ValueError(f"Choose distinct ascending shots in 0..{count-1}")
    if "4k/" in json.dumps(story).lower() and pack is None and not (repo/"4k").is_dir():
        raise ValueError("This story references 4K assets. Select the 4K pack when dispatching.")
    job.update(mode=mode, shots=shots, budget_h=min(float(job.get("budget_h", 4)), 4))
    job.pop("overrides", None)
    root = dest / "input" / "job"
    dest.mkdir(parents=True, exist_ok=False)
    shutil.copytree(folder, root/"job", ignore=shutil.ignore_patterns("RENDER","STATUS","fr","fr_prev","out","stills","scan"))
    (root/"job"/name).write_text(json.dumps(story))
    (root/"job"/"job.json").write_text(json.dumps(job))
    (root/"TOWN_JOB").write_text(slug + " modal")
    for part in ("code", "fonts"):
        shutil.copytree(repo/part, root/part)
    extras = {relative_name(x) for x in job.get("extra", [])}
    for part in extras:
        if not (repo/part).is_dir():
            raise FileNotFoundError(f"Missing declared job extra {part}")
    assets = extras | {Path(p) for p in [*BASE_ASSETS, "4k"] if (repo/p).is_dir()}
    for part in sorted(assets):
        if any(parent in assets for parent in part.parents):
            continue
        shutil.copytree(repo/part, root/"extra"/part)
    if pack:
        target = dest/"input"/"assets"
        target.mkdir()
        try:
            os.link(pack, target/"pack.bin")
        except OSError:
            shutil.copyfile(pack, target/"pack.bin")
        (target/"TOWN_ASSETS").touch()
    script = (repo/"kaggle"/"town_render.py").read_text()
    if "'__JOB_SLUG__'" not in script or "'__NONCE__'" not in script:
        raise ValueError("The upstream kernel template has changed")
    (dest/"kernel.py").write_text(script.replace("'__JOB_SLUG__'",repr(slug)).replace("'__NONCE__'","'modal'"))
    if story.get("kind") not in ("dance", "insideyou"):
        cmd = [sys.executable, "-I", str(repo/"code"/"bt_check.py"), str(root/"job"/name)]
        subprocess.run(cmd + (["--shots",shots] if shots else []), check=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(__doc__)
    p.add_argument("repo",type=Path)
    p.add_argument("dest",type=Path)
    p.add_argument("slug")
    p.add_argument("mode",choices=["stills","final"])
    p.add_argument("--shots",default="")
    p.add_argument("--pack",type=Path)
    args = p.parse_args()
    prepare(args.repo.resolve(), args.dest.resolve(), args.slug, args.mode, args.shots, args.pack)
