"""One short-lived Modal L4 worker. GitHub and Kaggle credentials stay on the client."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import modal

app = modal.App("town-blender-render")
results = modal.Volume.from_name("town-render-results", create_if_missing=True)
vfx = modal.Volume.from_name("town-vfx", create_if_missing=True)   # CC0 VDB explosions/fire + gun models (Actions vfx-assets)
image = (modal.Image.debian_slim(python_version="3.13")
         .apt_install("ffmpeg", "fontconfig", "libgl1", "libegl1", "libxrender1", "libxi6", "libxkbcommon0", "libsm6", "libgomp1")
         .pip_install("bpy==5.3.0","pillow","numpy","scipy","soundfile","lz4","zstandard"))
if modal.is_local() and os.environ.get("TOWN_BUNDLE"):
    image = image.add_local_dir(os.environ["TOWN_BUNDLE"], "/bundle")


def smoke(out):
    import bpy

    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX","CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
        except (TypeError, RuntimeError):
            continue
        devices = [d for d in prefs.devices if d.type == backend]
        if devices:
            break
    else:
        raise RuntimeError("Cycles could not find a CUDA or OptiX GPU")
    for d in prefs.devices:
        d.use = d.type == backend
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = 4
    scene.render.resolution_x, scene.render.resolution_y = 180, 320
    scene.render.resolution_percentage = 100
    scene.render.filepath = str(out/"gpu-test.png")
    bpy.ops.render.render(write_still=True)
    return {"state":"done","device":devices[0].name,"backend":backend,"blender":bpy.app.version_string}


@app.function(image=image, gpu=os.environ.get("TOWN_GPU", "L4"), cpu=4, memory=16384,
              timeout=5*3600, retries=0, single_use_containers=True,
              volumes={"/results":results, "/vfx":vfx})
def render(run_id, mode):
    out = Path("/results") / run_id
    out.mkdir(parents=True, exist_ok=True)
    status = {"state":"failed"}
    try:
        if mode == "smoke":
            status = smoke(out)
        else:
            base = Path("/kaggle")
            base.mkdir(exist_ok=True)
            (base/"input").symlink_to("/bundle/input",target_is_directory=True)
            work = base/"working"
            work.mkdir()
            # Provide the image's pinned bpy interpreter at the upstream kernel's expected path.
            python = Path("/tmp/venv/bin/python")
            python.parent.mkdir(parents=True, exist_ok=True)
            python.symlink_to(sys.executable)
            try:
                subprocess.run([sys.executable, "/bundle/kernel.py"], check=True)
                status = json.loads((work/"status.json").read_text())
                expected = "sheet.jpg" if mode == "stills" else "*.mp4"
                if status.get("state") == "done" and not any(p.stat().st_size for p in work.glob(expected)):
                    raise RuntimeError(f"Missing render output {expected}")
                if mode == "final" and any(json.loads(p.read_text()).get("errors") for p in (work/"scan").glob("s*.json")):
                    raise RuntimeError("Unresolved scene scan errors. Review the scan reports.")
            finally:
                for p in work.iterdir():
                    if p.name in ("scan","stills") and p.is_dir():
                        shutil.copytree(p,out/p.name,dirs_exist_ok=True)
                    elif p.name == "fr" and p.is_dir() and any(p.iterdir()):   # split finals: frames go back for the merge post
                        subprocess.run(["tar","-cf",str(out/"frames.tar"),"-C",str(p),"."],check=False)
                    elif p.is_file():
                        shutil.copy2(p,out/p.name)
    except Exception as exc:
        status = {"state":"failed","error":str(exc)}
    (out/"status.json").write_text(json.dumps(status, indent=2))
    results.commit()
    return status, sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file())
