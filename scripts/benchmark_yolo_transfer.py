"""실제 엔진/AVI에서 박스 일괄 CPU 전송의 동등성과 속도를 비교한다.

예: python scripts/benchmark_yolo_transfer.py --engine models/model.engine --video top.avi
추론 결과는 프레임마다 한 번만 생성하고 같은 결과를 기존/개선 방식으로 읽는다.
실제 결제 시간은 worker의 timing_ms와 별도 재생으로 확인한다.
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from crk_model.adapters.avi_frames import decode_avi  # noqa: E402
from crk_model.adapters.yolo_detector import UltralyticsEngineDetector  # noqa: E402
from crk_model.perception.detector import Detection  # noqa: E402


def legacy(boxes, hand):
    if boxes is None:
        return []
    out = []
    for box in boxes:
        cid = int(box.cls[0])
        coords = tuple(float(v) for v in box.xyxy[0])
        out.append(Detection(cid, float(box.conf[0]), cid == hand, coords))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", required=True)
    parser.add_argument("--video", required=True)
    parser.add_argument("--frames", type=int, default=150)
    parser.add_argument("--classes", type=int, nargs="*", default=None)
    parser.add_argument("--crop", choices=("center", "left"), default="center")
    args = parser.parse_args()
    if args.frames <= 0:
        parser.error("--frames must be positive")
    import torch  # Jetson runtime dependency

    detector = UltralyticsEngineDetector(args.engine)
    samples = {"legacy": [], "bulk": []}
    count_boxes = 0
    stream = decode_avi(args.video, crop=args.crop)
    try:
        for i, frame in enumerate(stream):
            if i >= args.frames:
                break
            result = detector._predict(frame.full, args.classes)[0]
            count_boxes += len(result.boxes) if result.boxes is not None else 0
            values = {}
            # 실행 순서를 번갈아 첫 GPU 동기화 및 캐시 효과를 편향하지 않는다.
            order = ("legacy", "bulk") if i % 2 == 0 else ("bulk", "legacy")
            for name in order:
                torch.cuda.synchronize()
                started = time.perf_counter()
                value = (legacy(result.boxes, detector._hand_class) if name == "legacy"
                         else detector._to_detections(result))
                torch.cuda.synchronize()
                samples[name].append((time.perf_counter() - started) * 1000)
                values[name] = value
            if values["legacy"] != values["bulk"]:
                raise RuntimeError(f"detection mismatch at frame {i}")
    finally:
        stream.close()
    n = len(samples["legacy"])
    if not n:
        raise RuntimeError("no frames")
    print(f"frames={n} boxes={count_boxes} detections_equal=true")
    for name in ("legacy", "bulk"):
        print(f"{name}: total_ms={sum(samples[name]):.2f} "
              f"mean_ms={statistics.mean(samples[name]):.3f}")
    print("Transfer comparison only; measure trigger and CLOSE latency on the device separately.")


if __name__ == "__main__":
    main()
