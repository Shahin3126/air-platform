# AIR Platform — Shared Project Context (ChatGPT ↔ Claude)

## Goal & Roles
- **Project:** AIRCONTROL — local-first, webcam-based touchless Windows pointer & click (MVP).
- **Platform:** Windows laptop, Python, OpenCV, MediaPipe Tasks (Hand Landmarker), NumPy, PySide6.
- **ChatGPT role:** Explain core logic, math, and concepts.
- **Claude role:** Implementation, debugging, and verification against this file.

## Locked MVP Scope (R1)
- Launch inactive; explicit Start/Stop; visible active/paused status.
- 1 hand tracked; **mirrored** coordinate mapping (P0); index MCP/knuckle or pinch-freeze pointer; smoothing + screen clamping.
- Left-click via normalized thumb-index pinch with dwell, hysteresis, cooldown, one-shot trigger.
- Global keyboard hotkey emergency stop (**P0**) + visible UI stop button.
- No raw video saved or uploaded. No OS input from Gesture Recognizer directly.
- Deferred: virtual keyboard, right-click/scroll/drag (R2), AIRCONNECT (BIM), AIRASSIST (voice).

## Open Technical Decisions / Checks
- Python version compatible with MediaPipe Tasks Windows wheels.
- OpenCV backend: DirectShow vs. Media Foundation (test in R0).
- Smoothing: Exponential moving average vs. One Euro Filter.
- DPI awareness handling on Windows (125–150% scaling).
- Licensing check: PySide6 & pynput (LGPL) with PyInstaller.

## Current Stage
- **Next:** R0 Spike (camera preview, MediaPipe Tasks landmarks, FPS/inference logging, mirrored smoothing math — NO real mouse control yet).

## Session Changelog (Newest First)

| Date | AI | Stage | Summary of Decisions / Changes | Commit Tag / Next Step |
| :--- | :--- | :--- | :--- | :--- |
| 2026-12-23 | [claude] | SRS Review | Promoted hotkey stop & mirroring to P0; flagged pinch drift, unnormalized threshold, DPI scaling, LGPL check; reordered to R0 Spike first. | Next: [chatgpt] R0 math & concepts |
| 2026-12-23 | [chatgpt] | SRS v1 | Defined AIR Platform baseline (AIRCONTROL, AIRCONNECT, AIRASSIST), safety gate, and modular architecture. | Reviewed by [claude] |

### Quick Entry Template (copy & append at top of table)
<!--
| YYYY-MM-DD | [chatgpt] or [claude] | e.g. R0 Spike | 1–2 lines: what logic/code changed or got flagged | Next: what the other AI should focus on |
-->
