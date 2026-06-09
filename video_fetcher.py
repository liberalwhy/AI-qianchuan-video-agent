from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import urlparse

import requests

from cache_manager import VIDEOS_DIR, check_video_cached

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
}


def _looks_like_local_path(url_or_path: str) -> bool:
    if not url_or_path:
        return False
    parsed = urlparse(url_or_path)
    return parsed.scheme == "" and Path(url_or_path).exists()


def inspect_video_url(url: str, timeout: int = 8) -> Dict[str, object]:
    """Inspect whether a URL can likely be downloaded as a video.

    This function does not attempt to bypass platform login, anti-hotlinking,
    encryption, or copyright controls. It only supports legitimate downloadable
    direct links or public m3u8 streams.
    """
    if not url or not str(url).strip():
        return {"can_download": False, "type": "empty", "reason": "链接为空"}

    url = str(url).strip()

    if _looks_like_local_path(url):
        return {"can_download": True, "type": "local_file", "reason": "本地文件存在"}

    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return {"can_download": False, "type": "unsupported", "reason": "仅支持 http/https 链接或本地路径"}

    if ".m3u8" in url.lower():
        return {"can_download": True, "type": "m3u8", "reason": "检测到 m3u8 视频流，需用 FFmpeg 下载"}

    if url.lower().split("?")[0].endswith((".mp4", ".mov", ".m4v", ".webm")):
        return {"can_download": True, "type": "direct_video", "reason": "检测到常见视频文件后缀"}

    try:
        # Some CDNs do not support HEAD, so use a streamed GET and avoid full download.
        response = requests.get(url, headers=DEFAULT_HEADERS, stream=True, timeout=timeout, allow_redirects=True)
        status = response.status_code
        content_type = response.headers.get("Content-Type", "").lower()
        response.close()

        if status in {401, 403}:
            return {"can_download": False, "type": "permission", "reason": "链接需要登录态、权限校验或存在防盗链"}
        if status == 404:
            return {"can_download": False, "type": "expired", "reason": "链接失效或资源不存在"}
        if "video" in content_type or "octet-stream" in content_type:
            return {"can_download": True, "type": "direct_video", "reason": f"Content-Type={content_type}"}
        if "text/html" in content_type:
            return {"can_download": False, "type": "not_video", "reason": "链接返回网页，不是视频源文件"}
        return {"can_download": False, "type": "unknown", "reason": f"未知资源类型：{content_type or status}"}
    except Exception as exc:
        return {"can_download": False, "type": "request_error", "reason": str(exc)}


def download_direct_video(url: str, output_path: str | Path, timeout: int = 90) -> str:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, headers=DEFAULT_HEADERS, stream=True, timeout=timeout) as response:
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "").lower()
        if "text/html" in content_type:
            raise ValueError("当前链接返回网页，不是可下载的视频文件")
        with open(output_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
    return str(output_path)


def download_m3u8_video(m3u8_url: str, output_path: str | Path) -> str:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    command = ["ffmpeg", "-y", "-i", m3u8_url, "-c", "copy", str(output_path)]
    subprocess.run(command, check=True)
    return str(output_path)


def fetch_video(video_id: str, source_url: str, force: bool = False) -> Dict[str, object]:
    cached = check_video_cached(video_id)
    if cached and not force:
        return {
            "success": True,
            "video_id": video_id,
            "path": str(cached),
            "status": "cached",
            "reason": "已存在缓存，无需重复下载",
        }

    info = inspect_video_url(source_url)
    if not info.get("can_download"):
        return {
            "success": False,
            "video_id": video_id,
            "status": "failed",
            "reason": info.get("reason", "无法下载"),
            "suggestion": "请改用公司素材库链接、官方 API 素材地址，或手动上传原始视频文件。",
        }

    try:
        if info.get("type") == "local_file":
            return {"success": True, "video_id": video_id, "path": source_url, "status": "local", "reason": "本地文件可用"}
        output_path = VIDEOS_DIR / f"{video_id}.mp4"
        if info.get("type") == "m3u8":
            path = download_m3u8_video(source_url, output_path)
        else:
            path = download_direct_video(source_url, output_path)
        return {"success": True, "video_id": video_id, "path": path, "status": "success", "reason": "视频获取成功"}
    except Exception as exc:
        return {
            "success": False,
            "video_id": video_id,
            "status": "failed",
            "reason": str(exc),
            "suggestion": "请检查链接权限和有效期，或改用内部素材库/手动上传。",
        }


def check_cache(video_id: str) -> Optional[str]:
    cached = check_video_cached(video_id)
    return str(cached) if cached else None
