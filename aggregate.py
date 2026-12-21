#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
v2ray 订阅聚合器 (v2ray Subscription Aggregator)

抓取多个公开免费的 v2ray / vless / ss / trojan / hysteria2 / anytls 订阅源，
解码、过滤、去重后输出：
  - sub.txt    : base64 编码的聚合订阅（把本仓库 raw 地址作为订阅地址填入客户端即可）
  - nodes.txt  : 纯文本节点列表（一行一个链接，便于查看）
  - stats.json : 本次运行统计（节点数、各来源状态等）
并同步更新 README.md 的状态区块。

仅使用 Python 标准库，便于在 GitHub Actions 中每日自动运行，无需安装依赖。
"""
import base64
import json
import os
import re
import ssl
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta

# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------
BJ = timezone(timedelta(hours=8))           # 北京时区：日期类订阅按北京时间取“今天”
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
FALLBACK_DAYS = 7                            # 日期类源：当天取不到时向前回退的最大天数
RETRIES = 3                                  # 每个 URL 的网络重试次数
TIMEOUT = 30                                 # 单次请求超时（秒）

# 保留的代理协议；其余（https/socks5/http 等杂项）一律过滤
SCHEMES = ["vmess", "vless", "trojan", "ss", "shadowsocks", "hysteria2",
           "hysteria", "anytls", "ssr", "tuic", "wireguard"]
LINK_RE = re.compile(r"^(" + "|".join(SCHEMES) + r")://", re.IGNORECASE)

# 订阅源列表。dated=True 的源，URL 中的日期按运行当天（北京时间）动态生成；
# 若当天文件不存在（404）则自动向前回退 FALLBACK_DAYS 天，全部失败则跳过该源。
SOURCES = [
    {"name": "peasoft/NoMoreWalls",
     "url": "https://raw.githubusercontent.com/peasoft/NoMoreWalls/master/list.txt"},
    {"name": "free-nodes/v2rayfree",
     "url": "https://raw.githubusercontent.com/free-nodes/v2rayfree/main/sub"},
    {"name": "zhuhaiuk/free-nodes",
     "url": "https://raw.githubusercontent.com/zhuhaiuk/free-nodes/main/nodes.txt"},
    {"name": "absslk",
     "url": "https://yivd7j.absslk.xyz/4ea5939385ac29124f1e0634f8f03c2d"},
    {"name": "snakem982/proxypool",
     "url": "https://raw.githubusercontent.com/snakem982/proxypool/main/source/v2ray-2.txt"},
    {"name": "ripaojiedian/freenode",
     "url": "https://raw.githubusercontent.com/ripaojiedian/freenode/main/sub"},
    {"name": "Pawdroid/Free-servers",
     "url": "https://raw.githubusercontent.com/Pawdroid/Free-servers/main/sub"},
    {"name": "clashgithub",
     "dated": True,
     "tpl": "https://clashgithub.com/wp-content/uploads/rss/{ymd}.txt"},
    {"name": "v2rayshare",
     "dated": True,
     "tpl": "https://static.v2rayshare.net/{ym}-{ymd}.txt"},
    {"name": "wanzhuanmi",
     "dated": True,
     "tpl": "https://nodesub.wanzhuanmi.com/{y}/{m}/wzjd-{ymd}.txt"},
]

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------------------
# 网络抓取
# ---------------------------------------------------------------------------
def fetch(url, timeout=TIMEOUT, retries=RETRIES):
    """抓取一个 URL，返回文本；失败返回 None。404 不重试（便于日期回退）。"""
    ctx = ssl.create_default_context()
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA,
                "Accept": "*/*",
                "Accept-Language": "en-US,en;q=0.9",
            })
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                raw = resp.read()
                ctype = resp.headers.get("Content-Type", "") or ""
                enc = "utf-8"
                m = re.search(r"charset=([\w-]+)", ctype, re.IGNORECASE)
                if m:
                    enc = m.group(1)
                try:
                    return raw.decode(enc, errors="replace")
                except LookupError:
                    return raw.decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None            # 文件不存在，交给日期回退逻辑
            last_err = "HTTP %s" % e.code
        except Exception as e:         # noqa: BLE001
            last_err = repr(e)
        if attempt < retries - 1:
            time.sleep(1.5 * (attempt + 1))
    sys.stderr.write("[warn] fetch failed: %s (%s)\n" % (url, last_err))
    return None


# ---------------------------------------------------------------------------
# 解析：base64 解码 + 提取代理链接
# ---------------------------------------------------------------------------
def try_b64(text):
    """尝试把整段文本当作 base64 解码；不像 base64 或解码失败返回 None。"""
    t = re.sub(r"\s+", "", text)
    if not t or not re.fullmatch(r"[A-Za-z0-9+/=]+", t):
        return None
    try:
        pad = t + "=" * ((4 - len(t) % 4) % 4)
        return base64.b64decode(pad).decode("utf-8", errors="replace")
    except Exception:                  # noqa: BLE001
        return None


def extract_links(text):
    """从订阅内容中提取代理链接列表。内容可能是 base64，也可能本身就是明文。"""
    candidates = []
    decoded = try_b64(text)
    if decoded is not None:
        candidates.append(decoded)
    candidates.append(text)            # 明文兜底
    for cand in candidates:
        links = [ln.strip() for ln in cand.splitlines()
                 if ln.strip() and LINK_RE.match(ln.strip())]
        if links:
            return links
    return []


def dedup_key(link):
    """去重指纹：去掉 #备注；vmess 进一步解码出 add:port:id 作为指纹。"""
    base = link.split("#", 1)[0]
    m = re.match(r"vmess://([A-Za-z0-9+/=]+)", link, re.IGNORECASE)
    if m:
        dec = try_b64(m.group(1))
        if dec:
            try:
                j = json.loads(dec)
                return "vmess|%s|%s|%s" % (j.get("add", ""), j.get("port", ""), j.get("id", ""))
            except Exception:          # noqa: BLE001
                pass
    return base


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def build_source_url(tpl, d):
    """根据日期模板生成 URL。占位符：{ymd}=YYYYMMDD {ym}=YYYY-MM {y}=YYYY {m}=MM"""
    return tpl.format(
        ymd=d.strftime("%Y%m%d"),
        ym="%04d-%02d" % (d.year, d.month),
        y=str(d.year),
        m="%02d" % d.month,
    )


def collect_source(src):
    """抓取单个源，返回 (links, meta)。meta 含 status/url/nodes。"""
    name = src["name"]
    if src.get("dated"):
        today = datetime.now(BJ).date()
        for back in range(0, FALLBACK_DAYS + 1):
            d = today - timedelta(days=back)
            url = build_source_url(src["tpl"], d)
            txt = fetch(url)
            if txt is None:
                continue               # 404/失败 -> 尝试更早日期
            links = extract_links(txt)
            if links:
                return links, {"name": name, "status": "ok", "url": url,
                               "date": str(d), "nodes": len(links)}
            # 200 但无有效链接：继续尝试更早日期
        return [], {"name": name, "status": "failed", "url": src["tpl"],
                    "date": None, "nodes": 0}
    else:
        txt = fetch(src["url"])
        if txt is None:
            return [], {"name": name, "status": "failed", "url": src["url"],
                        "date": None, "nodes": 0}
        links = extract_links(txt)
        return links, {"name": name, "status": "ok" if links else "empty",
                       "url": src["url"], "date": None, "nodes": len(links)}


def main():
    today_bj = datetime.now(BJ)
    all_links = []
    source_stats = []
    total_raw = 0

    print("=== v2ray 订阅聚合器 ===")
    print("运行时间(北京): %s" % today_bj.strftime("%Y-%m-%d %H:%M:%S"))
    print("-" * 60)

    for src in SOURCES:
        links, meta = collect_source(src)
        all_links.extend(links)
        total_raw += len(links)
        source_stats.append(meta)
        icon = "✅" if meta["status"] == "ok" else ("⚠️" if meta["status"] == "empty" else "❌")
        extra = " date=%s" % meta["date"] if meta.get("date") else ""
        print("%s %-24s nodes=%-4d%s" % (icon, meta["name"], meta["nodes"], extra))

    # 去重（保留首次出现，维持顺序）
    seen = {}
    ordered_keys = []
    for link in all_links:
        k = dedup_key(link)
        if k not in seen:
            seen[k] = link
            order_key = k
            ordered_keys.append(order_key)
    final_links = [seen[k] for k in ordered_keys]

    print("-" * 60)
    print("原始节点总数: %d" % total_raw)
    print("去重后节点数: %d" % len(final_links))

    if not final_links:
        sys.stderr.write("[error] 所有源均无有效节点，退出且不覆盖现有输出。\n")
        sys.exit(1)

    # 输出 base64 订阅
    sub_b64 = base64.b64encode("\n".join(final_links).encode("utf-8")).decode("ascii")
    with open(os.path.join(BASE_DIR, "sub.txt"), "w", encoding="utf-8") as f:
        f.write(sub_b64 + "\n")
    with open(os.path.join(BASE_DIR, "nodes.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(final_links) + "\n")

    # 统计信息
    stats = {
        "generated_at": today_bj.strftime("%Y-%m-%d %H:%M:%S"),
        "timezone": "Asia/Shanghai",
        "node_count": len(final_links),
        "raw_total": total_raw,
        "sources": source_stats,
    }
    with open(os.path.join(BASE_DIR, "stats.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(stats, ensure_ascii=False, indent=2) + "\n")

    # 更新 README 状态区块
    update_readme(stats, source_stats)

    print("已生成: sub.txt / nodes.txt / stats.json，并更新 README 状态。")
    print("订阅地址: https://raw.githubusercontent.com/<owner>/<repo>/main/sub.txt")


def update_readme(stats, source_stats):
    """把运行状态写入 README.md 中 STATUS 标记之间。"""
    begin = "<!-- STATUS:BEGIN -->"
    end = "<!-- STATUS:END -->"
    path = os.path.join(BASE_DIR, "README.md")
    if not os.path.exists(path):
        return
    try:
        with open(path, encoding="utf-8") as f:
            readme = f.read()
    except Exception:                  # noqa: BLE001
        return

    lines = [
        "**节点数量**: %d" % stats["node_count"],
        "",
        "**更新时间（北京时间）**: %s" % stats["generated_at"],
        "",
        "| 来源 | 状态 | 节点数 |",
        "|---|---|---|",
    ]
    for s in source_stats:
        icon = "✅" if s["status"] == "ok" else ("⚠️" if s["status"] == "empty" else "❌")
        nodes = s["nodes"]
        name = s["name"]
        lines.append("| %s | %s | %d |" % (name, icon, nodes))
    block = "\n".join(lines)
    new = re.sub(
        re.escape(begin) + r".*?" + re.escape(end),
        lambda m: begin + "\n" + block + "\n" + end,
        readme, flags=re.DOTALL,
    )
    if new != readme:
        with open(path, "w", encoding="utf-8") as f:
            f.write(new)


if __name__ == "__main__":
    main()