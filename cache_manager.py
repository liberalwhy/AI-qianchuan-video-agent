from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Optional

PROJECT_ROOT = Path(__file__).resolve().parent
STORAGE_DIR = PROJECT_ROOT / "storage"
VIDEOS_DIR = STORAGE_DIR / "videos"
FRAMES_DIR = STORAGE_DIR / "frames"
OCR_DIR = STORAGE_DIR / "ocr"
ASR_DIR = STORAGE_DIR / "asr"
ANALYSIS_DIR = STORAGE_DIR / "analysis"

for directory in [VIDEOS_DIR, FRAMES_DIR, OCR_DIR, ASR_DIR, ANALYSIS_DIR, STORAGE_DIR / "logs"]:
    directory.mkdir(parents=True, exist_ok=True)


def get_video_hash(video_path: str | Path) -> str:
    """Return a stable md5 hash for a local video file."""
    path = Path(video_path)
    if not path.exists() or not path.is_file():
        return ""

    md5 = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            md5.update(chunk)
    return md5.hexdigest()


def check_video_cached(video_id: str) -> Optional[Path]:
    candidates = list(VIDEOS_DIR.glob(f"{video_id}.*"))
    return candidates[0] if candidates else None


def check_frame_cached(video_id: str, frame_time: float) -> Optional[Path]:
    pattern = f"{video_id}_{frame_time:.1f}s.*"
    candidates = list(FRAMES_DIR.glob(pattern))
    return candidates[0] if candidates else None


def check_analysis_cached(video_id: str) -> Optional[Path]:
    path = ANALYSIS_DIR / f"{video_id}.json"
    return path if path.exists() else None


def save_analysis_result(video_id: str, result: Dict[str, Any]) -> Path:
    path = ANALYSIS_DIR / f"{video_id}.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_analysis_result(video_id: str) -> Dict[str, Any]:
    path = check_analysis_cached(video_id)
    if not path:
        return {}
    return json.loads(path.read_text(encoding="utf-8"))
