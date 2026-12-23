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
- One Euro Filter tuning and comparison against the R0 EMA baseline.
- DPI awareness handling on Windows (125–150% scaling).
- Licensing check: PySide6 & pynput (LGPL) with PyInstaller.

## R0 Learning Baseline
- Pointer landmark: index MCP/knuckle, landmark **5**, as the initial baseline; it generally moves less during finger articulation than fingertip landmark 8, but is not guaranteed stationary.
- Pinch landmarks: thumb tip **4** and index tip **8**; hand-size reference: wrist **0** to middle-finger MCP **9**.
- Pinch distance: `Dp = sqrt((x4 - x8)^2 + (y4 - y8)^2)`.
- Hand reference distance: `Dh = sqrt((x0 - x9)^2 + (y0 - y9)^2)`; normalized pinch ratio: `R = Dp / Dh`.
- Use a calibrated threshold on `R`; `0.25` was only an illustrative starting example, not a confirmed production value.
- MediaPipe normalized coordinates: `x,y` are relative to frame dimensions; `x` increases rightward and `y` downward.
- Horizontal mirror transform: `xm = 1 - x`; keep `y` unchanged. Ensure preview mirroring and pointer-coordinate mirroring use one consistent convention to avoid double-mirroring.
- Screen mapping: `Xs = xm * W`, `Ys = y * H`; clamp to `0..W-1` and `0..H-1` respectively.
- R0 smoothing baseline: Exponential Moving Average (EMA), `St = alpha * Xt + (1 - alpha) * S(t-1)`; lower `alpha` smooths more but adds lag, higher `alpha` responds faster but passes more jitter.
- One Euro Filter is a later comparison: estimate velocity `v = (xt - x(t-1)) / dt`; adaptive cutoff `fc = fmin + beta * abs(v_hat)`; `tau = 1 / (2*pi*fc)`; `alpha = 1 / (1 + tau/dt)`. Faster movement raises cutoff/alpha and reduces smoothing; slower movement increases smoothing.
- R0 remains visual-only: camera preview, landmarks, FPS/inference logging, mirrored coordinate transform, and smoothing; **no real OS mouse control**.

## R0 Edge Cases / Engineering Traps
- Hand-size normalization reduces sensitivity to camera distance but does not fully compensate for hand rotation, perspective, or landmark-estimation error.
- Landmark 5 can still shift with wrist/palm movement; compare actual stability during the spike.
- Keep coordinate bounds valid after scaling; use the last valid state or a defined no-hand state when landmarks disappear rather than processing stale/invalid coordinates as fresh input.
- Windows display scaling (125–150%) can make logical and physical screen coordinates differ; verify DPI awareness before relying on pixel mapping.
- Record frame timing consistently; FPS and inference time are different measurements and should be logged separately.

## Current Stage
- **Next:** R0 Spike (camera preview, MediaPipe Tasks landmarks, FPS/inference logging, mirrored smoothing math — NO real mouse control yet).

## Session Changelog (Newest First)

| Date | AI | Stage | Summary of Decisions / Changes | Commit Tag / Next Step |
| :--- | :--- | :--- | :--- | :--- |
| 2026-12-23 | [chatgpt] | R0 Learning | Set landmark 5 as pointer baseline; documented normalized pinch ratio, mirrored screen mapping, clamping, EMA baseline, One Euro equations, and DPI/mirroring edge cases. | Next: [claude] implement/verify R0 visual-only spike |
| 2026-12-23 | [claude] | SRS Review | Promoted hotkey stop & mirroring to P0; flagged pinch drift, unnormalized threshold, DPI scaling, LGPL check; reordered to R0 Spike first. | Next: [chatgpt] R0 math & concepts |
| 2026-12-23 | [chatgpt] | SRS v1 | Defined AIR Platform baseline (AIRCONTROL, AIRCONNECT, AIRASSIST), safety gate, and modular architecture. | Reviewed by [claude] |

### Quick Entry Template (copy & append at top of table)
<!--
| YYYY-MM-DD | [chatgpt] or [claude] | e.g. R0 Spike | 1–2 lines: what logic/code changed or got flagged | Next: what the other AI should focus on |
-->
