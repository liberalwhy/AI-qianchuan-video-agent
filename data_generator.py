from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent
SAMPLE_DATA_DIR = PROJECT_ROOT / "sample_data"
SAMPLE_VIDEOS_DIR = PROJECT_ROOT / "sample_videos"
STORAGE_FRAMES_DIR = PROJECT_ROOT / "storage" / "frames"

SAMPLE_DATA_DIR.mkdir(parents=True, exist_ok=True)
SAMPLE_VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
STORAGE_FRAMES_DIR.mkdir(parents=True, exist_ok=True)

PRODUCTS = [
    ("PROD001", "厨房清洁膏", "家清"),
    ("PROD002", "防晒喷雾", "个护"),
    ("PROD003", "便携榨汁杯", "小家电"),
    ("PROD004", "懒人拖把", "家居"),
    ("PROD005", "运动相机 X4", "数码"),
    ("PROD006", "猫咪自动喂食器", "宠物"),
]

SCENARIOS = {
    "VID001": "高 ROI 视频素材",
    "VID002": "高点击但低转化视频素材",
    "VID003": "高消耗但低 ROI 视频素材",
    "VID004": "前 3 秒点击高峰视频",
    "VID005": "结尾 CTA 点击高峰视频",
    "VID006": "素材疲劳视频",
    "VID007": "视频链接不可下载",
    "VID008": "已缓存视频素材",
    "VID009": "需要人工上传视频素材",
    "VID010": "退款率偏高视频素材",
}


def _try_create_sample_video(path: Path, title: str, duration: int = 8, fps: int = 12) -> None:
    """Create a tiny synthetic demo video so key-frame capture can run locally."""
    try:
        import cv2
        width, height = 640, 360
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(path), fourcc, fps, (width, height))
        if not writer.isOpened():
            return
        total_frames = duration * fps
        for i in range(total_frames):
            sec = i / fps
            base = np.zeros((height, width, 3), dtype=np.uint8)
            base[:, :] = (35 + int(sec * 8) % 80, 70 + int(sec * 14) % 120, 120 + int(sec * 20) % 100)
            cv2.rectangle(base, (40, 60), (600, 300), (255, 255, 255), 2)
            cv2.putText(base, title[:24], (60, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
            cv2.putText(base, f"Peak demo frame: {sec:.1f}s", (60, 190), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2)
            cv2.putText(base, "Qianchuan Video Agent", (60, 250), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            writer.write(base)
        writer.release()
    except Exception:
        # The app can still run without sample videos; it will show fallback messages.
        pass


def generate_sample_data(seed: int = 42) -> Dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    base_date = datetime(2026, 6, 1)
    channels = ["短视频推荐", "直播间引流", "达人混投", "搜索广告"]
    creators = ["素材组A", "素材组B", "素材组C", "外部达人", "直播切片组"]

    # Create several local demo videos.
    local_video_ids = {"VID001", "VID004", "VID008"}
    for vid in local_video_ids:
        _try_create_sample_video(SAMPLE_VIDEOS_DIR / f"{vid}.mp4", SCENARIOS.get(vid, vid), duration=10, fps=12)

    master_rows = []
    for i in range(1, 31):
        video_id = f"VID{i:03d}"
        product_id, product_name, category = PRODUCTS[(i - 1) % len(PRODUCTS)]
        duration = int(rng.integers(15, 31))
        title_suffix = SCENARIOS.get(video_id, rng.choice(["痛点开头", "价格利益", "效果对比", "直播切片", "人群场景"]))
        source_type = "api_mock"
        source_url = f"https://material.example.com/{video_id}.mp4"
        local_path = ""
        if video_id in local_video_ids:
            source_type = "local"
            local_path = f"sample_videos/{video_id}.mp4"
            source_url = local_path
        elif video_id == "VID007":
            source_type = "restricted_url"
            source_url = "https://qianchuan.example.com/protected/playpage?id=VID007"
        elif video_id == "VID009":
            source_type = "manual_upload"
            source_url = ""
        elif video_id in {"VID011", "VID012"}:
            source_type = "m3u8_mock"
            source_url = f"https://cdn.example.com/{video_id}/index.m3u8"
        master_rows.append({
            "video_id": video_id,
            "creative_id": f"CR{i:03d}",
            "material_id": f"MAT{i:03d}",
            "campaign_id": f"CAMPAIGN{((i - 1) % 6) + 1:03d}",
            "product_id": product_id,
            "product_name": product_name,
            "category": category,
            "video_title": f"{product_name}-{title_suffix}",
            "video_duration": duration,
            "creator": creators[(i - 1) % len(creators)],
            "source_type": source_type,
            "source_url": source_url,
            "local_video_path": local_path,
            "publish_date": (base_date - timedelta(days=int(rng.integers(0, 12)))).strftime("%Y-%m-%d"),
            "creative_status": rng.choice(["投放中", "测试中", "已暂停"], p=[0.65, 0.25, 0.10]),
        })
    video_master = pd.DataFrame(master_rows)

    second_rows = []
    for _, row in video_master.iterrows():
        video_id = row["video_id"]
        duration = int(row["video_duration"])
        peak_second = int(rng.integers(4, max(duration - 3, 5)))
        if video_id in {"VID001", "VID004"}:
            peak_second = 2
        elif video_id == "VID005":
            peak_second = max(duration - 2, 1)
        elif video_id == "VID002":
            peak_second = 3
        elif video_id == "VID003":
            peak_second = 5
        for sec in range(duration):
            distance = abs(sec - peak_second)
            base_click = rng.poisson(18)
            peak_boost = max(0, 90 - distance * 22)
            if video_id == "VID002":
                peak_boost *= 1.4
            if video_id == "VID003":
                peak_boost *= 0.9
            clicks = int(base_click + peak_boost + rng.normal(0, 4))
            clicks = max(clicks, 1)
            impressions = int(clicks * rng.uniform(18, 40))
            watch_users = int(impressions * rng.uniform(0.35, 0.75))
            conversion_users = int(clicks * rng.uniform(0.01, 0.12))
            second_rows.append({
                "date": (base_date + timedelta(days=6)).strftime("%Y-%m-%d"),
                "video_id": video_id,
                "creative_id": row["creative_id"],
                "second": sec,
                "impressions": impressions,
                "clicks": clicks,
                "click_rate": clicks / impressions if impressions else 0,
                "watch_users": watch_users,
                "conversion_users": conversion_users,
            })
    second_metrics = pd.DataFrame(second_rows)

    campaign_rows = []
    for day in range(7):
        date = base_date + timedelta(days=day)
        for _, row in video_master.iterrows():
            video_id = row["video_id"]
            base_imp = int(rng.integers(5000, 28000))
            ctr = rng.uniform(0.018, 0.055)
            cvr = rng.uniform(0.018, 0.085)
            cpc = rng.uniform(0.35, 1.25)
            aov = rng.uniform(89, 399)
            refund_rate = rng.uniform(0.01, 0.06)

            if video_id == "VID001":
                ctr, cvr, cpc, aov = 0.058, 0.105, 0.42, 239
            elif video_id == "VID002":
                ctr, cvr, cpc, aov = 0.075, 0.012, 0.58, 169
            elif video_id == "VID003":
                ctr, cvr, cpc, aov = 0.032, 0.014, 1.35, 129
                base_imp *= 2
            elif video_id == "VID004":
                ctr, cvr, cpc, aov = 0.064, 0.072, 0.48, 199
            elif video_id == "VID005":
                ctr, cvr, cpc, aov = 0.045, 0.088, 0.52, 229
            elif video_id == "VID006":
                # fatigue: worse over time
                ctr = max(0.018, 0.07 - day * 0.007)
                cvr = max(0.015, 0.09 - day * 0.008)
                cpc, aov = 0.66, 189
                base_imp *= 2
            elif video_id == "VID010":
                refund_rate = 0.14

            clicks = int(base_imp * ctr)
            orders = int(clicks * cvr)
            cost = clicks * cpc
            gmv = orders * aov
            roi = gmv / cost if cost else 0
            cpa = cost / orders if orders else 0
            refund_orders = int(orders * refund_rate)
            refund_amount = refund_orders * aov * rng.uniform(0.7, 1.0)
            campaign_rows.append({
                "date": date.strftime("%Y-%m-%d"),
                "platform": "巨量千川",
                "account_name": rng.choice(["品牌主账户", "直播间账户", "达人投放账户"]),
                "campaign_id": row["campaign_id"],
                "campaign_name": f"{row['product_name']}素材测试计划",
                "creative_id": row["creative_id"],
                "video_id": video_id,
                "product_name": row["product_name"],
                "channel": rng.choice(channels, p=[0.46, 0.25, 0.18, 0.11]),
                "impressions": base_imp,
                "clicks": clicks,
                "cost": round(cost, 2),
                "orders": orders,
                "gmv": round(gmv, 2),
                "ctr": clicks / base_imp if base_imp else 0,
                "cvr": orders / clicks if clicks else 0,
                "roi": roi,
                "cpa": cpa,
                "refund_orders": refund_orders,
                "refund_amount": round(refund_amount, 2),
            })
    campaign_metrics = pd.DataFrame(campaign_rows)

    fetch_rows = []
    now = datetime(2026, 6, 8, 9, 0, 0).strftime("%Y-%m-%d %H:%M:%S")
    for _, row in video_master.iterrows():
        vid = row["video_id"]
        if vid in local_video_ids:
            status, reason, cached = "success", "本地示例视频可用", True
        elif vid == "VID007":
            status, reason, cached = "failed_permission", "链接需要登录态或权限校验", False
        elif vid == "VID009":
            status, reason, cached = "manual_required", "需要人工上传原始视频文件", False
        elif row["source_type"] == "m3u8_mock":
            status, reason, cached = "failed_unsupported", "示例 m3u8 地址不可访问，仅用于演示状态", False
        else:
            status, reason, cached = "api_mock", "模拟 API 素材地址，第一版不下载", False
        fetch_rows.append({
            "video_id": vid,
            "creative_id": row["creative_id"],
            "source_type": row["source_type"],
            "source_url": row["source_url"],
            "fetch_status": status,
            "fetch_reason": reason,
            "local_video_path": row["local_video_path"],
            "is_cached": cached,
            "last_fetch_time": now,
        })
    fetch_status = pd.DataFrame(fetch_rows)

    tag_templates = [
        ("油污一擦就净｜限时 99 元", "家里油烟机一年没洗？这个清洁膏一擦就干净", "痛点型开头,效果对比,价格利益点,强 CTA"),
        ("买一送一｜点击领取", "今天直播间专属优惠，数量有限", "价格利益点,强 CTA,直播引流"),
        ("前后对比明显", "用前用后对比，效果看得见", "效果对比,产品演示"),
        ("懒人必备｜3 分钟搞定", "不用弯腰，拖地更省力", "效率场景,人群场景"),
    ]
    frame_rows = []
    # only key videos have simulated frame analysis
    for vid in [f"VID{i:03d}" for i in range(1, 11)]:
        master_row = video_master[video_master["video_id"] == vid].iloc[0]
        clicks = second_metrics[second_metrics["video_id"] == vid]
        peak_second = float(clicks.loc[clicks["clicks"].idxmax(), "second"])
        for offset in [-1, -0.5, 0, 0.5, 1]:
            ocr, speech, tags = tag_templates[(int(vid[-3:]) + int((offset + 1) * 2)) % len(tag_templates)]
            frame_rows.append({
                "video_id": vid,
                "creative_id": master_row["creative_id"],
                "peak_second": peak_second,
                "frame_time": round(max(0, peak_second + offset), 1),
                "frame_path": "",
                "ocr_text": ocr,
                "speech_text_nearby": speech,
                "content_tags": tags,
                "frame_summary": f"高峰附近画面包含：{ocr}",
            })
    frame_analysis = pd.DataFrame(frame_rows)

    hot_words = [
        ("家清", "懒人清洁", "场景热点", "巨量创意观察", 92, "围绕厨房重油污、快速见效和懒人省时制作前 3 秒强痛点素材"),
        ("家清", "油污一擦净", "痛点热点", "内部高 ROI 素材", 89, "强化使用前后对比，开头直接展示脏污场景"),
        ("个护", "通勤防晒", "人群热点", "市场热点", 83, "突出上班族、户外通勤和补喷方便"),
        ("小家电", "宿舍好物", "场景热点", "内容观察", 78, "围绕宿舍、小户型、便携场景切入"),
        ("宠物", "自动喂食", "人群热点", "评论区问题", 76, "突出上班族养宠、定时喂食和远程控制"),
        ("家居", "不弯腰拖地", "痛点热点", "内部素材", 74, "前 3 秒展示腰酸痛点和省力对比"),
    ]
    hotspot_rows = []
    for i in range(20):
        h = hot_words[i % len(hot_words)]
        hotspot_rows.append({
            "date": (base_date + timedelta(days=6)).strftime("%Y-%m-%d"),
            "category": h[0],
            "hotspot_keyword": h[1] if i < len(hot_words) else f"{h[1]}-{i}",
            "hotspot_type": h[2],
            "source": h[3],
            "heat_score": max(50, h[4] - i * 2 + int(rng.integers(-3, 4))),
            "suggested_angle": h[5],
        })
    market_hotspots = pd.DataFrame(hotspot_rows)

    datasets = {
        "video_master": video_master,
        "video_second_metrics": second_metrics,
        "video_campaign_metrics": campaign_metrics,
        "video_fetch_status": fetch_status,
        "frame_analysis": frame_analysis,
        "market_hotspots": market_hotspots,
    }
    for name, df in datasets.items():
        df.to_csv(SAMPLE_DATA_DIR / f"{name}.csv", index=False, encoding="utf-8-sig")
    return datasets


if __name__ == "__main__":
    generate_sample_data()
    print(f"Sample data generated in {SAMPLE_DATA_DIR}")
