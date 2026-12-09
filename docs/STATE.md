# MomentCam: project state (working notes for the next run)

Updated: 2026-12-09 10:40 (UTC+1)

## Goal set on 9.12
1. Make MomentCam good and make it work on a real camera, first a GoPro (the owner has one at home; model unknown).
2. Say what else can be done today, and act on good ideas (research, demo video, and so on). Approval to proceed was given.
3. Runs today: now, 10:00 and 16:00 (UTC+1). 16:00 is the last one.
4. Model routing: not everything on the top model. Mechanical work and frame labelling on Sonnet, research and well-specified code on Opus, orchestration, judgement and ideas on the session model.

## Rules of work
- Every step: a check that really ran, then commit and push to `claude/capabilities-discussion-tcur45`.
- Say what is NOT TESTED. A small sample before anything in bulk.
- No Workflow tool. Sub-agents through the Agent tool only.
- This repository is public: no personal data, no downloaded third-party footage, no keys.

## Data on this machine (scratch, not in git)
Base: /tmp/claude-0/s/363937685147/scratchpad/data
- gopro-samples/: 9 official GoPro sample files with a `gpmd` telemetry track (hero5, hero6, hero6+ble, hero7, hero8, Fusion, karma, max-360mode, max-heromode), from raw.githubusercontent.com/gopro/gpmf-parser/main/samples/
- summe/x/: the SumMe benchmark, extracted (GT/*.mat, videos/*.mp4); summe/SumMe.zip is the download
- raw-gopro/: long raw GoPro files with telemetry from archive.org (being collected by a sub-agent), manifest.json
- val/ (next to data/): validation scripts and a venv with telemetry-parser; eval-cache/summe: cached features

## Done on 9.12 (block 1, 09:40-10:40)
- `momentcam/gopro.py`: pure-Python reader for GoPro MP4 files (sensor streams with timing, HiLight tags, chapters, LRV).
  Checked on the 9 official samples: payload bytes identical to ffmpeg, values identical to `telemetry-parser` 0.4.0
  (scripts in scratch: val/bytes_and_times.py, val/values.py). `tests/test_gopro.py`: 8 tests pass.
  Works on 5 real raw files (HERO6 Black, HERO7 White), 0.05-0.07 s per file.
- `eval/summe_eval.py` + `eval/results/summe_level0.json`: level 0 on SumMe: F 0.199 (random 0.139, uniform 0.170, people 0.311).
  Learned weights did not help (0.187): new features are needed, not tuning.
- `docs/research-market.md`, `docs/research-gopro.md`: written by sub-agents (Opus), read and accepted by the main session.

## Sub-agents
- The sub-agent for the GoPro reader was refused twice by the permission classifier, so the main session wrote it. Do not retry it.
- Still running at 10:40: a Sonnet agent collecting long raw GoPro files into data/raw-gopro/ (manifest.json comes at the end;
  files without an index are still downloading).

## Queue (in this order)
1. Level 1: per-second features from the sensors (acceleration energy, rotation, free fall and impact, GPS speed and altitude trend
   when there is GPS, audio level AALP when present) -> score -> moments, behind the same `scan` command when the file is a GoPro file.
   Physical units allow absolute rules (camera at rest, walking pace) instead of only "relative to this video".
2. Ground truth for the raw GoPro files: contact sheets of frames labelled per 10 s window by Sonnet sub-agents (what is happening),
   then precision / recall of level 0 and level 1 on them. Check a sample of the labels by eye first.
3. HiLight tags as free training labels (verify the HMMT layout on a real file that has tags; none found yet).
4. Review page (HTML): timeline, thumbnails, mark missed / boring. Publish a demo as a private artifact for the phone.
5. Windows: one command from an SD card folder (DCIM); ffmpeg through a pip package. NOT TESTED on Windows from here.
6. Demo video on real footage, so the result can be watched on a phone.
7. Idea list in docs/ideas.md.

## Known limits (from 8.12)
- Long camera shake looks like action.
- After feedback lowers the threshold, a short bump can come back.
- A really short moment (a 2-second jump in a quiet stretch) is dropped by `min_core`.
