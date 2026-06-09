from __future__ import annotations

from typing import Dict, List

import pandas as pd


def extract_ocr_text(video_id: str, frame_analysis_df: pd.DataFrame) -> str:
    if frame_analysis_df is None or frame_analysis_df.empty:
        return ""
    rows = frame_analysis_df[frame_analysis_df["video_id"] == video_id]
    if rows.empty:
        return ""
    return "；".join(rows["ocr_text"].dropna().astype(str).unique().tolist()[:5])


def extract_asr_text(video_id: str, frame_analysis_df: pd.DataFrame) -> str:
    if frame_analysis_df is None or frame_analysis_df.empty:
        return ""
    rows = frame_analysis_df[frame_analysis_df["video_id"] == video_id]
    if rows.empty:
        return ""
    return "；".join(rows["speech_text_nearby"].dropna().astype(str).unique().tolist()[:5])


def detect_content_tags(row: Dict, ocr_text: str = "", speech_text: str = "") -> List[str]:
    text = f"{row.get('video_title', '')} {ocr_text} {speech_text} {row.get('product_name', '')}"
    tags = []
    if any(k in text for k in ["一擦", "痛点", "油污", "不会", "难", "烦"]):
        tags.append("痛点型开头")
    if any(k in text for k in ["99", "限时", "优惠", "买一送一", "低价"]):
        tags.append("价格利益点")
    if any(k in text for k in ["对比", "前后", "效果", "立刻", "马上"]):
        tags.append("效果对比")
    if any(k in text for k in ["直播间", "点击", "下单", "领取"]):
        tags.append("强 CTA")
    if any(k in text for k in ["懒人", "省时", "快速", "3分钟"]):
        tags.append("效率场景")
    if not tags:
        tags.append("常规产品展示")
    return tags


def analyze_peak_frame(row: Dict, frame_analysis_df: pd.DataFrame) -> str:
    video_id = row.get("video_id")
    ocr = extract_ocr_text(video_id, frame_analysis_df)
    asr = extract_asr_text(video_id, frame_analysis_df)
    tags = detect_content_tags(row, ocr, asr)
    peak_type = row.get("peak_position_type", "当前数据不足以判断")
    if ocr or asr:
        return f"点击高峰位于{peak_type}，画面/口播包含“{ocr or asr}”，标签：{'、'.join(tags)}。"
    return f"点击高峰位于{peak_type}，当前缺少 OCR/ASR 内容，仅能基于投放数据判断。"


def analyze_creative_structure(row: Dict, frame_analysis_df: pd.DataFrame) -> str:
    t = row.get("performance_type", "")
    frame_summary = analyze_peak_frame(row, frame_analysis_df)
    if "可继续放量" in t:
        return frame_summary + "建议沉淀为：痛点开头 → 效果演示 → 价格利益 → 明确 CTA。"
    if "高点击低转化" in t:
        return frame_summary + "点击钩子有效但成交承接偏弱，需检查商品页、价格、利益点和人群匹配。"
    if "高消耗低 ROI" in t:
        return frame_summary + "素材消耗偏高但转化不足，建议优先止损并复盘卖点真实性和目标人群。"
    return frame_summary + "建议继续观察，并结合人工复盘补充画面标签。"


def call_llm_for_summary(prompt: str) -> str:
    """Reserved for OpenAI-compatible API integration.

    First version intentionally uses local templates only. Do not write API keys here.
    """
    return "当前版本为规则 + 模板版 Demo，未调用真实大模型 API。"
