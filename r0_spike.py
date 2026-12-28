"""R0 spike: camera -> MediaPipe Hand Landmarker -> mirrored/clamped/EMA pointer math.
Computes a screen-space target and DRAWS it. Never touches the OS mouse."""

import argparse
import ctypes
import sys
import time
from collections import deque
from dataclasses import dataclass

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

POINTER_LANDMARK = 5          # INDEX_FINGER_MCP
MODEL_PATH = "models/hand_landmarker.task"   # downloaded, NOT committed


# ---- 1. DPI + screen size (runs FIRST, before any window or screen query) ----
def enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        hr = ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
        if hr not in (0, -2147024891):  # S_OK or E_ACCESSDENIED (already set)
            ctypes.windll.user32.SetProcessDPIAware()
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


def get_screen_size() -> tuple[int, int]:
    user32 = ctypes.windll.user32
    return int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1))


# ---- 2. Camera ----
def open_camera(index: int, backend: str, width: int, height: int) -> cv2.VideoCapture:
    backend_map = {
        "dshow": cv2.CAP_DSHOW,
        "msmf": cv2.CAP_MSMF,
    }
    api = backend_map.get(backend.lower())
    if api is None:
        raise ValueError(f"Unsupported backend: {backend!r} (expected 'dshow' or 'msmf')")

    cap = cv2.VideoCapture(index, api)
    if not cap.isOpened():
        cap.release()
        raise RuntimeError(f"Failed to open camera index={index} with backend={backend!r}")

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    return cap


def read_frame(cap: cv2.VideoCapture) -> np.ndarray | None:
    ok, frame = cap.read()
    if not ok or frame is None:
        return None
    # Single mirror point for R0; downstream code must not flip again.
    return cv2.flip(frame, 1)


# ---- 3. Detector ----
def create_landmarker(model_path: str) -> vision.HandLandmarker:
    base_options = mp_python.BaseOptions(model_asset_path=model_path)
    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    return vision.HandLandmarker.create_from_options(options)


def detect(landmarker: vision.HandLandmarker, frame_bgr: np.ndarray, timestamp_ms: int):
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)

    t0 = time.perf_counter()
    result = landmarker.detect_for_video(mp_image, timestamp_ms)
    infer_ms = (time.perf_counter() - t0) * 1000.0
    return result, infer_ms


def get_pointer_point(result) -> tuple[float, float] | None:
    if not result or not result.hand_landmarks:
        return None
    lm = result.hand_landmarks[0][POINTER_LANDMARK]
    return float(lm.x), float(lm.y)


# ---- 4. Pointer math (pure functions, no cv2, no mediapipe) ----
@dataclass
class ActiveArea:
    x_min: float = 0.2
    x_max: float = 0.8
    y_min: float = 0.2
    y_max: float = 0.8


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(val, hi))


def remap_active_area(nx: float, ny: float, area: ActiveArea) -> tuple[float, float]:
    span_x = max(area.x_max - area.x_min, 1e-6)
    span_y = max(area.y_max - area.y_min, 1e-6)
    rx = _clamp((nx - area.x_min) / span_x, 0.0, 1.0)
    ry = _clamp((ny - area.y_min) / span_y, 0.0, 1.0)
    return rx, ry


def to_screen(nx: float, ny: float, screen_w: int, screen_h: int) -> tuple[float, float]:
    sx = _clamp(nx * screen_w, 0.0, float(max(screen_w - 1, 0)))
    sy = _clamp(ny * screen_h, 0.0, float(max(screen_h - 1, 0)))
    return sx, sy


class EMA2D:
    """s = alpha * new + (1 - alpha) * s_prev, applied to x and y."""

    def __init__(self, alpha: float):
        if not (0.0 < alpha <= 1.0):
            raise ValueError("alpha must be in (0.0, 1.0]")
        self.alpha = alpha
        self._sx: float | None = None
        self._sy: float | None = None

    def update(self, x: float, y: float) -> tuple[float, float]:
        if self._sx is None or self._sy is None:
            self._sx, self._sy = x, y
        else:
            a = self.alpha
            self._sx = a * x + (1.0 - a) * self._sx
            self._sy = a * y + (1.0 - a) * self._sy
        return self._sx, self._sy

    def reset(self) -> None:
        self._sx = None
        self._sy = None


# ---- 5. Timing / stats ----
class FpsCounter:
    def __init__(self, window: int = 30):
        self._times: deque[float] = deque(maxlen=window)

    def tick(self) -> float:
        now = time.perf_counter()
        self._times.append(now)
        if len(self._times) < 2:
            return 0.0
        elapsed = self._times[-1] - self._times[0]
        return (len(self._times) - 1) / elapsed if elapsed > 0 else 0.0


class LatencyStats:
    def __init__(self, max_samples: int = 300, warmup: int = 30):
        self._samples: deque[float] = deque(maxlen=max_samples)
        self._warmup = warmup  # first inferences include model/delegate init; don't count them

    def add(self, ms: float) -> None:
        if self._warmup > 0:
            self._warmup -= 1
            return
        self._samples.append(ms)

    def summary(self) -> str:
        if not self._samples:
            return "mean=n/a p50=n/a p95=n/a"
        arr = np.array(self._samples, dtype=np.float64)
        mean = float(np.mean(arr))
        p50 = float(np.percentile(arr, 50))
        p95 = float(np.percentile(arr, 95))
        return f"mean={mean:.1f}ms p50={p50:.1f}ms p95={p95:.1f}ms"


# ---- 6. Drawing (display only) ----
def draw_overlay(frame, result, target_px, screen_size, fps, infer_ms) -> None:
    h, w = frame.shape[:2]
    sw, sh = screen_size

    if result and result.hand_landmarks:
        for hand in result.hand_landmarks:
            for idx, lm in enumerate(hand):
                px = int(_clamp(lm.x * w, 0, w - 1))
                py = int(_clamp(lm.y * h, 0, h - 1))
                radius = 6 if idx == POINTER_LANDMARK else 2
                color = (0, 255, 255) if idx == POINTER_LANDMARK else (0, 255, 0)
                cv2.circle(frame, (px, py), radius, color, -1)

    cv2.putText(
        frame,
        f"FPS: {fps:.1f} | Infer: {infer_ms:.1f}ms",
        (12, 28),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (255, 255, 255),
        2,
    )

    # Small minimap in top-right showing screen-space target
    map_w, map_h = 160, 90
    ox, oy = w - map_w - 12, 12
    cv2.rectangle(frame, (ox, oy), (ox + map_w, oy + map_h), (200, 200, 200), 1)
    if target_px is not None and sw > 0 and sh > 0:
        tx, ty = target_px
        mx = int(_clamp((tx / sw) * map_w, 0, map_w - 1))
        my = int(_clamp((ty / sh) * map_h, 0, map_h - 1))
        cv2.circle(frame, (ox + mx, oy + my), 5, (0, 0, 255), -1)


# ---- 7. Main loop ----
def parse_args():
    parser = argparse.ArgumentParser(description="AIR R0 hand-pointer spike")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--backend", type=str, default="msmf", choices=["dshow", "msmf"])
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--alpha", type=float, default=0.35)
    parser.add_argument("--model", type=str, default=MODEL_PATH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    enable_dpi_awareness()
    screen_w, screen_h = get_screen_size()

    # Build the detector first: if the model file is missing we fail before the camera is touched.
    landmarker = create_landmarker(args.model)
    cap = None
    try:
        cap = open_camera(args.camera, args.backend, args.width, args.height)
        print(
            f"[R0] backend={args.backend} camera={args.camera} "
            f"requested={args.width}x{args.height} "
            f"reported={cap.get(cv2.CAP_PROP_FRAME_WIDTH):.0f}x{cap.get(cv2.CAP_PROP_FRAME_HEIGHT):.0f} "
            f"screen={screen_w}x{screen_h}"
        )
        _run(args, cap, landmarker, screen_w, screen_h)
    finally:
        if cap is not None:
            cap.release()
        landmarker.close()
        cv2.destroyAllWindows()


def _run(args, cap, landmarker, screen_w: int, screen_h: int) -> None:
    area = ActiveArea()
    ema = EMA2D(alpha=args.alpha)
    fps_counter = FpsCounter()
    latency = LatencyStats()

    start_perf = time.perf_counter()
    last_ts_ms = -1
    frame_count = 0
    bad_reads = 0
    logged_shape = False

    while True:
        frame = read_frame(cap)
        if frame is None:
            bad_reads += 1
            if bad_reads >= 60:
                print("[R0] camera stopped delivering frames; exiting")
                break
            if cv2.waitKey(10) & 0xFF in (ord("q"), 27):
                break
            continue
        bad_reads = 0
        if not logged_shape:
            print(f"[R0] first frame shape (h,w,c) = {frame.shape}")
            logged_shape = True

        ts_ms = int((time.perf_counter() - start_perf) * 1000.0)
        if ts_ms <= last_ts_ms:
            ts_ms = last_ts_ms + 1
        last_ts_ms = ts_ms

        result, infer_ms = detect(landmarker, frame, ts_ms)
        latency.add(infer_ms)

        pt = get_pointer_point(result)
        if pt is not None:
            rx, ry = remap_active_area(pt[0], pt[1], area)
            sx, sy = to_screen(rx, ry, screen_w, screen_h)
            target_px = ema.update(sx, sy)
        else:
            ema.reset()
            target_px = None

        fps = fps_counter.tick()
        draw_overlay(frame, result, target_px, (screen_w, screen_h), fps, infer_ms)
        cv2.imshow("AIR R0 Spike", frame)

        frame_count += 1
        if frame_count % 60 == 0:
            print(f"[R0] fps={fps:.1f} {latency.summary()} screen=({screen_w}x{screen_h})")

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):
            break


if __name__ == "__main__":
    main()