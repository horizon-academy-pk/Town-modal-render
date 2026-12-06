import argparse
import os
from pathlib import Path

import modal

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["smoke","stills","final"])
    p.add_argument("output",type=Path)
    p.add_argument("--bundle",type=Path)
    args = p.parse_args()
    if args.mode != "smoke":
        if not args.bundle or not (args.bundle/"kernel.py").is_file():
            p.error("Prepared story bundle required")
        os.environ["TOWN_BUNDLE"] = str(args.bundle.resolve())

    from worker import app, render, results

    import uuid
    run_id = os.environ.get("GITHUB_RUN_ID","local") + "-" + uuid.uuid4().hex
    print(f"Modal volume town-render-results, directory {run_id}", flush=True)
    args.output.mkdir(parents=True, exist_ok=True)
    with modal.enable_output(), app.run():
        status, files = render.remote(run_id,args.mode)
        for name in files:
            dest = args.output/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("wb") as f:
                results.read_file_into_fileobj(f"/{run_id}/{name}",f)
    print(status, flush=True)
    if status.get("state") != "done":
        raise SystemExit(1)
