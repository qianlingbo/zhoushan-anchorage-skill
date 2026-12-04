#!/usr/bin/env python3
"""
舟山锚地供油指数查询脚本
用法:
  python3 query.py                    # 全部锚地摘要
  python3 query.py <锚地名>           # 查询特定锚地
  python3 query.py <锚地名> <时间词>  # 查询特定锚地+时间窗口
"""
import sys
import json
import re
import urllib.request
from datetime import date, datetime, timedelta, timezone

DATA_URL = "https://www.zsagent01.com/data/data.js"


# Contemporary Zhoushan forecasts use Beijing time (UTC+08:00).
BEIJING = timezone(timedelta(hours=8), "北京时间")
SLOT = re.compile(r"(\d{1,2})日\s*(\d{1,2})时\s*[-－–—~～至]\s*(?:(\d{1,2})日\s*)?(\d{1,2})时")
CLOCK = re.compile(r"(?:(今天|今日|明天|明日|后天|次日)\s*|(\d{1,2})日\s*|(\d{4}-\d{2}-\d{2})\s+)?(\d{1,2})(?:[:：](\d{2})|时(?:(\d{1,2})分?)?)")
DAY_OFFSETS = {"今天": 0, "今日": 0, "明天": 1, "明日": 1, "次日": 1, "后天": 2}


def issue_date(data: dict):
    code = str(data.get("publishCode") or "")
    issued = re.match(r"(\d{4})年(\d{1,2})月(\d{1,2})日", str(data.get("publishTime") or ""))
    try:
        if re.fullmatch(r"\d{10}", code):
            return datetime.strptime(code, "%Y%m%d%H").date()
    except ValueError:
        pass
    try:
        if issued:
            return date(*map(int, issued.groups()))
    except ValueError:
        pass
    return None


def forecast_day(day, issued, last_offset):
    for offset in range(-1, last_offset + 1):
        candidate = issued + timedelta(days=offset)
        if candidate.day == int(day):
            return candidate
    return None


def slot_bounds(label: str, issued: date):
    m = SLOT.fullmatch(str(label).strip())
    if not m or issued is None:
        return None
    day, hour, end_day, end_hour = m.groups()
    hour, end_hour = int(hour), int(end_hour)
    if hour > 23 or end_hour > 24:
        return None
    # Month-less labels are tied to issuance, never the person's local clock.
    # A single forecast cannot span months; these slots cover only a few days.
    start_day = forecast_day(day, issued, 14)
    if start_day is None:
        return None
    last_day = start_day
    if end_day is not None:
        if int(end_day) != start_day.day:
            last_day += timedelta(days=1)
            if last_day.day != int(end_day):
                return None
        elif end_hour <= hour:
            return None
    elif end_hour < hour:
        last_day += timedelta(days=1)
    start = datetime(start_day.year, start_day.month, start_day.day, hour, tzinfo=BEIJING)
    end = datetime(last_day.year, last_day.month, last_day.day, tzinfo=BEIJING) + timedelta(hours=end_hour)
    return (start, end) if timedelta(0) < end - start <= timedelta(days=1) else None


def matching_window(forecasts, issued, at):
    for row in forecasts:
        bounds = slot_bounds(row.get("Time", ""), issued)
        if bounds and bounds[0] <= at < bounds[1]:
            return row
    return None


def forecast_query(text, issued, today):
    """Interpret a clock query in Beijing time; return None for a textual filter."""
    m = CLOCK.fullmatch(text)
    if not m:
        return None
    word, day, iso, hour, minute, zh_minute = m.groups()
    hour, minute = int(hour), int(minute or zh_minute or 0)
    if hour > 23 or minute > 59:
        raise ValueError("时间应在 00:00–23:59 之间")
    target = today
    if word:
        target += timedelta(days=DAY_OFFSETS[word])
    elif iso:
        target = date.fromisoformat(iso)
    elif day:
        if issued is None:
            raise ValueError("缺少有效的发布时间，无法确定日期")
        target = forecast_day(day, issued, 15)
        if target is None:
            raise ValueError("指定日期不在这期预报范围内")
    return datetime(target.year, target.month, target.day, hour, minute, tzinfo=BEIJING)


def fetch_data() -> dict:
    """从 zsagent01.com 获取原始 JS 数据并解析为 dict。"""
    with urllib.request.urlopen(DATA_URL, timeout=15) as resp:
        raw = resp.read().decode("utf-8")
    # 去掉 window.__ANCHOR_DATA__ = 前缀和末尾分号
    raw = re.sub(r"^window\.__ANCHOR_DATA__\s*=\s*", "", raw.strip())
    raw = raw.rstrip(";")
    return json.loads(raw)


def mio_label(score_str: str) -> str:
    """按风力、阵风、浪高、能见度顺序标注单个窗口的四项评分。"""
    labels = {"4": "●适宜", "3": "●一般", "2": "●较差", "1": "●恶劣"}
    parts = score_str.split()
    factors = ("风力", "阵风", "浪高", "能见度")
    if len(parts) != len(factors) or any(p not in labels for p in parts):
        return "暂无完整评分"
    return " | ".join(f"{factor} {labels[p]}" for factor, p in zip(factors, parts))


def format_window(w: dict) -> str:
    ts   = w.get("Time", "?")
    wind = w.get("WindDirect", "?")
    spd  = w.get("WindSpeed", "?")
    avg  = w.get("WindSpeedAvg", "?")
    wave = w.get("WindWave", "?")
    vis  = w.get("Vis", "?")
    mio  = w.get("Riskrating", "?")
    return (f"  时间: {ts}\n"
            f"  风向: {wind}（最大{spd}m/s，平均{avg}m/s）\n"
            f"  风浪: {wave}  |  能见度: {vis}\n"
            f"  MIO评分: {mio_label(mio)}")


def print_summary(data: dict, now=None):
    now = now or datetime.now(BEIJING)
    issued = issue_date(data)
    anchors = data.get("anchors", {})
    print("=" * 60)
    print(f"数据来源: {data.get('source', '?')}")
    print(f"发布时间: {data.get('publishTime', '?')}")
    print(f"本地更新: {data.get('lastUpdated', '?')}")
    if data.get("sourceUnavailable"):
        print("⚠️  数据源暂不可用（使用缓存）")
    print("=" * 60)
    for name, info in anchors.items():
        forecasts = info.get("PreciseForecast", [])
        if not forecasts:
            print(f"\n【{name}】无预报数据")
            continue
        cur = matching_window(forecasts, issued, now)
        print(f"\n【{name}】")
        if cur is None:
            print("  当前窗口（北京时间）：无覆盖当前时刻的预报")
        else:
            print(f"  当前窗口 ({cur.get('Time', '?')}, 北京时间): "
                  f"{cur.get('WindDirect', '?')} {cur.get('WindSpeedAvg', '?')}m/s "
                  f"| 能见度 {cur.get('Vis', '?')} | 风浪 {cur.get('WindWave', '?')}")
            print(f"  MIO评分: {mio_label(cur.get('Riskrating', '?'))}")
        # 列出所有窗口简要
        print(f"  全部窗口 ({len(forecasts)}个):")
        for f in forecasts:
            ts  = f.get("Time", "?")
            mio = f.get("Riskrating", "?")
            wind = f.get("WindDirect", "?")
            print(f"    {ts}  {wind:10s}  MIO:{mio}")


def filter_anchor(data: dict, anchor_name: str):
    anchors = data.get("anchors", {})
    # 部分匹配锚地名称
    matched = {k: v for k, v in anchors.items() if anchor_name in k}
    if not matched:
        print(f"未找到锚地: {anchor_name}，可用: {', '.join(anchors.keys())}")
        return
    for name, info in matched.items():
        forecasts = info.get("PreciseForecast", [])
        print(f"\n{'=' * 60}")
        print(f"【{name}】  共 {len(forecasts)} 个时间窗口")
        for w in forecasts:
            print(f"\n{format_window(w)}")


def filter_anchor_and_time(data: dict, anchor_name: str, time_kw: str, now=None):
    now = (now or datetime.now(BEIJING)).astimezone(BEIJING)
    issued = issue_date(data)
    time_kw = time_kw.strip()
    anchors = data.get("anchors", {})
    matched = {k: v for k, v in anchors.items() if anchor_name in k}
    if not matched:
        print(f"未找到锚地: {anchor_name}，可用: {', '.join(anchors.keys())}")
        return
    print(f"发布时间: {data.get('publishTime', '?')}（北京时间）")
    if data.get("sourceUnavailable"):
        print("⚠️  数据源暂不可用（使用缓存）")
    if not time_kw:
        print("请输入查询时间，例如 14:00 或 明天08时。")
        return
    try:
        target = forecast_query(time_kw, issued, now.date())
    except ValueError as error:
        print(f"查询时间无效：{error}")
        return
    for name, info in matched.items():
        forecasts = info.get("PreciseForecast", [])
        if target is not None:
            row = matching_window(forecasts, issued, target)
            filtered = [row] if row is not None else []
            query_label = f"{target:%Y-%m-%d %H:%M}（北京时间）"
        else:
            filtered = [w for w in forecasts if time_kw in w.get("Time", "")]
            query_label = time_kw
        print(f"\n【{name}】")
        if not filtered:
            print(f"  没有匹配 {query_label} 的预报窗口。")
            continue
        for w in filtered:
            print(f"\n{format_window(w)}")


def main():
    print("正在从 https://www.zsagent01.com/ 获取数据...\n")
    try:
        data = fetch_data()
    except Exception as e:
        print(f"获取数据失败: {e}")
        sys.exit(1)

    args = sys.argv[1:]

    if len(args) == 0:
        print_summary(data)
    elif len(args) == 1:
        filter_anchor(data, args[0])
    elif len(args) >= 2:
        filter_anchor_and_time(data, args[0], args[1])
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
