# Town Modal Render

An optional Blender GPU runner for Town Stories. The private assets repository owns the job definitions, source code, GitHub Action and results. This repository contains the adapter.

## Run from your phone

1. In your Modal workspace, open Settings → API Tokens and create a token for that workspace.
2. In the private assets repository, open Settings → Secrets and variables → Actions. Save the two values as `MODAL_TOKEN_ID` and `MODAL_TOKEN_SECRET`.
3. In that same private repository, open Actions → Town render on Modal → Run workflow. Choose `smoke` for the first run. It uses one L4 GPU to render a tiny image and records the Cycles backend and device in `status.json`. Modal usage applies.
4. For a story, select `stills` and enter the existing folder name under `jobs/`. An optional ascending list of zero-based shots such as `0,2` limits the test. Download the artifact from the completed run and review the stills and scene scans. After reviewing the preview, select `final` for the MP4. A blank shots field renders all shots.
5. For jobs using the private 4K dataset, enable **Include the private 4K pack**. This uses the existing primary Kaggle credentials on the Actions runner to fetch the asset file. Rendering takes place on Modal.

Manual runs only. To move an already queued episode to Modal, cancel its existing Kaggle submission first if you only want one copy. GPU capacity depends on the selected Modal workspace. The adapter does not inspect Kaggle jobs or edit their queue markers.

## Runtime and results

The Action stages the selected job, private project code, fonts and assets. It runs the existing staging check before allocating a GPU for a regular story. The worker reuses the project's own Blender kernel for rendering and postproduction. Its image uses Python 3.13 and bpy 5.3.0. The frame budget is capped at four hours with a five-hour worker timeout for rendering and postproduction. A job that reaches its frame budget returns a partial status. Review any saved frames before retrying.

The private workflow uploads results as an Actions artifact for seven days. The Modal volume `town-render-results` also keeps output under the run directory printed in the Actions log. A failed or partial run can include logs, scan reports or frames there. Remove old run directories from the volume when no longer needed. No public endpoint or always-on worker is deployed.
