# AIR Platform — Shared Project Context (ChatGPT ↔ Claude)

## Goal & Roles
- **Project:** AIRCONTROL — local-first, webcam-based touchless Windows pointer & click (MVP).
- **Platform:** Windows laptop, Python, OpenCV, MediaPipe Tasks (Hand Landmarker), NumPy, PySide6.
- **ChatGPT role (primary):** Planning, architecture, concepts/learning, implementation, code review, GitHub management, documentation, debugging/testing guidance, and progress tracking.
- **Claude role (secondary reviewer):** Independent code/architecture/security/performance review; identify bugs, challenge assumptions, and provide a second opinion. No parallel implementation or architecture changes unless requested.
- **Source of truth:** GitHub repository; keep project decisions and status consolidated in this `CONTEXT.md`.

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
- **R0 locked mirroring convention:** flip the camera frame exactly once in `read_frame()` using `cv2.flip(frame, 1)`. MediaPipe landmarks are then already in the mirrored frame coordinate system; do **not** apply an additional `1 - x` transform. Preview and pointer use this same convention. R1 must preserve it unless a deliberate, tested coordinate-system change is approved.
- Screen mapping: use the landmark `x,y` from the already-flipped frame directly: `Xs = x * W`, `Ys = y * H`; do not apply a second horizontal transform. Clamp to `0..W-1` and `0..H-1` respectively.
- R0 smoothing baseline: Exponential Moving Average (EMA), `St = alpha * Xt + (1 - alpha) * S(t-1)`; lower `alpha` smooths more but adds lag, higher `alpha` responds faster but passes more jitter.
- One Euro Filter is a later comparison: estimate velocity `v = (xt - x(t-1)) / dt`; adaptive cutoff `fc = fmin + beta * abs(v_hat)`; `tau = 1 / (2*pi*fc)`; `alpha = 1 / (1 + tau/dt)`. Faster movement raises cutoff/alpha and reduces smoothing; slower movement increases smoothing.
- R0 remains visual-only: camera preview, landmarks, FPS/inference logging, mirrored coordinate transform, and smoothing; **no real OS mouse control**.

## R0 Edge Cases / Engineering Traps
- Hand-size normalization reduces sensitivity to camera distance but does not fully compensate for hand rotation, perspective, or landmark-estimation error.
- Landmark 5 can still shift with wrist/palm movement; compare actual stability during the spike.
- Keep coordinate bounds valid after scaling; use the last valid state or a defined no-hand state when landmarks disappear rather than processing stale/invalid coordinates as fresh input.
- Windows display scaling (125–150%) can make logical and physical screen coordinates differ; verify DPI awareness before relying on pixel mapping.
- Record frame timing consistently; FPS and inference time are different measurements and should be logged separately.

## R0 Verified Results (code audit + user hardware tests, 2026-12-23 to 2026-12-28)
- **Measured by user:** Media Foundation (`msmf`) worked on camera index 0 after reboot; approximately 30.7 FPS loop and 8.7 ms inference were reported. It is not recorded whether 8.7 ms is mean or p50; actual delivered resolution and tuned alpha remain unconfirmed.
- **Verified by code audit / synthetic tests (not a physical-camera test):** exactly one frame flip and no `1 - x`; DPI awareness is enabled before screen-size/window use; timestamps are strictly increasing; active-area and screen coordinates are clamped; EMA rejects alpha outside `(0,1]` and reset passes the next sample through.
- **EMA response estimate:** at 30 FPS and alpha 0.35, a step response reaches about 63% in 100 ms and 95% in 233 ms.
- **R0 fixes prepared:** initialize the landmarker before opening the camera and centralize cleanup; handle repeated failed frame reads and keep quit responsive; default to tested `msmf`; skip the first 30 inference samples in latency statistics; log requested/reported camera resolution and first-frame shape; ignore local model files in Git.
- **Evidence boundary:** the audit and synthetic math checks do not establish camera stability, pointer usability, or physical display-coordinate correctness. Those still require local verification.

## R0 Hardware Verification (user-tested, 2026-12-28)
- **Display / DPI:** Windows display scaling was **125% (120 DPI)**. The application reported **1920 × 1200**, matching the physical display resolution. Q and Esc both closed the application successfully.
- **Camera:** OpenCV **Media Foundation (MSMF)**, camera index **0**. Requested/reported camera resolution: **1280 × 720**; first frame shape: **(720, 1280, 3)**.
- **Run 1 performance:** FPS range **25.3–30.5**; inference mean **19.9–21.9 ms**; p50 **19.7–21.6 ms**; p95 **20.9–24.9 ms**. A captured on-screen sample showed **30.1 FPS / 15.0 ms inference**.
- **Run 2 performance:** FPS range **27.5–31.4**; inference mean varied approximately **14.5–21.2 ms** (typically around **17 ms**); p50 **16.4–19.3 ms**; p95 was usually around **17–19 ms**, with recurring bursts to approximately **35 ms** lasting 4–5 consecutive log lines and observed at least three times. A captured on-screen sample showed **30.1 FPS / 15.0 ms inference**.
- **Measurement note:** the on-screen 15.0 ms sample is a point-in-time reading, not the run mean or percentile. Run 2's p95 bursts remain part of the record.
- **Tracking / pointer visualisation:** one hand was detected and all **21 landmarks** were shown; landmark **5 (index MCP/knuckle)** was highlighted. The visual pointer/minimap followed the hand. User preferred EMA **alpha = 0.35** based on observed response/jitter; this is a user-tested preference, not a universal optimum.
- **Confirmed boundary behaviour:** when the index-knuckle landmark moved beyond the active boundary but remained inside the camera frame, the red dot stayed clamped at the boundary. When the index knuckle moved completely outside the camera frame, the hand/landmark disappeared and the red dot was no longer displayed. This is observed hand-loss behaviour, not continued pointer tracking outside the camera view.
- **Single-hand limitation:** when both hands were presented, only one hand was tracked at a time. Multi-hand selection/tracking is not implemented or verified.
- **Known limitations after R0:** visual-only output; no actual OS mouse movement or clicking; only one hand tracked at a time; hand loss occurs when the relevant landmark leaves the camera frame; boundary clamping does not extend the camera's field of view; Run 2 shows occasional inference-latency spikes; no verified multi-monitor behaviour or full interaction usability test.
- **R0/R1 boundary:** R0 verification covers camera capture, hand landmarks, mirrored visual coordinate mapping, smoothing, screen-size/DPI reporting, and visual boundary behaviour only. R1 is the next implementation stage for real pointer/click interaction and safety controls. Multi-hand tracking remains unimplemented unless explicitly added to R1 scope. Do not report any R1 feature as complete based on these R0 tests.

## Current Stage
- **R0 Spike:** implemented and hardware-tested; visual-only (no OS mouse control). Camera backend/resolution, display resolution/DPI, landmark rendering, hand-following visualisation, close keys, and observed boundary behaviour have been verified by the user.
- **R0 follow-up / remaining checks:**
  - Investigate recurring Run 2 inference p95 spikes to approximately 35 ms; profile before changing the pipeline.
  - Repeat a longer sustained run if needed to establish whether latency bursts correlate with camera capture, inference, or system load.
  - Multi-monitor behaviour and physical coordinate correctness beyond the tested 1920 × 1200 display remain unverified.
  - Recheck mirrored preview/minimap alignment after any R1 coordinate/input changes; preserve the single-flip convention.
  - Do not treat the single-hand limitation as solved; decide and document a deterministic hand-selection policy before any multi-hand implementation.

## Session Changelog (Newest First)

| Date | AI | Stage | Summary of Decisions / Changes | Commit Tag / Next Step |
| :--- | :--- | :--- | :--- | :--- |
| 2026-12-28 | [chatgpt] | R0 Verify | Recorded user hardware verification: MSMF 1280×720, 1920×1200 display at 125%/120 DPI, two performance runs, alpha 0.35 preference, boundary clamping/hand-loss behaviour, and single-hand limitation. Kept visual-only R0 separate from unimplemented R1 input control. | Next: begin R1 implementation planning |
| 2026-12-23 | [chatgpt] | R0 Learning | Set landmark 5 as pointer baseline; documented normalized pinch ratio, mirrored screen mapping, clamping, EMA baseline, One Euro equations, and DPI/mirroring edge cases. | Next: [claude] implement/verify R0 visual-only spike |
| 2026-12-23 | [claude] | SRS Review | Promoted hotkey stop & mirroring to P0; flagged pinch drift, unnormalized threshold, DPI scaling, LGPL check; reordered to R0 Spike first. | Next: [chatgpt] R0 math & concepts |
| 2026-12-23 | [chatgpt] | SRS v1 | Defined AIR Platform baseline (AIRCONTROL, AIRCONNECT, AIRASSIST), safety gate, and modular architecture. | Reviewed by [claude] |

### Quick Entry Template (copy & append at top of table)
<!--
| YYYY-MM-DD | [chatgpt] or [claude] | e.g. R0 Spike | 1–2 lines: what logic/code changed or got flagged | Next: what the other AI should focus on |
-->
