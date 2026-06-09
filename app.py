from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from api_client import MockQianchuanApiClient
from content_analyzer import analyze_creative_structure
from data_generator import generate_sample_data
from data_processor import (
    REQUIRED_COLUMNS,
    calculate_overall_metrics,
    calculate_video_metrics,
    check_relations,
    clean_campaign_metrics,
    clean_second_metrics,
    clean_video_master,
    detect_creative_exceptions,
    validate_columns,
)
from report_generator import generate_daily_report, generate_feishu_message, generate_sop_suggestions
from video_fetcher import fetch_video, inspect_video_url
from video_processor import capture_peak_window

PROJECT_ROOT = Path(__file__).resolve().parent
SAMPLE_DATA_DIR = PROJECT_ROOT / "sample_data"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

st.set_page_config(page_title="Qianchuan Video Agent", page_icon="🎬", layout="wide")


def ensure_sample_data():
    required = [
        SAMPLE_DATA_DIR / "video_master.csv",
        SAMPLE_DATA_DIR / "video_second_metrics.csv",
        SAMPLE_DATA_DIR / "video_campaign_metrics.csv",
        SAMPLE_DATA_DIR / "video_fetch_status.csv",
        SAMPLE_DATA_DIR / "frame_analysis.csv",
        SAMPLE_DATA_DIR / "market_hotspots.csv",
    ]
    if not all(p.exists() for p in required):
        generate_sample_data()


def read_sample_files():
    ensure_sample_data()
    return {
        "video_master": pd.read_csv(SAMPLE_DATA_DIR / "video_master.csv"),
        "second_metrics": pd.read_csv(SAMPLE_DATA_DIR / "video_second_metrics.csv"),
        "campaign_metrics": pd.read_csv(SAMPLE_DATA_DIR / "video_campaign_metrics.csv"),
        "fetch_status": pd.read_csv(SAMPLE_DATA_DIR / "video_fetch_status.csv"),
        "frame_analysis": pd.read_csv(SAMPLE_DATA_DIR / "frame_analysis.csv"),
        "market_hotspots": pd.read_csv(SAMPLE_DATA_DIR / "market_hotspots.csv"),
    }


def read_uploaded_or_sample(uploaded_file, sample_name: str):
    if uploaded_file is not None:
        return pd.read_csv(uploaded_file)
    return pd.read_csv(SAMPLE_DATA_DIR / sample_name)


def format_money(x):
    return f"¥{float(x):,.0f}"


def format_pct(x):
    return f"{float(x) * 100:.2f}%"


def format_num(x):
    return f"{float(x):,.0f}"


def show_validation(name: str, df: pd.DataFrame, key: str):
    ok, missing = validate_columns(df, key)
    if ok:
        st.success(f"{name} 字段校验通过")
    else:
        st.warning(f"{name} 缺少字段：{', '.join(missing)}")


def resolve_local_path(path_text: str) -> Path | None:
    if not path_text or pd.isna(path_text):
        return None
    path = Path(str(path_text))
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path if path.exists() else None


st.title("Qianchuan Video Agent｜千川视频素材分析助手")
st.caption("规则 + 模板版 Demo｜模拟千川短视频素材复盘流程：数据接入 → 高峰秒点 → 关键帧 → 异常识别 → 日报 / 飞书 / SOP")

st.markdown(
    """
本工具用于模拟千川短视频投放中的 AI 自动化素材复盘流程。用户可以通过示例数据、CSV 上传或模拟 API 同步方式，导入视频素材、秒级点击、投放结果和市场热点数据。系统会自动完成指标计算、点击高峰识别、关键帧截取、异常素材识别，并生成千川素材复盘日报、飞书通知文案和 SOP / 复盘沉淀建议。
"""
)

with st.sidebar:
    st.header("数据接入")
    data_mode = st.radio("选择数据来源", ["使用内置示例数据", "上传 CSV 文件", "模拟 API 同步"], index=0)
    st.info("第一版不调用真实千川 API 和大模型 API，代码中已预留扩展位置。")

ensure_sample_data()

if data_mode == "模拟 API 同步":
    client = MockQianchuanApiClient()
    data = client.sync_daily_data()
    st.sidebar.success("已通过 Mock API 同步示例数据")
elif data_mode == "上传 CSV 文件":
    st.sidebar.caption("未上传的表会自动使用示例数据兜底。")
    uploaded_video_master = st.sidebar.file_uploader("视频素材表 video_master.csv", type="csv")
    uploaded_second = st.sidebar.file_uploader("秒级点击表 video_second_metrics.csv", type="csv")
    uploaded_campaign = st.sidebar.file_uploader("投放结果表 video_campaign_metrics.csv", type="csv")
    uploaded_fetch = st.sidebar.file_uploader("视频获取状态表 video_fetch_status.csv", type="csv")
    uploaded_frame = st.sidebar.file_uploader("关键帧分析表 frame_analysis.csv", type="csv")
    uploaded_hotspot = st.sidebar.file_uploader("市场热点表 market_hotspots.csv", type="csv")
    data = {
        "video_master": read_uploaded_or_sample(uploaded_video_master, "video_master.csv"),
        "second_metrics": read_uploaded_or_sample(uploaded_second, "video_second_metrics.csv"),
        "campaign_metrics": read_uploaded_or_sample(uploaded_campaign, "video_campaign_metrics.csv"),
        "fetch_status": read_uploaded_or_sample(uploaded_fetch, "video_fetch_status.csv"),
        "frame_analysis": read_uploaded_or_sample(uploaded_frame, "frame_analysis.csv"),
        "market_hotspots": read_uploaded_or_sample(uploaded_hotspot, "market_hotspots.csv"),
    }
else:
    data = read_sample_files()

video_master = clean_video_master(data["video_master"])
second_metrics = clean_second_metrics(data["second_metrics"])
campaign_metrics = clean_campaign_metrics(data["campaign_metrics"])
fetch_status = data["fetch_status"].copy()
frame_analysis = data["frame_analysis"].copy()
market_hotspots = data["market_hotspots"].copy()

# Compute metrics.
overall_metrics = calculate_overall_metrics(campaign_metrics)
video_metrics = calculate_video_metrics(video_master, second_metrics, campaign_metrics, fetch_status)
exceptions = detect_creative_exceptions(video_metrics)
relations = check_relations(video_master, second_metrics, campaign_metrics)

# Section: video fetching and cache.
st.header("一、数据接入与视频获取")
col1, col2 = st.columns([1, 1])
with col1:
    st.subheader("视频链接检测")
    url = st.text_input("输入一个视频链接或本地路径，检测是否可下载", placeholder="https://example.com/video.mp4")
    if st.button("检测链接", use_container_width=True):
        info = inspect_video_url(url)
        if info.get("can_download"):
            st.success(f"可处理：{info.get('type')}｜{info.get('reason')}")
        else:
            st.warning(f"暂不可自动下载：{info.get('reason')}")
            st.caption("建议改用公司素材库链接、官方 API 素材地址，或手动上传原始视频文件。")

with col2:
    st.subheader("本地视频上传演示")
    uploaded_video = st.file_uploader("上传一个 MP4/MOV/WebM 视频，用于关键帧截图演示", type=["mp4", "mov", "m4v", "webm"])
    if uploaded_video is not None:
        save_path = PROJECT_ROOT / "storage" / "videos" / uploaded_video.name
        save_path.write_bytes(uploaded_video.read())
        st.success(f"已保存到：{save_path.relative_to(PROJECT_ROOT)}")

st.subheader("视频获取状态")
st.dataframe(fetch_status.head(30), use_container_width=True, hide_index=True)

# Section: data preview.
st.header("二、数据预览与字段校验")
with st.expander("字段校验结果", expanded=True):
    cols = st.columns(3)
    with cols[0]:
        show_validation("视频素材表", video_master, "video_master")
        show_validation("秒级点击表", second_metrics, "second_metrics")
    with cols[1]:
        show_validation("投放结果表", campaign_metrics, "campaign_metrics")
        show_validation("视频获取状态表", fetch_status, "fetch_status")
    with cols[2]:
        show_validation("关键帧分析表", frame_analysis, "frame_analysis")
        show_validation("市场热点表", market_hotspots, "market_hotspots")

    unmatched_second = relations["second_metrics_unmatched_video_id"]
    unmatched_campaign = relations["campaign_metrics_unmatched_video_id"]
    if unmatched_second or unmatched_campaign:
        st.warning(f"存在无法关联的视频 ID：秒级表 {unmatched_second[:5]}，投放表 {unmatched_campaign[:5]}")
    else:
        st.success("video_id 关联校验通过")

tabs = st.tabs(["视频素材表", "秒级点击表", "投放结果表", "关键帧分析表", "市场热点表"])
with tabs[0]:
    st.dataframe(video_master.head(10), use_container_width=True)
with tabs[1]:
    st.dataframe(second_metrics.head(10), use_container_width=True)
with tabs[2]:
    st.dataframe(campaign_metrics.head(10), use_container_width=True)
with tabs[3]:
    st.dataframe(frame_analysis.head(10), use_container_width=True)
with tabs[4]:
    st.dataframe(market_hotspots.head(10), use_container_width=True)

# Section: metrics board.
st.header("三、核心指标看板")
metric_cols = st.columns(6)
metric_cols[0].metric("总展现量", format_num(overall_metrics["total_impressions"]))
metric_cols[1].metric("总点击量", format_num(overall_metrics["total_clicks"]))
metric_cols[2].metric("总消耗", format_money(overall_metrics["total_cost"]))
metric_cols[3].metric("总成交金额", format_money(overall_metrics["total_gmv"]))
metric_cols[4].metric("平均 ROI", f"{overall_metrics['avg_roi']:.2f}")
metric_cols[5].metric("平均 CTR", format_pct(overall_metrics["avg_ctr"]))

metric_cols2 = st.columns(6)
metric_cols2[0].metric("平均 CVR", format_pct(overall_metrics["avg_cvr"]))
metric_cols2[1].metric("平均 CPA", format_money(overall_metrics["avg_cpa"]))
metric_cols2[2].metric("退款率", format_pct(overall_metrics["refund_rate"]))
metric_cols2[3].metric("高风险素材数", len(exceptions[exceptions["priority"].isin(["P0", "P1"])]) if not exceptions.empty else 0)
metric_cols2[4].metric("可放量素材数", int(video_metrics["performance_type"].str.contains("可继续放量", na=False).sum()))
metric_cols2[5].metric("视频获取失败数", int(fetch_status["fetch_status"].astype(str).str.startswith("failed").sum()))

# Section: video performance.
st.header("四、视频素材表现分析")
perf_tabs = st.tabs(["ROI TOP 10", "CTR TOP 10", "GMV TOP 10", "高点击低转化", "高消耗低 ROI", "可继续放量", "素材疲劳"])
show_cols = ["video_id", "creative_id", "product_name", "video_title", "impressions", "clicks", "cost", "gmv", "orders", "ctr", "cvr", "roi", "cpa", "performance_type", "suggested_action"]
with perf_tabs[0]:
    st.dataframe(video_metrics.sort_values("roi", ascending=False)[show_cols].head(10), use_container_width=True, hide_index=True)
with perf_tabs[1]:
    st.dataframe(video_metrics.sort_values("ctr", ascending=False)[show_cols].head(10), use_container_width=True, hide_index=True)
with perf_tabs[2]:
    st.dataframe(video_metrics.sort_values("gmv", ascending=False)[show_cols].head(10), use_container_width=True, hide_index=True)
with perf_tabs[3]:
    st.dataframe(video_metrics[video_metrics["performance_type"].str.contains("高点击低转化", na=False)][show_cols].head(10), use_container_width=True, hide_index=True)
with perf_tabs[4]:
    st.dataframe(video_metrics[video_metrics["performance_type"].str.contains("高消耗低 ROI", na=False)][show_cols].head(10), use_container_width=True, hide_index=True)
with perf_tabs[5]:
    st.dataframe(video_metrics[video_metrics["performance_type"].str.contains("可继续放量", na=False)][show_cols].head(10), use_container_width=True, hide_index=True)
with perf_tabs[6]:
    st.dataframe(video_metrics[video_metrics["performance_type"].str.contains("素材疲劳", na=False)][show_cols].head(10), use_container_width=True, hide_index=True)

# Section: peak seconds.
st.header("五、点击高峰秒点分析")
peak_cols = ["video_id", "creative_id", "product_name", "video_title", "video_duration", "peak_second", "peak_clicks", "peak_click_share", "peak_position_type", "performance_type", "suggested_action"]
st.dataframe(video_metrics[peak_cols].sort_values("peak_clicks", ascending=False).head(30), use_container_width=True, hide_index=True)

# Section: key frames.
st.header("六、关键帧截图区")
st.caption("第一版支持对本地视频文件截取高峰前后关键帧。无法获取的视频会展示原因，并建议改用素材库或手动上传。")
local_candidates = video_metrics[video_metrics["local_video_path"].fillna("").astype(str).str.len() > 0]
if local_candidates.empty:
    st.warning("当前数据中没有可用的本地视频路径。")
else:
    selected_video_id = st.selectbox("选择一个有本地视频路径的视频", local_candidates["video_id"].tolist())
    selected = local_candidates[local_candidates["video_id"] == selected_video_id].iloc[0]
    video_path = resolve_local_path(selected.get("local_video_path", ""))
    st.write(f"当前视频：**{selected.get('video_title')}**｜高峰秒点：{selected.get('peak_second'):.1f}s")
    if video_path:
        st.video(str(video_path))
        if st.button("截取高峰前后关键帧", use_container_width=True):
            try:
                frame_paths = capture_peak_window(video_path, float(selected.get("peak_second", 0)), selected_video_id)
                st.session_state["last_frame_paths"] = frame_paths
                st.success("关键帧截取完成")
            except Exception as exc:
                st.error(f"关键帧截取失败：{exc}")
        frame_paths = st.session_state.get("last_frame_paths", [])
        if frame_paths:
            img_cols = st.columns(min(5, len(frame_paths)))
            for col, p in zip(img_cols, frame_paths):
                col.image(p, caption=Path(p).name, use_container_width=True)
    else:
        st.warning("当前视频无法自动截取关键帧，原因：本地路径不存在。建议上传原始视频或绑定公司素材库地址。")

# Section: exceptions.
st.header("七、异常素材识别区")
if exceptions.empty:
    st.success("当前暂无明显异常素材。")
else:
    st.dataframe(exceptions, use_container_width=True, hide_index=True)

# Section: content tags and hotspots.
st.header("八、内容标签与创意结构分析")
focus_video = st.selectbox("选择重点视频查看规则分析", video_metrics["video_id"].tolist(), key="focus_video")
focus_row = video_metrics[video_metrics["video_id"] == focus_video].iloc[0]
st.info(analyze_creative_structure(focus_row.to_dict(), frame_analysis))

st.subheader("市场热点与复用方向")
hotspots_view = market_hotspots.sort_values("heat_score", ascending=False).copy()
hotspots_view["next_action"] = hotspots_view["suggested_angle"].apply(lambda x: f"围绕该方向产出 3-5 条素材变体，并重点测试前三秒钩子。{x}")
st.dataframe(hotspots_view.head(20), use_container_width=True, hide_index=True)

# Section: reports.
st.header("九、AI 素材复盘日报生成区")
if "daily_report" not in st.session_state:
    st.session_state["daily_report"] = ""
    st.session_state["feishu_message"] = ""
    st.session_state["sop_suggestions"] = ""

if st.button("生成 AI 素材复盘日报", type="primary", use_container_width=True):
    daily_report = generate_daily_report(overall_metrics, video_metrics, exceptions, frame_analysis, market_hotspots)
    feishu_message = generate_feishu_message(overall_metrics, video_metrics, exceptions)
    sop_suggestions = generate_sop_suggestions(exceptions)
    st.session_state["daily_report"] = daily_report
    st.session_state["feishu_message"] = feishu_message
    st.session_state["sop_suggestions"] = sop_suggestions
    (OUTPUT_DIR / "daily_report.md").write_text(daily_report, encoding="utf-8")
    (OUTPUT_DIR / "feishu_message.md").write_text(feishu_message, encoding="utf-8")
    (OUTPUT_DIR / "sop_suggestions.md").write_text(sop_suggestions, encoding="utf-8")
    video_metrics.to_csv(OUTPUT_DIR / "video_metrics.csv", index=False, encoding="utf-8-sig")
    exceptions.to_csv(OUTPUT_DIR / "exceptions.csv", index=False, encoding="utf-8-sig")
    st.success("日报、飞书文案和 SOP 建议已生成")

if st.session_state["daily_report"]:
    report_tabs = st.tabs(["素材复盘日报", "飞书通知文案", "SOP / 复盘建议", "下载区"])
    with report_tabs[0]:
        st.markdown(st.session_state["daily_report"])
    with report_tabs[1]:
        st.markdown(st.session_state["feishu_message"].replace("\n", "  \n"))
    with report_tabs[2]:
        st.markdown(st.session_state["sop_suggestions"])
    with report_tabs[3]:
        st.download_button("下载千川视频素材复盘日报 Markdown", st.session_state["daily_report"], file_name="daily_report.md", mime="text/markdown", use_container_width=True)
        st.download_button("下载飞书通知 Markdown", st.session_state["feishu_message"], file_name="feishu_message.md", mime="text/markdown", use_container_width=True)
        st.download_button("下载 SOP 建议 Markdown", st.session_state["sop_suggestions"], file_name="sop_suggestions.md", mime="text/markdown", use_container_width=True)
        st.download_button("下载重点视频素材清单 CSV", video_metrics.to_csv(index=False).encode("utf-8-sig"), file_name="video_metrics.csv", mime="text/csv", use_container_width=True)
        st.download_button("下载异常素材清单 CSV", exceptions.to_csv(index=False).encode("utf-8-sig"), file_name="exceptions.csv", mime="text/csv", use_container_width=True)
else:
    st.caption("点击上方按钮生成素材复盘日报、飞书通知文案和 SOP 建议。")
