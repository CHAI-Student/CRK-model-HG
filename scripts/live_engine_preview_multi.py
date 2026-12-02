#!/usr/bin/env python3
"""Live TensorRT engine preview for Jetson camera validation.

This utility is intentionally separate from the FastAPI service (crk_model).
Run it on the Jetson Orin Nano Ubuntu 22.04 device to visually verify the
camera stream and the `.engine` model output with real-time bounding boxes
and labels.

Jetson CUDA/TensorRT 런타임 경로가 필요하면 이 스크립트를 실행하기 전에
`source scripts/jetson_env.sh`로 CUDA_HOME/LD_LIBRARY_PATH 등을 먼저 준비하라
(activate 훅으로 자동 적용되는 setup_jetson.sh를 이미 썼다면 생략 가능).

의존성 참고: 이 스크립트는 crk_model 패키지에 의존하지 않는 완전 독립
유틸이며, cv2/ultralytics를 직접 import한다. crk_model 코어의 "런타임
의존성 0" 원칙은 여기 적용되지 않는다 (Jetson 실기 육안 검증 전용 도구라는
예외).
"""

from __future__ import annotations

import argparse
import glob
import logging
import math
import shutil
import subprocess
import threading
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]

LOGGER = logging.getLogger("live_engine_preview")

def _run_batched_inference(
    model, infer_frames: list, args: argparse.Namespace, class_filter, batch_size: int
) -> list:
    """infer_frames를 batch_size 단위로 나눠 predict()를 호출한다.

    static batch 엔진(예: 고정 batch=4)을 카메라 수와 무관하게 쓰기 위한 우회책.
    마지막 청크가 batch_size보다 작으면 그 청크의 마지막 프레임을 복제해서
    패딩한다 (패딩 슬롯의 추론 결과는 버려지므로 값 자체는 중요하지 않음).
    입력 순서와 동일한 순서로 결과 리스트를 반환한다.
    """
    results: list = [None] * len(infer_frames)
    for start in range(0, len(infer_frames), batch_size):
        chunk = infer_frames[start : start + batch_size]
        pad = batch_size - len(chunk)
        batch = chunk + [chunk[-1]] * pad if pad else chunk

        out = model.predict(
            batch,
            imgsz=args.imgsz,
            conf=args.conf,
            device=args.device,
            half=True,
            max_det=args.max_det,
            classes=class_filter,
            verbose=False,
        )
        for offset in range(len(chunk)):
            results[start + offset] = out[offset]
    return results


def _build_csi_pipeline(sensor_id: int, width: int, height: int, fps: float) -> str:
    width = width if width > 0 else 1280
    height = height if height > 0 else 720
    fps = fps if fps > 0 else 30.0
    return (
        f"nvarguscamerasrc sensor-id={sensor_id} ! "
        f"video/x-raw(memory:NVMM),width={width},height={height},framerate={fps:g}/1 ! "
        "nvvidconv ! video/x-raw,format=BGRx ! videoconvert ! video/x-raw,format=BGR ! "
        # appsink의 max-buffers 기본값은 0(무제한)이라 drop=1만으로는 아무것도
        # 버려지지 않는다. max-buffers=1을 같이 줘야 최신 1장만 남고,
        # sync=false로 클럭 동기화 대기도 없앤다.
        "appsink drop=true max-buffers=1 sync=false"
    )


_LIVE_URL_PREFIXES = ("rtsp://", "rtsps://", "rtmp://", "http://", "https://", "udp://", "tcp://")


def _is_live_source(value: str) -> bool:
    """True for sources that keep producing frames in real time (cameras/streams).

    Live sources get a background grabber that keeps only the newest frame;
    video files are read synchronously so every frame is still processed.
    """
    text = value.strip()
    if text.startswith(("csi:", "gst:", "/dev/video")) or text.isdigit():
        return True
    return text.lower().startswith(_LIVE_URL_PREFIXES)


def _parse_source(
    value: str, width: int = 0, height: int = 0, fps: float = 0.0
) -> tuple[int | str, str | None]:
    """Parse the --source value.

    Returns a (source, forced_backend) tuple. forced_backend is None unless the
    source syntax implies a specific capture backend (e.g. csi:/gst: always
    need CAP_GSTREAMER regardless of --backend).
    """
    text = value.strip()

    if text.startswith("csi:"):
        sensor_id_text = text[len("csi:") :].strip()
        sensor_id = int(sensor_id_text) if sensor_id_text else 0
        return _build_csi_pipeline(sensor_id, width, height, fps), "gstreamer"

    if text.startswith("gst:"):
        return text[len("gst:") :], "gstreamer"

    if text.startswith("/dev/video"):
        return text, None

    if text.isdigit():
        return int(text), None

    return text, None


def _parse_classes(value: str | None) -> list[int] | None:
    if value is None or value.strip() == "":
        return None
    classes: list[int] = []
    for part in value.split(","):
        stripped = part.strip()
        if stripped:
            classes.append(int(stripped))
    return classes


def _compute_grid_dims(count: int) -> tuple[int, int]:
    """Return (rows, cols) for tiling `count` camera sources into a grid.

    Fewer than 4 sources -> a single row. 4 or more -> two rows, with the
    column count computed to fit every source (the last row is padded with
    blank tiles if it doesn't divide evenly, e.g. 5 sources -> 2x3 with one
    blank cell).
    """
    if count <= 0:
        return 1, 1
    rows = 1 if count < 4 else 2
    cols = math.ceil(count / rows)
    return rows, cols


def _list_video_devices() -> list[str]:
    return sorted(glob.glob("/dev/video*"))


def _run_v4l2_ctl_list_devices() -> str | None:
    if not shutil.which("v4l2-ctl"):
        return None
    try:
        result = subprocess.run(
            ["v4l2-ctl", "--list-devices"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return f"(v4l2-ctl --list-devices failed to run: {exc})"
    output = (result.stdout or "") + (result.stderr or "")
    return output.strip() or "(v4l2-ctl --list-devices returned no output)"


def _find_device_holders(device: str) -> str | None:
    """Return a human-readable description of processes holding `device` open.

    Tries `fuser` first, then falls back to `lsof`. Returns None if neither
    tool is available (caller should treat that as "skipped", not "free").
    """
    if shutil.which("fuser"):
        try:
            result = subprocess.run(
                ["fuser", device],
                capture_output=True,
                text=True,
                timeout=5,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        pids = (result.stdout or result.stderr or "").strip()
        return pids or ""

    if shutil.which("lsof"):
        try:
            result = subprocess.run(
                ["lsof", "-t", device],
                capture_output=True,
                text=True,
                timeout=5,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        pids = (result.stdout or "").strip().replace("\n", " ")
        return pids or ""

    return None


def _run_diagnostics(log: logging.Logger | None = None) -> list[str]:
    """Inspect /dev/video* devices and report what is holding them open.

    Runs without any heavy (cv2/ultralytics) imports so it is usable both as
    `--list-devices` before model load and as an automatic post-mortem after
    a failed capture open. Returns the discovered device paths.
    """
    log = log or LOGGER
    devices = _list_video_devices()

    if not devices:
        log.error(
            "no /dev/video* devices found — if this is a CSI camera "
            "(e.g. Jetson onboard camera), it cannot be opened by V4L2 index/path. "
            "Use the nvarguscamerasrc GStreamer pipeline instead, e.g. "
            "--source csi:0 (see README troubleshooting section)."
        )
        return devices

    log.info("found /dev/video* devices: %s", ", ".join(devices))
    log.info(
        "hint: USB cameras usually expose 2 device nodes per camera "
        "(one for video capture, one for metadata) — the odd-numbered node "
        "(e.g. /dev/video1) is often the metadata node and cannot be opened "
        "as a capture source."
    )

    v4l2_ctl_output = _run_v4l2_ctl_list_devices()
    if v4l2_ctl_output is None:
        log.info("v4l2-ctl not found in PATH; skipping `v4l2-ctl --list-devices`.")
    else:
        log.info("v4l2-ctl --list-devices:\n%s", v4l2_ctl_output)

    any_holder_tool = shutil.which("fuser") or shutil.which("lsof")
    if not any_holder_tool:
        log.info("neither fuser nor lsof found in PATH; skipping device-occupancy check.")
    else:
        for device in devices:
            holders = _find_device_holders(device)
            if holders is None:
                continue
            if holders:
                log.warning(
                    "%s is held open by pid(s): %s — "
                    "다른 프로세스(카메라 캡처 서비스로 추정)가 장치를 점유 중 — "
                    "프리뷰 전에 해당 서비스를 중지하거나 사용하지 않는 장치를 지정하세요.",
                    device,
                    holders,
                )
            else:
                log.info("%s is not currently held open by any process.", device)

    return devices


def _print_open_failure_help(source_value: str, args: argparse.Namespace) -> None:
    LOGGER.error(
        "camera/video source could not be opened source=%s backend=%s",
        source_value,
        args.backend,
    )
    devices = _run_diagnostics()

    model_hint = args.model
    example_lines = []
    if devices:
        first = devices[0]
        example_lines.append(
            f"  python scripts/live_engine_preview.py --model {model_hint} "
            f"--source {first} --backend v4l2"
        )
    else:
        example_lines.append(
            f"  python scripts/live_engine_preview.py --model {model_hint} "
            "--source /dev/video1 --backend v4l2"
        )
    example_lines.append(
        f"  python scripts/live_engine_preview.py --model {model_hint} --source csi:0"
    )
    example_lines.append(
        f"  python scripts/live_engine_preview.py --model {model_hint} "
        "--source 'gst:<custom gstreamer pipeline>'"
    )
    LOGGER.error("try one of the following commands:\n%s", "\n".join(example_lines))


def _open_capture(source_value: str, args: argparse.Namespace) -> cv2.VideoCapture:
    source, forced_backend = _parse_source(source_value, args.width, args.height, args.fps)
    backend = forced_backend or args.backend

    if backend == "gstreamer":
        capture = cv2.VideoCapture(source, cv2.CAP_GSTREAMER)
    elif backend == "v4l2":
        capture = cv2.VideoCapture(source, cv2.CAP_V4L2)
    elif backend == "ffmpeg":
        capture = cv2.VideoCapture(source, cv2.CAP_FFMPEG)
    elif isinstance(source, int):
        capture = cv2.VideoCapture(source, cv2.CAP_V4L2)
    elif isinstance(source, str) and source.startswith("/dev/video"):
        capture = cv2.VideoCapture(source, cv2.CAP_V4L2)
    else:
        capture = cv2.VideoCapture(source)

    if isinstance(source, int) or (isinstance(source, str) and source.startswith("/dev/video")):
        # FOURCC는 해상도보다 먼저 설정해야 드라이버가 해당 포맷 기준으로 협상한다.
        if args.fourcc:
            capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*args.fourcc))
        if args.width > 0:
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
        if args.height > 0:
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
        if args.fps > 0:
            capture.set(cv2.CAP_PROP_FPS, args.fps)

    return capture


def _draw_overlay(frame, lines: Iterable[str]) -> None:
    y = 24
    for line in lines:
        cv2.putText(
            frame,
            line,
            (10, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 0, 0),
            4,
            cv2.LINE_AA,
        )
        cv2.putText(
            frame,
            line,
            (10, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
        y += 24


class FrameGrabber:
    """Reads one capture source and hands out only its newest frame.

    Live sources (V4L2 / CSI / GStreamer / RTSP) are drained continuously by a
    background thread. When the main loop (inference + drawing + display) is
    slower than the camera, frames that were never consumed are overwritten
    instead of piling up in the V4L2 driver ring buffer or GStreamer/FFmpeg
    queue. That pile-up is what made the preview fall further and further
    behind reality ("buffering").

    Non-live sources (video files), or every source with
    --no-threaded-capture, are read synchronously in the caller's thread so
    every frame is processed in order (the original behaviour).
    """

    def __init__(
        self,
        label: str,
        capture: "cv2.VideoCapture",
        live: bool,
        notify: threading.Event,
        stall_timeout_s: float = 3.0,
        sync_max_failures: int = 15,
    ):
        self.label = label
        self.capture = capture
        self.live = live
        self.alive = True
        self._notify = notify
        self._stall_timeout_s = stall_timeout_s
        self._sync_max_failures = sync_max_failures
        self._sync_failures = 0
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._frame = None
        self._seq = 0
        self._ts = 0.0

    def start(self) -> None:
        if self.live and self._thread is None:
            self._thread = threading.Thread(
                target=self._run, name=f"grab[{self.label}]", daemon=True
            )
            self._thread.start()

    def _run(self) -> None:
        last_ok = time.monotonic()
        warned = False
        while not self._stop.is_set():
            ok, frame = self.capture.read()
            now = time.monotonic()
            if not ok or frame is None:
                if not warned:
                    LOGGER.warning("source=%s returned no frame; retrying", self.label)
                    warned = True
                if now - last_ok > self._stall_timeout_s:
                    LOGGER.error(
                        "source=%s delivered no frame for %.1fs; giving up on it",
                        self.label,
                        now - last_ok,
                    )
                    self.alive = False
                    self._notify.set()
                    return
                time.sleep(0.01)
                continue

            if warned:
                LOGGER.info("source=%s recovered", self.label)
                warned = False
            last_ok = now
            with self._lock:
                self._frame = frame
                self._seq += 1
                self._ts = now
            self._notify.set()

    def read(self, after_seq: int):
        """Return (seq, frame, capture_ts) newer than `after_seq`, or None.

        For live sources this never blocks: None just means the camera has not
        produced a new frame since the last call.
        """
        if self.live:
            with self._lock:
                if self._frame is None or self._seq <= after_seq:
                    return None
                return self._seq, self._frame, self._ts

        if not self.alive:
            return None
        ok, frame = self.capture.read()
        if not ok or frame is None:
            self._sync_failures += 1
            if self._sync_failures >= self._sync_max_failures:
                self.alive = False
            return None
        self._sync_failures = 0
        self._seq += 1
        return self._seq, frame, time.monotonic()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            if self._thread.is_alive():
                LOGGER.warning("grabber for source=%s did not stop in time", self.label)
        self.capture.release()


@dataclass
class CameraStream:
    """Per-source state kept across loop iterations.

    `last_frame` lets a camera with no new frame this cycle (or a transient
    read failure) reuse its most recent annotated tile instead of blacking
    out (or aborting) the whole grid for the other cameras.
    """

    label: str
    grabber: FrameGrabber
    last_frame: "object | None" = field(default=None, repr=False)
    last_seq: int = 0
    skipped: int = 0


def _blank_tile(width: int, height: int, message: str):
    tile = _np.zeros((height, width, 3), dtype=_np.uint8)
    _draw_overlay(tile, [message])
    return tile


def _assemble_grid(tiles: list, rows: int, cols: int, tile_width: int, tile_height: int):
    """Stack per-camera tiles into a single rows x cols grid image.

    Pads with blank tiles if `tiles` doesn't evenly fill rows * cols (e.g.
    5 sources in a 2x3 grid leaves 1 blank cell in the last row).
    """
    padded = list(tiles)
    while len(padded) < rows * cols:
        padded.append(_blank_tile(tile_width, tile_height, ""))

    row_images = [
        cv2.hconcat(padded[r * cols : (r + 1) * cols]) for r in range(rows)
    ]
    return cv2.vconcat(row_images)


def _opencv_gui_available() -> bool:
    try:
        build_info = cv2.getBuildInformation()
    except Exception:
        return False

    for line in build_info.splitlines():
        if line.strip().startswith("GUI:"):
            return "NONE" not in line.upper()
    return False


def _resolve_display_backend(args: argparse.Namespace) -> str:
    if args.no_display:
        return "none"
    if args.display_backend != "auto":
        if args.display_backend == "ffplay" and not shutil.which("ffplay"):
            LOGGER.error("ffplay was requested but was not found in PATH.")
            return "none"
        return args.display_backend
    if _opencv_gui_available():
        return "opencv"
    if shutil.which("ffplay"):
        LOGGER.warning("OpenCV GUI backend is unavailable; using ffplay display backend.")
        return "ffplay"
    LOGGER.warning(
        "OpenCV GUI backend is unavailable and ffplay was not found; disabling live display."
    )
    return "none"


class PreviewDisplay:
    def __init__(self, backend: str, window_name: str, fps: float):
        self.backend = backend
        self.window_name = window_name
        self.fps = max(fps, 1.0)
        self._ffplay: subprocess.Popen[bytes] | None = None
        self._frame_shape: tuple[int, int, int] | None = None

    def show(self, frame) -> bool:
        if self.backend == "none":
            return True
        if self.backend == "opencv":
            return self._show_opencv(frame)
        if self.backend == "ffplay":
            return self._show_ffplay(frame)
        raise RuntimeError(f"Unsupported display backend: {self.backend}")

    def pump(self) -> bool:
        """Keep the window responsive on cycles with no new grid to show."""
        if self.backend == "opencv":
            try:
                key = cv2.waitKey(1) & 0xFF
            except cv2.error:
                return False
            return key not in (27, ord("q"))
        if self.backend == "ffplay":
            return self._ffplay is None or self._ffplay.poll() is None
        return True

    def close(self) -> None:
        if self._ffplay is not None:
            if self._ffplay.stdin is not None:
                try:
                    self._ffplay.stdin.close()
                except OSError:
                    pass
            try:
                self._ffplay.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self._ffplay.terminate()
            self._ffplay = None

        if self.backend == "opencv":
            try:
                cv2.destroyAllWindows()
            except cv2.error:
                pass

    def _show_opencv(self, frame) -> bool:
        try:
            cv2.imshow(self.window_name, frame)
            key = cv2.waitKey(1) & 0xFF
            return key not in (27, ord("q"))
        except cv2.error as exc:
            LOGGER.error("OpenCV display failed: %s", exc)
            return False

    def _show_ffplay(self, frame) -> bool:
        if self._ffplay is None:
            self._start_ffplay(frame.shape)

        if self._frame_shape != frame.shape:
            LOGGER.error(
                "Frame size changed from %s to %s; ffplay rawvideo cannot resize mid-stream.",
                self._frame_shape,
                frame.shape,
            )
            return False

        if self._ffplay is None or self._ffplay.stdin is None:
            return False
        if self._ffplay.poll() is not None:
            LOGGER.info("ffplay window closed")
            return False

        try:
            if not frame.flags["C_CONTIGUOUS"]:
                frame = frame.copy()
            self._ffplay.stdin.write(frame.tobytes())
            self._ffplay.stdin.flush()
            return True
        except (BrokenPipeError, OSError):
            LOGGER.info("ffplay pipe closed")
            return False

    def _start_ffplay(self, frame_shape) -> None:
        height, width = frame_shape[:2]
        self._frame_shape = frame_shape
        # ffplay는 rawvideo 입력의 타임스탬프를 -framerate 기준으로 매긴다.
        # 실제 도착 속도가 선언값보다 빠르면(예: 카메라가 --fps를 무시하고 30fps로
        # 나오는데 --fps 15) ffplay가 선언 속도로 재생하느라 큐가 계속 쌓여 지연이
        # 커진다. 선언값을 실제 루프 속도보다 항상 높게 잡아 "도착 즉시 표시"가
        # 되게 하고, -framedrop이 밀린 프레임을 버리게 한다.
        declared_fps = max(self.fps, 240.0)
        command = [
            "ffplay",
            "-hide_banner",
            "-loglevel",
            "warning",
            "-fflags",
            "nobuffer",
            "-flags",
            "low_delay",
            "-probesize",
            "32",
            "-analyzeduration",
            "0",
            "-framedrop",
            "-sync",
            "ext",
            "-window_title",
            self.window_name,
            "-f",
            "rawvideo",
            "-pixel_format",
            "bgr24",
            "-video_size",
            f"{width}x{height}",
            "-framerate",
            f"{declared_fps:g}",
            "-i",
            "-",
        ]
        LOGGER.info("starting ffplay display width=%s height=%s fps=%s", width, height, self.fps)
        try:
            self._ffplay = subprocess.Popen(command, stdin=subprocess.PIPE)
        except FileNotFoundError:
            LOGGER.error("ffplay was not found in PATH.")
            self._ffplay = None


def _create_writer(path: str, fps: float, frame_shape) -> cv2.VideoWriter:
    height, width = frame_shape[:2]
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(output), fourcc, fps, (width, height))
    if not writer.isOpened():
        raise RuntimeError(f"Could not open video writer: {output}")
    return writer


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Preview a TensorRT .engine model on a live Jetson camera feed.",
    )
    parser.add_argument(
        "--model",
        default="models/set9_doorfas_0323_imbal.engine",
        help="Path to TensorRT .engine file.",
    )
    parser.add_argument(
        "--source",
        nargs="+",
        default=["0"],
        help=(
            "One or more sources, space-separated (e.g. --source 0 2 4 6 8 10). "
            "Each entry accepts: camera index (e.g. 0), /dev/videoN path, video "
            "file path, RTSP URL, csi:N for a Jetson CSI sensor (nvarguscamerasrc), "
            "or gst:<pipeline> for a custom GStreamer pipeline. With more than one "
            "source, frames are tiled into a single preview grid — fewer than 4 "
            "sources uses 1 row, 4 or more uses 2 rows."
        ),
    )
    parser.add_argument(
        "--batch",
        type=int,
        default=4,
        help=(
            "Static-batch TensorRT engine의 고정 batch 차원. 카메라 프레임을 이 "
            "크기 단위로 묶어서 추론한다 (부족분은 청크 내 마지막 프레임을 복제해 "
            "패딩). 반드시 엔진 export 시점의 batch와 일치해야 함 — 이번 에러 "
            "메시지 기준 4."
        ),
    )
    parser.add_argument(
        "--fourcc",
        default=None,
        help=(
            "Optional V4L2 pixel format for camera-index / /dev/videoN sources, "
            "e.g. MJPG. USB 카메라 여러 대를 한 허브/컨트롤러에 물렸을 때 YUYV "
            "대역폭이 부족해 프레임이 끊기면 MJPG로 바꿔 보라."
        ),
    )
    parser.add_argument(
        "--no-threaded-capture",
        action="store_true",
        help=(
            "Read every source synchronously in the main loop (old behaviour). "
            "Frames then queue up in the driver while inference runs, so the "
            "preview lags behind reality; only useful for A/B comparison."
        ),
    )
    parser.add_argument(
        "--backend", choices=["auto", "v4l2", "gstreamer", "ffmpeg"], default="auto"
    )
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--fps", type=float, default=30.0)
    parser.add_argument("--imgsz", type=int, default=480)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--device", default="0")
    parser.add_argument("--max-det", type=int, default=20)
    parser.add_argument(
        "--classes", default=None, help="Optional comma-separated YOLO class IDs."
    )
    parser.add_argument(
        "--crop-width",
        type=int,
        default=480,
        help="Match service inference crop width (center-crop); 0 disables crop.",
    )
    parser.add_argument("--window-name", default="CRK TensorRT Preview")
    parser.add_argument(
        "--record", default=None, help="Optional MP4 output path for annotated preview."
    )
    parser.add_argument(
        "--display-backend", choices=["auto", "opencv", "ffplay", "none"], default="auto"
    )
    parser.add_argument(
        "--no-display",
        action="store_true",
        help="Alias for --display-backend none; useful with --record.",
    )
    parser.add_argument(
        "--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"]
    )
    parser.add_argument(
        "--list-devices",
        action="store_true",
        help=(
            "Run camera preflight diagnostics (list /dev/video* devices, "
            "v4l2-ctl info, and which processes hold them open), then exit "
            "without loading the model. Does not require cv2/ultralytics."
        ),
    )
    args = parser.parse_args()
    if args.fourcc is not None and len(args.fourcc) != 4:
        parser.error(f"--fourcc must be exactly 4 characters (e.g. MJPG), got {args.fourcc!r}")
    return args


def main() -> int:
    args = parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level), format="%(levelname)s %(message)s")

    if args.list_devices:
        # Preflight diagnostics only: no cv2/ultralytics import, no model load.
        devices = _run_diagnostics()
        return 0 if devices else 1

    model_path = Path(args.model)
    if not model_path.is_absolute():
        model_path = ROOT_DIR / model_path
    if model_path.suffix != ".engine":
        LOGGER.error("This preview tool is for TensorRT .engine files, got: %s", model_path)
        return 2
    if not model_path.exists():
        LOGGER.error("TensorRT engine not found: %s", model_path)
        return 2

    # Heavy imports are deferred past argparse/path validation so `--help`
    # (and early argument errors) work without cv2/ultralytics installed
    # (e.g. when sanity-checking the CLI off-device).
    global cv2, YOLO, _np
    import cv2  # noqa: PLC0415
    import numpy as _np  # noqa: PLC0415
    from ultralytics import YOLO  # noqa: PLC0415

    LOGGER.info(
        "loading TensorRT engine path=%s device=%s imgsz=%s", model_path, args.device, args.imgsz
    )
    model = YOLO(str(model_path))
    LOGGER.info("engine loaded classes=%s", len(getattr(model, "names", {}) or {}))

    # 어느 카메라든 새 프레임이 들어오면 set되는 공용 이벤트. 메인 루프는 새
    # 프레임이 없을 때 같은 프레임을 다시 추론하지 않고 여기서 기다린다.
    new_frame_event = threading.Event()
    streams: list[CameraStream] = []
    for source_value in args.source:
        capture = _open_capture(source_value, args)
        if not capture.isOpened():
            _print_open_failure_help(source_value, args)
            capture.release()
            continue
        live = _is_live_source(source_value) and not args.no_threaded_capture
        grabber = FrameGrabber(source_value, capture, live, new_frame_event)
        streams.append(CameraStream(label=source_value, grabber=grabber))
        LOGGER.info(
            "opened source=%s capture=%s",
            source_value,
            "threaded/latest-frame" if live else "synchronous",
        )

    if not streams:
        LOGGER.error("no camera/video sources could be opened; aborting.")
        return 2

    if len(streams) < len(args.source):
        LOGGER.warning(
            "opened %d/%d requested sources; continuing preview with the ones "
            "that succeeded.",
            len(streams),
            len(args.source),
        )

    grid_rows, grid_cols = _compute_grid_dims(len(streams))
    tile_width = args.width if args.width > 0 else 640
    tile_height = args.height if args.height > 0 else 480
    LOGGER.info(
        "tiling %d camera(s) into a %dx%d grid (tile size %dx%d)",
        len(streams),
        grid_rows,
        grid_cols,
        tile_width,
        tile_height,
    )

    class_filter = _parse_classes(args.classes)
    writer = None
    display_backend = _resolve_display_backend(args)
    display = PreviewDisplay(display_backend, args.window_name, args.fps)
    if display_backend == "opencv":
        quit_hint = "press q or ESC to quit"
    elif display_backend == "ffplay":
        quit_hint = "close ffplay window or Ctrl+C to quit"
    else:
        quit_hint = "display disabled; Ctrl+C to quit"
    fps_ema = 0.0
    infer_ms_ema = 0.0
    last_grid_time: float | None = None
    frame_count = 0

    for stream in streams:
        stream.grabber.start()

    try:
        while True:
            if not any(stream.grabber.alive for stream in streams):
                LOGGER.warning(
                    "all %d source(s) stopped delivering frames after %s grid frames",
                    len(streams),
                    frame_count,
                )
                break

            # 동기 소스(동영상 파일 등)가 하나라도 살아있으면 매 사이클 바로 읽으면
            # 되므로 기다리지 않는다. 전부 라이브 소스면 새 프레임이 올 때까지
            # 대기 (timeout은 창 이벤트 처리를 위한 상한).
            if not any(s.grabber.alive and not s.grabber.live for s in streams):
                new_frame_event.wait(timeout=0.1)
            new_frame_event.clear()

            # --- 1단계: 각 카메라의 "가장 최신" 프레임만 가져오기 ---
            live_indices: list[int] = []
            infer_frames: list = []
            capture_times: list[float] = []

            for idx, stream in enumerate(streams):
                got = stream.grabber.read(stream.last_seq)
                if got is None:
                    continue  # 새 프레임 없음 → 이전 타일 재사용
                seq, frame, captured_at = got
                if stream.last_seq:
                    stream.skipped += seq - stream.last_seq - 1
                stream.last_seq = seq

                if args.crop_width > 0 and frame.shape[1] > args.crop_width:
                    x0 = (frame.shape[1] - args.crop_width) // 2
                    infer_frame = frame[:, x0 : x0 + args.crop_width]
                else:
                    infer_frame = frame

                live_indices.append(idx)
                infer_frames.append(infer_frame)
                capture_times.append(captured_at)

            if not infer_frames:
                if not display.pump():
                    break
                continue

            # --- 2단계: 새 프레임만 모아서 batch_size 단위로 배치 추론 ---
            error_tiles: dict[int, object] = {}
            infer_start = time.perf_counter()
            try:
                batched_results = _run_batched_inference(
                    model, infer_frames, args, class_filter, args.batch
                )
            except Exception:
                LOGGER.exception(
                    "batched inference failed for %d frame(s); "
                    "falling back to last-known tiles for this cycle",
                    len(infer_frames),
                )
                batched_results = [None] * len(infer_frames)
            infer_ms = (time.perf_counter() - infer_start) * 1000.0
            infer_ms_ema = infer_ms if infer_ms_ema == 0.0 else (infer_ms_ema * 0.9 + infer_ms * 0.1)

            for idx, result, captured_at in zip(live_indices, batched_results, capture_times):
                stream = streams[idx]
                if result is None:
                    if stream.last_frame is None:
                        error_tiles[idx] = _blank_tile(
                            tile_width, tile_height, f"{stream.label}: INFER ERROR"
                        )
                    continue

                annotated = result.plot()
                detections = (
                    len(result.boxes) if getattr(result, "boxes", None) is not None else 0
                )
                # age = 프레임을 카메라에서 읽은 시점 → 화면에 그리는 시점까지의 지연.
                # 버퍼링이 남아 있으면 이 값이 계속 커진다.
                age_ms = (time.monotonic() - captured_at) * 1000.0
                _draw_overlay(annotated, [f"{stream.label} det={detections} age={age_ms:.0f}ms"])
                if annotated.shape[1] != tile_width or annotated.shape[0] != tile_height:
                    annotated = cv2.resize(annotated, (tile_width, tile_height))

                stream.last_frame = annotated

            tiles: list = []
            for idx, stream in enumerate(streams):
                if idx in error_tiles:
                    tiles.append(error_tiles[idx])
                elif stream.last_frame is not None:
                    tiles.append(stream.last_frame)
                else:
                    status = "NO SIGNAL" if not stream.grabber.alive else "WAITING"
                    tiles.append(_blank_tile(tile_width, tile_height, f"{stream.label}: {status}"))

            # fps는 화면이 실제로 갱신되는 속도(추론 + 그리기 + 표시 포함)로 계산.
            now = time.perf_counter()
            if last_grid_time is not None:
                current_fps = 1.0 / max(now - last_grid_time, 1e-6)
                fps_ema = current_fps if fps_ema == 0.0 else (fps_ema * 0.9 + current_fps * 0.1)
            last_grid_time = now

            grid = _assemble_grid(tiles, grid_rows, grid_cols, tile_width, tile_height)
            _draw_overlay(
                grid,
                [
                    f"model={model_path.name} cams={len(streams)} "
                    f"fps={fps_ema:.1f} infer={infer_ms_ema:.0f}ms",
                    quit_hint,
                ],
            )

            if writer is None and args.record:
                writer = _create_writer(args.record, max(args.fps, 1.0), grid.shape)
            if writer is not None:
                writer.write(grid)

            if not display.show(grid):
                break

            frame_count += 1
    except KeyboardInterrupt:
        LOGGER.info("interrupted by user")
    finally:
        for stream in streams:
            stream.grabber.stop()
        if writer is not None:
            writer.release()
        display.close()

    LOGGER.info("preview stopped frames=%s", frame_count)
    skipped = {s.label: s.skipped for s in streams if s.grabber.live}
    if skipped:
        LOGGER.info(
            "camera frames skipped to stay real-time (inference slower than camera): %s",
            ", ".join(f"{label}={count}" for label, count in skipped.items()),
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
