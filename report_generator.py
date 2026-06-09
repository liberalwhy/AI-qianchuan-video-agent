from __future__ import annotations

from datetime import datetime
from typing import Dict

import pandas as pd

from content_analyzer import analyze_creative_structure


def _fmt_money(x) -> str:
    try:
        return f"¥{float(x):,.0f}"
    except Exception:
        return "¥0"


def _fmt_pct(x) -> str:
    try:
        return f"{float(x) * 100:.2f}%"
    except Exception:
        return "0.00%"


def _fmt_num(x) -> str:
    try:
        return f"{float(x):,.0f}"
    except Exception:
        return "0"


def generate_daily_report(overall: Dict[str, float], video_metrics: pd.DataFrame, exceptions: pd.DataFrame, frame_analysis: pd.DataFrame, hotspots: pd.DataFrame) -> str:
    today = datetime.now().strftime("%Y-%m-%d")
    top_roi = video_metrics.sort_values("roi", ascending=False).head(5)
    top_cost_low_roi = video_metrics[video_metrics["performance_type"].str.contains("高消耗低 ROI", na=False)].sort_values("cost", ascending=False).head(5)
    high_click_low_cvr = video_metrics[video_metrics["performance_type"].str.contains("高点击低转化", na=False)].head(5)
    scalable = video_metrics[video_metrics["performance_type"].str.contains("可继续放量", na=False)].head(5)

    lines = []
    lines.append(f"# 千川短视频素材复盘日报\n")
    lines.append(f"> 生成日期：{today}  \n> 报告类型：规则 + 模板版 Demo，未调用真实大模型 API。\n")

    lines.append("## 一、今日核心结论\n")
    lines.append(
        f"今日样例数据总消耗为 **{_fmt_money(overall.get('total_cost', 0))}**，成交金额 **{_fmt_money(overall.get('total_gmv', 0))}**，平均 ROI **{overall.get('avg_roi', 0):.2f}**，平均 CTR **{_fmt_pct(overall.get('avg_ctr', 0))}**。"
    )
    lines.append(
        f"系统识别出 **{len(scalable)}** 条可继续放量素材、**{len(top_cost_low_roi)}** 条高消耗低 ROI 素材、**{len(high_click_low_cvr)}** 条高点击低转化素材。高风险问题建议优先由投放、内容和商品团队共同确认。\n"
    )

    lines.append("## 二、整体投放表现\n")
    lines.append(f"- 总展现量：{_fmt_num(overall.get('total_impressions', 0))}")
    lines.append(f"- 总点击量：{_fmt_num(overall.get('total_clicks', 0))}")
    lines.append(f"- 总订单数：{_fmt_num(overall.get('total_orders', 0))}")
    lines.append(f"- 平均 CVR：{_fmt_pct(overall.get('avg_cvr', 0))}")
    lines.append(f"- 平均 CPA：{_fmt_money(overall.get('avg_cpa', 0))}")
    lines.append(f"- 退款率：{_fmt_pct(overall.get('refund_rate', 0))}\n")

    lines.append("## 三、优质视频素材总结\n")
    if scalable.empty:
        lines.append("当前数据中暂无明确可继续放量素材，建议继续观察 CTR、CVR 和 ROI 的稳定性。\n")
    else:
        for _, r in scalable.iterrows():
            lines.append(f"- **{r['video_id']}｜{r.get('video_title', '')}**：ROI {r['roi']:.2f}，CTR {_fmt_pct(r['ctr'])}，CVR {_fmt_pct(r['cvr'])}。建议继续放量，并沉淀开头结构和卖点表达。")
        lines.append("")

    lines.append("## 四、点击高峰秒点分析\n")
    for _, r in video_metrics.sort_values("peak_clicks", ascending=False).head(5).iterrows():
        peak = "当前数据不足以判断" if pd.isna(r.get("peak_second")) else f"第 {r.get('peak_second'):.1f} 秒"
        lines.append(f"- **{r['video_id']}｜{r.get('video_title', '')}**：点击高峰出现在 {peak}，类型为 {r.get('peak_position_type', '当前数据不足以判断')}，高峰点击占比 {_fmt_pct(r.get('peak_click_share', 0))}。")
    lines.append("")

    lines.append("## 五、关键帧内容分析\n")
    for _, r in video_metrics.head(5).iterrows():
        lines.append(f"- **{r['video_id']}**：{analyze_creative_structure(r.to_dict(), frame_analysis)}")
    lines.append("")

    lines.append("## 六、异常素材诊断\n")
    if exceptions.empty:
        lines.append("当前暂无明显异常素材。\n")
    else:
        for _, r in exceptions.head(10).iterrows():
            lines.append(f"- **{r['priority']}｜{r['exception_type']}｜{r['video_id']}**：{r['risk_reason']}。建议动作：{r['suggested_action']}")
        lines.append("")

    lines.append("## 七、高点击低转化原因分析\n")
    if high_click_low_cvr.empty:
        lines.append("当前数据中暂无明显高点击低转化素材。\n")
    else:
        lines.append("高点击低转化通常说明素材钩子能吸引用户，但商品承接、人群匹配或价格利益点不足。建议检查落地承接、商品页、直播间话术和素材是否存在夸张表达。\n")

    lines.append("## 八、高消耗低 ROI 原因分析\n")
    if top_cost_low_roi.empty:
        lines.append("当前数据中暂无明显高消耗低 ROI 素材。\n")
    else:
        lines.append("高消耗低 ROI 素材需要优先止损。建议投放同学确认预算分配，内容同学复盘前三秒钩子和卖点真实性，商品同学确认价格与页面承接。\n")

    lines.append("## 九、可复用创意结构\n")
    if hotspots is not None and not hotspots.empty:
        top_hot = hotspots.sort_values("heat_score", ascending=False).head(5)
        for _, r in top_hot.iterrows():
            lines.append(f"- **{r['hotspot_keyword']}**：{r['suggested_angle']}。")
    else:
        lines.append("当前缺少市场热点数据，暂无法判断热点方向。")
    lines.append("")

    lines.append("## 十、后续拍摄建议\n")
    lines.append("1. 内容团队优先复用高 ROI 视频的前三秒结构，围绕痛点、效果对比和价格利益点产出变体素材。")
    lines.append("2. 投放团队对高消耗低 ROI 视频进行降预算或暂停观察，避免预算继续消耗。")
    lines.append("3. 商品团队检查高点击低转化素材的商品页、赠品、价格和利益点是否与视频承诺一致。")
    lines.append("4. 直播或销售团队将高转化短视频卖点迁移到直播话术和客服沟通话术中。")
    lines.append("5. 对视频链接无法获取的素材，建议绑定公司素材库地址或手动上传原始视频。\n")

    lines.append("## 十一、需要同步的团队\n")
    lines.append("- 投放团队：预算调整、计划观察、异常素材止损")
    lines.append("- 内容团队：素材结构复用、脚本变体、关键帧复盘")
    lines.append("- 商品团队：价格利益点、商品承接、退款原因")
    lines.append("- 直播 / 销售团队：高转化卖点迁移")
    lines.append("- 客服团队：常见问题与售后反馈同步\n")

    lines.append("## 十二、飞书通知文案\n")
    lines.append(generate_feishu_message(overall, video_metrics, exceptions))
    lines.append("\n")

    lines.append("## 十三、SOP / 复盘沉淀建议\n")
    lines.append(generate_sop_suggestions(exceptions))
    return "\n".join(lines)


def generate_feishu_message(overall: Dict[str, float], video_metrics: pd.DataFrame, exceptions: pd.DataFrame) -> str:
    top = video_metrics.sort_values("roi", ascending=False).head(1)
    risky = exceptions[exceptions["priority"].isin(["P0", "P1"])] if not exceptions.empty else pd.DataFrame()
    if top.empty:
        return "【今日千川素材提醒】当前数据不足以判断优质素材，请补充投放结果和秒级点击数据。"
    r = top.iloc[0]
    msg = (
        "【今日千川素材异常提醒】\n\n"
        f"今日 {r.get('product_name', '')} 相关视频 {r.get('video_id')} 表现较好，ROI {r.get('roi', 0):.2f}，"
        f"点击高峰集中在第 {r.get('peak_second', 0):.1f} 秒，初步判断“{r.get('peak_position_type', '关键画面')}”对点击有明显促进。"
        "建议内容团队复用该素材开头结构继续产出变体素材，投放同学小预算测试后再放量。"
    )
    if not risky.empty:
        e = risky.iloc[0]
        msg += (
            f"\n\n同时 {e.get('video_id')} 存在「{e.get('exception_type')}」问题，{e.get('risk_reason')}。"
            f"建议 {e.get('owner_team')} 同步处理。"
        )
    return msg


def generate_sop_suggestions(exceptions: pd.DataFrame) -> str:
    sections = []
    sections.append("### 场景一：高点击低转化素材处理 SOP\n")
    sections.append("**触发条件**：CTR 高于整体均值，但 CVR 和 ROI 低于整体均值。")
    sections.append("**处理步骤**：投放确认流量来源；内容复盘高峰秒点画面；商品确认价格和权益；直播/销售检查承接路径；连续低转化则降预算或更换承接。")
    sections.append("**需要同步的角色**：投放、内容、商品、直播、销售、客服。")
    sections.append("**复盘字段**：video_id、creative_id、peak_second、peak_frame、ctr、cvr、roi、核心问题、处理动作、是否进入素材库。\n")

    sections.append("### 场景二：高消耗低 ROI 素材止损 SOP\n")
    sections.append("**触发条件**：消耗高于整体均值，ROI 低于 1 或连续下降。")
    sections.append("**处理步骤**：投放判断是否降预算；运营负责人确认测试价值；内容复盘开头、卖点和 CTA；商品确认价格承接；连续 2 天不达标则停止放量。\n")

    sections.append("### 场景三：爆款开头结构复用 SOP\n")
    sections.append("**触发条件**：点击高峰出现在前 3 秒，CTR 高于整体均值，ROI 不低于整体均值。")
    sections.append("**处理步骤**：截取前三秒关键帧；提取字幕、口播和画面元素；标注开头类型；内容团队产出 3-5 条变体；投放团队小预算测试。")
    return "\n".join(sections)
