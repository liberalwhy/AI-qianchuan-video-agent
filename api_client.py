from __future__ import annotations

from pathlib import Path
from typing import Dict

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent
SAMPLE_DATA_DIR = PROJECT_ROOT / "sample_data"


class QianchuanApiClient:
    """Reserved client for future Qianchuan / Ocean Engine API integration.

    Do not place API keys in source code. Future versions should read tokens from
    environment variables, Streamlit secrets, or an enterprise secret manager.
    """

    def __init__(self, app_id: str | None = None, app_secret: str | None = None, access_token: str | None = None):
        self.app_id = app_id
        self.app_secret = app_secret
        self.access_token = access_token

    def get_access_token(self) -> str:
        raise NotImplementedError("请在接入真实 API 时实现 access_token 获取逻辑。")

    def get_advertiser_list(self) -> pd.DataFrame:
        raise NotImplementedError

    def get_campaigns(self) -> pd.DataFrame:
        raise NotImplementedError

    def get_creatives(self) -> pd.DataFrame:
        raise NotImplementedError

    def get_materials(self) -> pd.DataFrame:
        raise NotImplementedError

    def get_report_data(self) -> pd.DataFrame:
        raise NotImplementedError

    def get_video_material_url(self, material_id: str) -> str:
        raise NotImplementedError

    def sync_daily_data(self) -> Dict[str, pd.DataFrame]:
        raise NotImplementedError


class MockQianchuanApiClient:
    """Mock client for the first local demo version."""

    def __init__(self, sample_dir: str | Path = SAMPLE_DATA_DIR):
        self.sample_dir = Path(sample_dir)

    def _read(self, name: str) -> pd.DataFrame:
        return pd.read_csv(self.sample_dir / name)

    def get_campaigns(self) -> pd.DataFrame:
        return self._read("video_campaign_metrics.csv")[["campaign_id", "campaign_name"]].drop_duplicates()

    def get_creatives(self) -> pd.DataFrame:
        return self._read("video_master.csv")[["creative_id", "video_id", "video_title", "creative_status"]]

    def get_materials(self) -> pd.DataFrame:
        return self._read("video_master.csv")[["material_id", "video_id", "source_type", "source_url", "local_video_path"]]

    def get_report_data(self) -> pd.DataFrame:
        return self._read("video_campaign_metrics.csv")

    def get_video_material_url(self, material_id: str) -> str:
        materials = self.get_materials()
        row = materials[materials["material_id"] == material_id]
        if row.empty:
            return ""
        return str(row.iloc[0]["source_url"])

    def sync_daily_data(self) -> Dict[str, pd.DataFrame]:
        return {
            "video_master": self._read("video_master.csv"),
            "second_metrics": self._read("video_second_metrics.csv"),
            "campaign_metrics": self._read("video_campaign_metrics.csv"),
            "fetch_status": self._read("video_fetch_status.csv"),
            "frame_analysis": self._read("frame_analysis.csv"),
            "market_hotspots": self._read("market_hotspots.csv"),
        }
