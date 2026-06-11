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

DATA_URL = "https://www.zsagent01.com/data/data.js"


def fetch_data() -> dict:
    """从 zsagent01.com 获取原始 JS 数据并解析为 dict。"""
    with urllib.request.urlopen(DATA_URL, timeout=15) as resp:
        raw = resp.read().decode("utf-8")
    # 去掉 window.__ANCHOR_DATA__ = 前缀和末尾分号
    raw = re.sub(r"^window\.__ANCHOR_DATA__\s*=\s*", "", raw.strip())
    raw = raw.rstrip(";")
    return json.loads(raw)


def mio_label(score_str: str) -> str:
    """将 '4 4 4 4' 转为 [●适宜, ●一般, ●较差, ●恶劣] 格式。"""
    labels = {"4": "●适宜", "3": "●一般", "2": "●较差", "1": "●恶劣"}
    parts = score_str.split()
    return " | ".join(labels.get(p, p) for p in parts)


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


def print_summary(data: dict):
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
        # 取第一个窗口作为当前适航参考
        cur = forecasts[0]
        print(f"\n【{name}】")
        print(f"  当前窗口 ({cur.get('Time', '?')}): "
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


def filter_anchor_and_time(data: dict, anchor_name: str, time_kw: str):
    anchors = data.get("anchors", {})
    matched = {k: v for k, v in anchors.items() if anchor_name in k}
    if not matched:
        print(f"未找到锚地: {anchor_name}，可用: {', '.join(anchors.keys())}")
        return
    for name, info in matched.items():
        forecasts = info.get("PreciseForecast", [])
        # 过滤包含时间关键词的窗口
        filtered = [w for w in forecasts if time_kw in w.get("Time", "")]
        if not filtered:
            print(f"\n【{name}】未找到包含 '{time_kw}' 的窗口，显示全部:")
            filtered = forecasts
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
