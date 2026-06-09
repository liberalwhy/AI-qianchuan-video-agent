from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


def safe_div(numerator, denominator) -> float:
    try:
        denominator = float(denominator)
        if denominator == 0 or pd.isna(denominator):
            return 0.0
        return float(numerator) / denominator
    except Exception:
        return 0.0


def load_csv(file_or_path) -> pd.DataFrame:
    return pd.read_csv(file_or_path)


REQUIRED_COLUMNS = {
    "video_master": [
        "video_id", "creative_id", "material_id", "campaign_id", "product_id",
        "product_name", "category", "video_title", "video_duration", "creator",
        "source_type", "source_url", "local_video_path", "publish_date", "creative_status"
    ],
    "second_metrics": [
        "date", "video_id", "creative_id", "second", "impressions", "clicks", "click_rate", "watch_users", "conversion_users"
    ],
    "campaign_metrics": [
        "date", "platform", "account_name", "campaign_id", "campaign_name", "creative_id", "video_id",
        "product_name", "channel", "impressions", "clicks", "cost", "orders", "gmv", "ctr", "cvr", "roi", "cpa",
        "refund_orders", "refund_amount"
    ],
    "fetch_status": [
        "video_id", "creative_id", "source_type", "source_url", "fetch_status", "fetch_reason",
        "local_video_path", "is_cached", "last_fetch_time"
    ],
    "frame_analysis": [
        "video_id", "creative_id", "peak_second", "frame_time", "frame_path", "ocr_text",
        "speech_text_nearby", "content_tags", "frame_summary"
    ],
    "market_hotspots": [
        "date", "category", "hotspot_keyword", "hotspot_type", "source", "heat_score", "suggested_angle"
    ],
}


def validate_columns(df: pd.DataFrame, table_name: str) -> Tuple[bool, List[str]]:
    required = REQUIRED_COLUMNS.get(table_name, [])
    missing = [col for col in required if col not in df.columns]
    return len(missing) == 0, missing


def clean_video_master(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in ["video_id", "creative_id", "material_id", "campaign_id", "product_id", "product_name", "category", "video_title"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()
    if "video_duration" in df.columns:
        df["video_duration"] = pd.to_numeric(df["video_duration"], errors="coerce").fillna(0)
    if "publish_date" in df.columns:
        df["publish_date"] = pd.to_datetime(df["publish_date"], errors="coerce")
    return df


def clean_second_metrics(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    for col in ["second", "impressions", "clicks", "click_rate", "watch_users", "conversion_users"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    return df


def clean_campaign_metrics(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    numeric_cols = ["impressions", "clicks", "cost", "orders", "gmv", "ctr", "cvr", "roi", "cpa", "refund_orders", "refund_amount"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    return df


def calculate_overall_metrics(campaign_df: pd.DataFrame) -> Dict[str, float]:
    total_impressions = campaign_df["impressions"].sum()
    total_clicks = campaign_df["clicks"].sum()
    total_cost = campaign_df["cost"].sum()
    total_gmv = campaign_df["gmv"].sum()
    total_orders = campaign_df["orders"].sum()
    total_refunds = campaign_df["refund_orders"].sum()
    return {
        "total_impressions": float(total_impressions),
        "total_clicks": float(total_clicks),
        "total_cost": float(total_cost),
        "total_gmv": float(total_gmv),
        "total_orders": float(total_orders),
        "avg_ctr": safe_div(total_clicks, total_impressions),
        "avg_cvr": safe_div(total_orders, total_clicks),
        "avg_roi": safe_div(total_gmv, total_cost),
        "avg_cpa": safe_div(total_cost, total_orders),
        "refund_rate": safe_div(total_refunds, total_orders),
    }


def detect_peak_seconds(second_df: pd.DataFrame, video_master: pd.DataFrame) -> pd.DataFrame:
    if second_df.empty:
        return pd.DataFrame(columns=["video_id", "creative_id", "peak_second", "peak_clicks", "peak_click_share", "peak_position_type"])

    total_clicks = second_df.groupby("video_id", as_index=False)["clicks"].sum().rename(columns={"clicks": "total_second_clicks"})
    idx = second_df.groupby("video_id")["clicks"].idxmax()
    peak_df = second_df.loc[idx, ["video_id", "creative_id", "second", "clicks"]].copy()
    peak_df = peak_df.rename(columns={"second": "peak_second", "clicks": "peak_clicks"})
    peak_df = peak_df.merge(total_clicks, on="video_id", how="left")
    peak_df["peak_click_share"] = peak_df.apply(lambda r: safe_div(r["peak_clicks"], r["total_second_clicks"]), axis=1)

    durations = video_master[["video_id", "video_duration"]].drop_duplicates("video_id") if "video_duration" in video_master.columns else pd.DataFrame()
    peak_df = peak_df.merge(durations, on="video_id", how="left")

    def position_type(row):
        peak = float(row.get("peak_second", 0) or 0)
        duration = float(row.get("video_duration", 0) or 0)
        share = float(row.get("peak_click_share", 0) or 0)
        if peak <= 3:
            base = "前 3 秒钩子"
        elif duration and peak >= duration * 0.8:
            base = "结尾 CTA 触发"
        else:
            base = "中段卖点触发"
        if share >= 0.30:
            return base + " / 点击集中度高"
        return base

    peak_df["peak_position_type"] = peak_df.apply(position_type, axis=1)
    return peak_df


def _detect_fatigue(campaign_df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    df = campaign_df.copy()
    if df.empty:
        return pd.DataFrame(columns=["video_id", "is_fatigue", "fatigue_reason"])
    df = df.sort_values("date")
    for video_id, group in df.groupby("video_id"):
        group = group.sort_values("date")
        if len(group) < 6:
            rows.append({"video_id": video_id, "is_fatigue": False, "fatigue_reason": "数据天数不足"})
            continue
        first = group.head(3)
        last = group.tail(3)
        ctr_down = last["ctr"].mean() < first["ctr"].mean() * 0.85
        roi_down = last["roi"].mean() < first["roi"].mean() * 0.85
        cost_high = last["cost"].mean() >= group["cost"].median()
        is_fatigue = bool(ctr_down and roi_down and cost_high)
        reason = "近 3 日 CTR 与 ROI 较前期明显下降，且仍有较高消耗" if is_fatigue else "暂无明显疲劳"
        rows.append({"video_id": video_id, "is_fatigue": is_fatigue, "fatigue_reason": reason})
    return pd.DataFrame(rows)


def calculate_video_metrics(video_master: pd.DataFrame, second_df: pd.DataFrame, campaign_df: pd.DataFrame, fetch_status: pd.DataFrame | None = None) -> pd.DataFrame:
    base = campaign_df.groupby("video_id", as_index=False).agg(
        creative_id=("creative_id", "first"),
        product_name=("product_name", "first"),
        impressions=("impressions", "sum"),
        clicks=("clicks", "sum"),
        cost=("cost", "sum"),
        gmv=("gmv", "sum"),
        orders=("orders", "sum"),
        refund_orders=("refund_orders", "sum"),
        refund_amount=("refund_amount", "sum"),
    )
    base["ctr"] = base.apply(lambda r: safe_div(r["clicks"], r["impressions"]), axis=1)
    base["cvr"] = base.apply(lambda r: safe_div(r["orders"], r["clicks"]), axis=1)
    base["roi"] = base.apply(lambda r: safe_div(r["gmv"], r["cost"]), axis=1)
    base["cpa"] = base.apply(lambda r: safe_div(r["cost"], r["orders"]), axis=1)
    base["refund_rate"] = base.apply(lambda r: safe_div(r["refund_orders"], r["orders"]), axis=1)

    master_cols = ["video_id", "material_id", "campaign_id", "product_id", "category", "video_title", "video_duration", "creator", "source_type", "source_url", "local_video_path", "creative_status"]
    base = base.merge(video_master[[c for c in master_cols if c in video_master.columns]].drop_duplicates("video_id"), on="video_id", how="left")

    peak_df = detect_peak_seconds(second_df, video_master)
    base = base.merge(peak_df[["video_id", "peak_second", "peak_clicks", "peak_click_share", "peak_position_type"]], on="video_id", how="left")
    fatigue_df = _detect_fatigue(campaign_df)
    base = base.merge(fatigue_df, on="video_id", how="left")

    if fetch_status is not None and not fetch_status.empty:
        fetch_cols = ["video_id", "fetch_status", "fetch_reason", "is_cached"]
        base = base.merge(fetch_status[[c for c in fetch_cols if c in fetch_status.columns]].drop_duplicates("video_id"), on="video_id", how="left")

    overall = calculate_overall_metrics(campaign_df)
    ctr_avg, cvr_avg, roi_avg, cost_avg = overall["avg_ctr"], overall["avg_cvr"], overall["avg_roi"], base["cost"].mean()

    def classify(row):
        ctr, cvr, roi, cost = row["ctr"], row["cvr"], row["roi"], row["cost"]
        peak_second = float(row.get("peak_second", 999) if not pd.isna(row.get("peak_second", np.nan)) else 999)
        duration = float(row.get("video_duration", 0) or 0)
        is_fatigue = bool(row.get("is_fatigue", False))
        types = []
        if roi >= max(roi_avg * 1.15, 1.5) and ctr >= ctr_avg and cvr >= cvr_avg and cost >= cost_avg * 0.5:
            types.append("可继续放量")
        if ctr >= ctr_avg * 1.15 and cvr < cvr_avg * 0.85 and roi < roi_avg:
            types.append("高点击低转化")
        if cost >= cost_avg * 1.15 and (roi < 1 or roi < roi_avg * 0.75):
            types.append("高消耗低 ROI")
        if ctr < ctr_avg * 0.85 and cvr >= cvr_avg * 1.15 and roi >= roi_avg:
            types.append("低点击高转化")
        if is_fatigue:
            types.append("素材疲劳")
        if peak_second <= 3 and ctr >= ctr_avg:
            types.append("前 3 秒钩子有效")
        if duration and peak_second >= duration * 0.8 and cvr >= cvr_avg:
            types.append("结尾 CTA 触发")
        if row.get("refund_rate", 0) > 0.08:
            types.append("退款率异常")
        return " / ".join(types) if types else "常规观察"

    def suggested_action(row):
        t = row.get("performance_type", "")
        if "高消耗低 ROI" in t:
            return "建议投放同学降低预算或暂停观察，内容同学复盘素材卖点与转化承接。"
        if "高点击低转化" in t:
            return "建议检查落地承接、商品价格利益点和人群匹配，避免只吸引点击不成交。"
        if "可继续放量" in t:
            return "建议继续放量，并提取开头结构、画面元素和卖点表达形成复用模板。"
        if "素材疲劳" in t:
            return "建议更新剪辑版本、替换前三秒钩子或降预算观察。"
        if "前 3 秒钩子有效" in t:
            return "建议拆解前三秒字幕、口播和痛点表达，用于新脚本复用。"
        if "结尾 CTA 触发" in t:
            return "建议复用结尾优惠、限时活动和下单引导话术。"
        if "退款率异常" in t:
            return "建议商品和客服团队排查质量、预期管理和售后问题。"
        return "建议继续观察数据趋势，并结合关键帧和素材标签做人工确认。"

    base["performance_type"] = base.apply(classify, axis=1)
    base["suggested_action"] = base.apply(suggested_action, axis=1)
    return base.sort_values(["roi", "gmv"], ascending=False)


def detect_creative_exceptions(video_metrics: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in video_metrics.iterrows():
        t = str(row.get("performance_type", ""))
        common = {
            "video_id": row.get("video_id"),
            "creative_id": row.get("creative_id"),
            "product_name": row.get("product_name"),
            "video_title": row.get("video_title"),
        }
        mapping = {
            "高点击低转化": ("高点击低转化", "CTR 高于均值但 CVR/ROI 偏低", "投放、内容、商品", "P1"),
            "高消耗低 ROI": ("高消耗低 ROI", "消耗较高但 ROI 偏低，存在预算浪费风险", "投放、运营负责人", "P0"),
            "低点击高转化": ("低点击高转化", "转化效率较好但点击效率偏低", "内容、投放", "P2"),
            "素材疲劳": ("素材疲劳", "近几日 CTR 和 ROI 有下降趋势", "内容、投放", "P1"),
            "退款率异常": ("退款率异常", "退款率高于 8%，需排查商品预期与售后", "商品、客服", "P1"),
        }
        for key, values in mapping.items():
            if key in t:
                exception_type, reason, team, priority = values
                rows.append({**common, "exception_type": exception_type, "exception_count": 1, "risk_reason": reason, "suggested_action": row.get("suggested_action"), "owner_team": team, "priority": priority})
        fetch_status = str(row.get("fetch_status", ""))
        if fetch_status.startswith("failed") or fetch_status == "manual_required":
            rows.append({**common, "exception_type": "视频获取失败", "exception_count": 1, "risk_reason": str(row.get("fetch_reason", "视频无法自动获取")), "suggested_action": "建议绑定公司素材库地址，或手动上传原始视频文件。", "owner_team": "素材、技术", "priority": "P2"})
        if pd.isna(row.get("peak_second", np.nan)):
            rows.append({**common, "exception_type": "数据不足无法判断", "exception_count": 1, "risk_reason": "缺少秒级点击数据，无法识别点击高峰", "suggested_action": "建议补充秒级点击数据或改为视频级投放表现分析。", "owner_team": "投放、数据", "priority": "P2"})
    return pd.DataFrame(rows)


def check_relations(video_master: pd.DataFrame, second_df: pd.DataFrame, campaign_df: pd.DataFrame) -> Dict[str, List[str]]:
    master_ids = set(video_master["video_id"].astype(str)) if "video_id" in video_master.columns else set()
    return {
        "second_metrics_unmatched_video_id": sorted(set(second_df.get("video_id", pd.Series(dtype=str)).astype(str)) - master_ids),
        "campaign_metrics_unmatched_video_id": sorted(set(campaign_df.get("video_id", pd.Series(dtype=str)).astype(str)) - master_ids),
    }
