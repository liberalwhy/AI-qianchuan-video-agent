from __future__ import annotations

from pathlib import Path
from typing import Dict, List

try:
    import cv2
except Exception:  # Streamlit Cloud/OpenCV dependency fallback
    cv2 = None

PROJECT_ROOT = Path(__file__).resolve().parent
FRAMES_DIR = PROJECT_ROOT / "storage" / "frames"
FRAMES_DIR.mkdir(parents=True, exist_ok=True)


def _ensure_cv2_available() -> None:
    """Raise a clear message when OpenCV is not available in the runtime."""
    if cv2 is None:
        raise ImportError(
            "当前部署环境无法加载 OpenCV。请确认 requirements.txt 中使用的是 "
            "opencv-python-headless，并在 runtime.txt 中指定 python-3.11 或 python-3.12。"
        )


def get_video_fps(video_path: str | Path) -> float:
    _ensure_cv2_available()
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError(f"无法打开视频文件：{video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 0
    cap.release()
    return float(fps or 0)


def get_video_duration(video_path: str | Path) -> float:
    _ensure_cv2_available()
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError(f"无法打开视频文件：{video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 0
    frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    cap.release()
    if fps <= 0:
        return 0.0
    return float(frame_count / fps)


def generate_frame_paths(video_id: str, frame_times: List[float], output_dir: str | Path = FRAMES_DIR) -> Dict[float, Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    return {round(t, 1): output_dir / f"{video_id}_{t:.1f}s.jpg" for t in frame_times}


def capture_frame_at_second(video_path: str | Path, second: float, output_path: str | Path) -> str:
    """Capture one frame at the target second with OpenCV."""
    _ensure_cv2_available()

    video_path = Path(video_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not video_path.exists():
        raise FileNotFoundError(f"视频文件不存在：{video_path}")

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError(f"无法打开视频文件：{video_path}")

    duration = get_video_duration(video_path)
    second = max(0.0, min(float(second), max(duration - 0.05, 0.0)))
    cap.set(cv2.CAP_PROP_POS_MSEC, second * 1000)
    success, frame = cap.read()
    cap.release()

    if not success or frame is None:
        raise ValueError(f"无法读取 {second:.1f}s 处的视频帧")

    ok = cv2.imwrite(str(output_path), frame)
    if not ok:
        raise ValueError(f"关键帧保存失败：{output_path}")
    return str(output_path)


def capture_peak_window(video_path: str | Path, peak_second: float, video_id: str, output_dir: str | Path = FRAMES_DIR) -> List[str]:
    """Capture frames around the click peak: -1s, -0.5s, peak, +0.5s, +1s."""
    _ensure_cv2_available()

    offsets = [-1.0, -0.5, 0.0, 0.5, 1.0]
    duration = get_video_duration(video_path)
    seconds = [max(0.0, min(float(peak_second) + offset, max(duration - 0.05, 0.0))) for offset in offsets]
    frame_paths = generate_frame_paths(video_id, seconds, output_dir)

    outputs = []
    for second in seconds:
        path = frame_paths[round(second, 1)]
        outputs.append(capture_frame_at_second(video_path, second, path))
    return outputs
