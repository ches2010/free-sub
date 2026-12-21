#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
v2ray & Clash Meta 订阅聚合器

抓取多个公开免费订阅源，整合去重后输出：
  - sub.txt    : base64 编码的 v2ray 系聚合订阅（vmess/vless/ss/trojan/hysteria2/anytls 等链接）
  - nodes.txt  : v2ray 系明文节点列表（一行一个链接）
  - clash.yaml : Clash Meta (Mihomo) 聚合同（proxies + 分组 + 基础规则）
  - stats.json : 本次运行统计
并同步更新 README.md 的状态区块。

Clash 聚合逻辑：
  - Clash YAML 源：解析 proxies 并过滤 http/socks5 等杂项；
  - v2ray 链接源（如 Pawdroid、wanzhuanmi）：自动转换为 Clash 代理对象；
  - 跨源去重（按去掉 name 的配置指纹），并对重名节点自动加序号。

仅依赖 Python 标准库 + PyYAML（工作流中自动 pip install），便于 GitHub Actions 每日运行。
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
import urllib.parse
from datetime import datetime, timezone, timedelta

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False

# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------
BJ = timezone(timedelta(hours=8))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
FALLBACK_DAYS = 7
RETRIES = 3
TIMEOUT = 30

# v2ray 系保留协议
SCHEMES = ["vmess", "vless", "trojan", "ss", "shadowsocks", "hysteria2",
           "hysteria", "anytls", "ssr", "tuic", "wireguard"]
LINK_RE = re.compile(r"^(" + "|".join(SCHEMES) + r")://", re.IGNORECASE)

# Clash 保留的代理类型（过滤 http/https/socks5 等杂项）
CLASH_KEEP_TYPES = {"vmess", "vless", "trojan", "ss", "shadowsocks",
                    "hysteria", "hysteria2", "anytls", "ssr", "tuic", "wireguard"}

# v2ray 订阅源（dated=True 的按北京时间动态生成日期，失败回退 FALLBACK_DAYS 天）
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

# Clash Meta 订阅源
CLASH_SOURCES = [
    {"name": "peasoft/NoMoreWalls (meta)",
     "url": "https://raw.githubusercontent.com/peasoft/NoMoreWalls/master/list.meta.yml"},
    {"name": "zhuhaiuk/free-nodes",
     "url": "https://raw.githubusercontent.com/zhuhaiuk/free-nodes/main/clash_config.yaml"},
    {"name": "absslk",
     "url": "https://yivd7j.absslk.xyz/4ea5939385ac29124f1e0634f8f03c2d"},
    {"name": "snakem982/proxypool",
     "url": "https://raw.githubusercontent.com/snakem982/proxypool/main/source/clash-meta-2.yaml"},
    {"name": "ripaojiedian/freenode",
     "url": "https://raw.githubusercontent.com/ripaojiedian/freenode/main/clash"},
    {"name": "Pawdroid/Free-servers",
     "url": "https://raw.githubusercontent.com/Pawdroid/Free-servers/main/sub"},
    {"name": "clashgithub",
     "dated": True,
     "tpl": "https://clashgithub.com/wp-content/uploads/rss/{ymd}.yml"},
    {"name": "v2rayshare",
     "dated": True,
     "tpl": "https://static.v2rayshare.net/{ym}-{ymd}.yaml"},
    {"name": "wanzhuanmi",
     "dated": True,
     "tpl": "https://nodesub.wanzhuanmi.com/{y}/{m}/wzjd-{ymd}.txt"},
]

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------------------
# 网络抓取
# ---------------------------------------------------------------------------
def _fetch_nocache(url, timeout=TIMEOUT, retries=RETRIES):
    ctx = ssl.create_default_context()
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9"})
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
                return None
            last_err = "HTTP %s" % e.code
        except Exception as e:
            last_err = repr(e)
        if attempt < retries - 1:
            time.sleep(1.5 * (attempt + 1))
    sys.stderr.write("[warn] fetch failed: %s (%s)\n" % (url, last_err))
    return None


FETCH_CACHE = {}


def fetch(url, timeout=TIMEOUT, retries=RETRIES):
    """带缓存的抓取：同一 URL 在 v2ray/clash 两部分间只抓一次。"""
    if url in FETCH_CACHE:
        return FETCH_CACHE[url]
    result = _fetch_nocache(url, timeout=timeout, retries=retries)
    FETCH_CACHE[url] = result
    return result


def try_b64(text):
    t = re.sub(r"\s+", "", text)
    if not t or not re.fullmatch(r"[A-Za-z0-9+/=]+", t):
        return None
    try:
        pad = t + "=" * ((4 - len(t) % 4) % 4)
        return base64.b64decode(pad).decode("utf-8", errors="replace")
    except Exception:
        return None


def extract_links(text):
    candidates = []
    decoded = try_b64(text)
    if decoded is not None:
        candidates.append(decoded)
    candidates.append(text)
    for cand in candidates:
        links = [ln.strip() for ln in cand.splitlines()
                 if ln.strip() and LINK_RE.match(ln.strip())]
        if links:
            return links
    return []


def build_source_url(tpl, d):
    return tpl.format(
        ymd=d.strftime("%Y%m%d"),
        ym="%04d-%02d" % (d.year, d.month),
        y=str(d.year),
        m="%02d" % d.month,
    )


def fetch_source_content(src):
    """抓取一个源（日期类自动回退）。返回 (content|None, meta)。"""
    name = src["name"]
    if src.get("dated"):
        today = datetime.now(BJ).date()
        for back in range(0, FALLBACK_DAYS + 1):
            d = today - timedelta(days=back)
            url = build_source_url(src["tpl"], d)
            txt = fetch(url)
            if txt is not None and txt.strip():
                return txt, {"name": name, "status": "ok", "url": url, "date": str(d)}
        return None, {"name": name, "status": "failed", "url": src["tpl"], "date": None}
    txt = fetch(src["url"])
    if txt is None:
        return None, {"name": name, "status": "failed", "url": src["url"], "date": None}
    return txt, {"name": name, "status": "ok", "url": src["url"], "date": None}


# ---------------------------------------------------------------------------
# v2ray 链接聚合
# ---------------------------------------------------------------------------
def dedup_key(link):
    base = link.split("#", 1)[0]
    m = re.match(r"vmess://([A-Za-z0-9+/=]+)", link, re.IGNORECASE)
    if m:
        dec = try_b64(m.group(1))
        if dec:
            try:
                j = json.loads(dec)
                return "vmess|%s|%s|%s" % (j.get("add", ""), j.get("port", ""), j.get("id", ""))
            except Exception:
                pass
    return base


def aggregate_v2ray():
    all_links = []
    source_stats = []
    total_raw = 0
    for src in SOURCES:
        content, meta = fetch_source_content(src)
        links = extract_links(content) if content else []
        all_links.extend(links)
        total_raw += len(links)
        meta["nodes"] = len(links)
        if meta["status"] == "ok" and not links:
            meta["status"] = "empty"
        source_stats.append(meta)
    seen = {}
    ordered = []
    for link in all_links:
        k = dedup_key(link)
        if k not in seen:
            seen[k] = link
            ordered.append(k)
    final = [seen[k] for k in ordered]
    return final, {"raw_total": total_raw, "node_count": len(final), "sources": source_stats}


# ---------------------------------------------------------------------------
# v2ray 链接 -> Clash 代理对象 转换
# ---------------------------------------------------------------------------
def parse_qs(qs):
    d = {}
    for part in qs.split("&"):
        if not part:
            continue
        if "=" in part:
            k, v = part.split("=", 1)
        else:
            k, v = part, ""
        try:
            d[urllib.parse.unquote(k)] = urllib.parse.unquote(v)
        except Exception:
            d[k] = v
    return d


def _split_authority(rest):
    """拆分 user@host:port[/path][?query]，返回 (user, host, port, query_dict, remark_unused)。"""
    m = re.match(r"^([^@]*)@([^:/]+):(\d+)(.*)$", rest)
    if not m:
        return None
    user, host, port, tail = m.group(1), m.group(2), m.group(3), m.group(4)
    qs = tail.split("?", 1)[1] if "?" in tail else ""
    return user, host, int(port), parse_qs(qs)


def _add_transport(p, net, q):
    net = (net or "tcp").lower()
    if net == "ws":
        p["network"] = "ws"
        ws = {"path": q.get("path") or "/"}
        if q.get("host"):
            ws["headers"] = {"Host": q["host"]}
        p["ws-opts"] = ws
    elif net == "grpc":
        p["network"] = "grpc"
        p["grpc-service-name"] = q.get("path") or q.get("service-name") or q.get("serviceName") or ""
    elif net in ("h2", "http"):
        p["network"] = "h2"
        if q.get("host"):
            p["ws-opts"] = {"path": q.get("path") or "/", "headers": {"Host": q["host"]}}


def v2ray_to_clash(link):
    m = re.match(r"^([a-z0-9]+)://(.*)$", link, re.IGNORECASE)
    if not m:
        return None
    scheme = m.group(1).lower()
    rest = m.group(2)
    remark = ""
    if "#" in rest:
        rest, _, rk = rest.partition("#")
        try:
            remark = urllib.parse.unquote(rk)
        except Exception:
            remark = rk
    try:
        if scheme == "vmess":
            dec = try_b64(rest)
            if not dec:
                return None
            j = json.loads(dec)
            p = {"type": "vmess", "server": j.get("add"), "port": int(j.get("port", 0)),
                 "uuid": j.get("id"), "alterId": int(j.get("aid", 0) or 0),
                 "cipher": j.get("scy") or "auto"}
            p["name"] = j.get("ps") or remark or "vmess"
            tls = j.get("tls")
            if str(tls).lower() in ("tls", "1") or tls is True:
                p["tls"] = True
                sni = j.get("sni") or j.get("peer")
                if sni:
                    p["servername"] = sni
                if j.get("alpn"):
                    p["alpn"] = [x for x in str(j["alpn"]).split(",") if x]
                fp = j.get("fingerprint") or j.get("fp")
                if fp:
                    p["client-fingerprint"] = fp
            _add_transport(p, j.get("net"), j if isinstance(j, dict) else {})
            # vmess 的 transport 参数在 JSON 里（host/path/type）
            if p.get("network") == "ws":
                ws = p.get("ws-opts", {"path": "/"})
                if j.get("host"):
                    ws.setdefault("headers", {})["Host"] = j["host"]
                if j.get("path"):
                    ws["path"] = j["path"]
                p["ws-opts"] = ws
            return p

        if scheme == "vless":
            sp = _split_authority(rest)
            if not sp:
                return None
            uuid, host, port, q = sp
            p = {"type": "vless", "server": host, "port": port, "uuid": uuid,
                 "encryption": q.get("encryption", "none")}
            p["name"] = remark or "vless"
            if q.get("flow"):
                p["flow"] = q["flow"]
            security = (q.get("security") or "").lower()
            if security in ("tls", "reality"):
                p["tls"] = True
                if q.get("sni"):
                    p["servername"] = q["sni"]
                if str(q.get("allowInsecure", q.get("insecure", ""))) in ("1", "true"):
                    p["skip-cert-verify"] = True
                fp = q.get("fp") or q.get("client-fingerprint")
                if fp:
                    p["client-fingerprint"] = fp
                if security == "reality":
                    ro = {}
                    if q.get("pbk"):
                        ro["public-key"] = q["pbk"]
                    if q.get("sid"):
                        ro["short-id"] = q["sid"]
                    if ro:
                        p["reality-opts"] = ro
            _add_transport(p, q.get("type"), q)
            return p

        if scheme == "ss":
            sp = _split_authority(rest)
            if not sp:
                return None
            userinfo, host, port, q = sp
            dec = try_b64(userinfo)
            method = password = None
            if dec and ":" in dec:
                method, password = dec.split(":", 1)
            elif ":" in userinfo:
                method, password = userinfo.split(":", 1)
            if not method or not password:
                return None
            p = {"type": "ss", "server": host, "port": port,
                 "cipher": method, "password": password}
            p["name"] = remark or "ss"
            return p

        if scheme == "trojan":
            sp = _split_authority(rest)
            if not sp:
                return None
            password, host, port, q = sp
            p = {"type": "trojan", "server": host, "port": port,
                 "password": urllib.parse.unquote(password)}
            p["name"] = remark or "trojan"
            if q.get("sni"):
                p["sni"] = q["sni"]
            if str(q.get("allowInsecure", q.get("insecure", ""))) in ("1", "true"):
                p["skip-cert-verify"] = True
            _add_transport(p, q.get("type") or q.get("transport"), q)
            return p

        if scheme == "hysteria2":
            sp = _split_authority(rest)
            if not sp:
                return None
            password, host, port, q = sp
            p = {"type": "hysteria2", "server": host, "port": port,
                 "password": urllib.parse.unquote(password)}
            p["name"] = remark or "hysteria2"
            if q.get("sni"):
                p["sni"] = q["sni"]
            if str(q.get("insecure", "")) in ("1", "true"):
                p["skip-cert-verify"] = True
            if q.get("obfs"):
                p["obfs"] = q["obfs"]
            if q.get("obfs-password"):
                p["obfs-password"] = q["obfs-password"]
            if q.get("alpn"):
                p["alpn"] = [x for x in q["alpn"].split(",") if x]
            return p

        if scheme == "hysteria":
            sp = _split_authority(rest)
            if not sp:
                return None
            auth, host, port, q = sp
            p = {"type": "hysteria", "server": host, "port": port}
            if auth:
                p["auth"] = urllib.parse.unquote(auth)
            p["name"] = remark or "hysteria"
            try:
                if q.get("upmbps"):
                    p["up-mbps"] = int(float(q["upmbps"]))
                if q.get("downmbps"):
                    p["down-mbps"] = int(float(q["downmbps"]))
            except Exception:
                pass
            if q.get("sni"):
                p["sni"] = q["sni"]
            if str(q.get("insecure", "")) in ("1", "true"):
                p["skip-cert-verify"] = True
            if q.get("alpn"):
                p["alpn"] = [x for x in q["alpn"].split(",") if x]
            if q.get("obfs"):
                p["obfs"] = q["obfs"]
            if q.get("obfs-param"):
                p["obfs-param"] = q["obfs-param"]
            return p

        if scheme == "anytls":
            sp = _split_authority(rest)
            if not sp:
                return None
            password, host, port, q = sp
            p = {"type": "anytls", "server": host, "port": port,
                 "password": urllib.parse.unquote(password)}
            p["name"] = remark or "anytls"
            if q.get("sni"):
                p["sni"] = q["sni"]
            if str(q.get("insecure", "")) in ("1", "true"):
                p["skip-cert-verify"] = True
            if q.get("fp"):
                p["client-fingerprint"] = q["fp"]
            return p

        return None
    except Exception:
        return None


def parse_clash_content(content):
    """把一个源的内容解析为 Clash 代理列表：优先 YAML，否则按 v2ray 链接转换。"""
    proxies = []
    if HAS_YAML and content:
        try:
            data = yaml.safe_load(content)
            if isinstance(data, dict) and isinstance(data.get("proxies"), list):
                for p in data["proxies"]:
                    if isinstance(p, dict) and p.get("type") in CLASH_KEEP_TYPES:
                        proxies.append(p)
                return proxies
        except Exception:
            pass
    if content:
        for link in extract_links(content):
            p = v2ray_to_clash(link)
            if p and p.get("type") in CLASH_KEEP_TYPES:
                proxies.append(p)
    return proxies


def clash_fingerprint(p):
    d = {k: v for k, v in p.items() if k != "name"}
    try:
        return json.dumps(d, sort_keys=True, ensure_ascii=False)
    except Exception:
        return str(d)


def aggregate_clash():
    all_proxies = []
    source_stats = []
    for src in CLASH_SOURCES:
        content, meta = fetch_source_content(src)
        proxies = parse_clash_content(content) if content else []
        all_proxies.extend(proxies)
        meta["nodes"] = len(proxies)
        if meta["status"] == "ok" and not proxies:
            meta["status"] = "empty"
        source_stats.append(meta)

    # 去重（按配置指纹）
    seen = {}
    ordered = []
    for p in all_proxies:
        k = clash_fingerprint(p)
        if k not in seen:
            seen[k] = p
            ordered.append(k)
    merged = [seen[k] for k in ordered]

    # 保证 name 唯一
    used = set()
    for p in merged:
        base = p.get("name") or p.get("type") or "node"
        name = base
        i = 1
        while name in used:
            i += 1
            name = "%s #%d" % (base, i)
        p["name"] = name
        used.add(name)

    return merged, {"node_count": len(merged), "sources": source_stats}


def build_clash_config(proxies):
    names = [p["name"] for p in proxies]
    return {
        "proxies": proxies,
        "proxy-groups": [
            {"name": "PROXY", "type": "select", "proxies": names},
            {"name": "自动选择", "type": "url-test", "proxies": names,
             "url": "http://www.gstatic.com/generate_204", "interval": 300},
        ],
        "rules": [
            "DOMAIN-SUFFIX,local,DIRECT",
            "IP-CIDR,127.0.0.0/8,DIRECT,no-resolve",
            "IP-CIDR,192.168.0.0/16,DIRECT,no-resolve",
            "IP-CIDR,10.0.0.0/8,DIRECT,no-resolve",
            "GEOIP,CN,DIRECT",
            "MATCH,PROXY",
        ],
    }


# ---------------------------------------------------------------------------
# README 状态更新
# ---------------------------------------------------------------------------
def update_readme(v2_stats, clash_stats):
    begin = "<!-- STATUS:BEGIN -->"
    end = "<!-- STATUS:END -->"
    path = os.path.join(BASE_DIR, "README.md")
    if not os.path.exists(path):
        return
    try:
        with open(path, encoding="utf-8") as f:
            readme = f.read()
    except Exception:
        return
    lines = [
        "**v2ray 节点数量**: %d" % v2_stats["node_count"],
        "",
        "**Clash Meta 节点数量**: %d" % clash_stats["node_count"],
        "",
        "**更新时间（北京时间）**: %s" % datetime.now(BJ).strftime("%Y-%m-%d %H:%M:%S"),
        "",
        "### v2ray 订阅源",
        "| 来源 | 状态 | 节点数 |",
        "|---|---|---|",
    ]
    for s in v2_stats["sources"]:
        icon = "✅" if s["status"] == "ok" else ("⚠️" if s["status"] == "empty" else "❌")
        lines.append("| %s | %s | %d |" % (s["name"], icon, s["nodes"]))
    lines += ["", "### Clash Meta 订阅源", "| 来源 | 状态 | 节点数 |", "|---|---|---|"]
    for s in clash_stats["sources"]:
        icon = "✅" if s["status"] == "ok" else ("⚠️" if s["status"] == "empty" else "❌")
        lines.append("| %s | %s | %d |" % (s["name"], icon, s["nodes"]))
    block = "\n".join(lines)
    new = re.sub(re.escape(begin) + r".*?" + re.escape(end),
                 lambda m: begin + "\n" + block + "\n" + end,
                 readme, flags=re.DOTALL)
    if new != readme:
        with open(path, "w", encoding="utf-8") as f:
            f.write(new)


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main():
    print("=== v2ray & Clash Meta 订阅聚合器 ===")
    print("运行时间(北京): %s" % datetime.now(BJ).strftime("%Y-%m-%d %H:%M:%S"))
    print("PyYAML: %s" % ("available" if HAS_YAML else "MISSING (Clash YAML 源将跳过)"))
    print("-" * 60)

    # --- v2ray ---
    v2_links, v2_stats = aggregate_v2ray()
    print("[v2ray] 原始 %d -> 去重 %d" % (v2_stats["raw_total"], v2_stats["node_count"]))
    for s in v2_stats["sources"]:
        icon = "✅" if s["status"] == "ok" else ("⚠️" if s["status"] == "empty" else "❌")
        extra = " date=%s" % s["date"] if s.get("date") else ""
        print("  %s %-26s nodes=%-4d%s" % (icon, s["name"], s["nodes"], extra))

    # --- clash ---
    clash_proxies, clash_stats = [], {"node_count": 0, "sources": []}
    if HAS_YAML:
        try:
            clash_proxies, clash_stats = aggregate_clash()
            print("[clash] 去重后 %d 个代理" % clash_stats["node_count"])
            for s in clash_stats["sources"]:
                icon = "✅" if s["status"] == "ok" else ("⚠️" if s["status"] == "empty" else "❌")
                extra = " date=%s" % s["date"] if s.get("date") else ""
                print("  %s %-26s nodes=%-4d%s" % (icon, s["name"], s["nodes"], extra))
        except Exception as e:
            sys.stderr.write("[warn] clash aggregation failed: %r\n" % e)
    else:
        sys.stderr.write("[warn] PyYAML missing, skip Clash aggregation\n")

    if v2_stats["node_count"] == 0 and clash_stats["node_count"] == 0:
        sys.stderr.write("[error] 所有源均无有效节点，退出且不覆盖现有输出。\n")
        sys.exit(1)

    # --- 写文件 ---
    if v2_stats["node_count"] > 0:
        sub_b64 = base64.b64encode("\n".join(v2_links).encode("utf-8")).decode("ascii")
        with open(os.path.join(BASE_DIR, "sub.txt"), "w", encoding="utf-8") as f:
            f.write(sub_b64 + "\n")
        with open(os.path.join(BASE_DIR, "nodes.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(v2_links) + "\n")
    if clash_stats["node_count"] > 0 and HAS_YAML:
        config = build_clash_config(clash_proxies)
        yaml_text = yaml.dump(config, allow_unicode=True, sort_keys=False,
                              default_flow_style=False, width=4096)
        with open(os.path.join(BASE_DIR, "clash.yaml"), "w", encoding="utf-8") as f:
            f.write(yaml_text)

    stats = {
        "generated_at": datetime.now(BJ).strftime("%Y-%m-%d %H:%M:%S"),
        "timezone": "Asia/Shanghai",
        "v2ray": v2_stats,
        "clash": clash_stats,
    }
    with open(os.path.join(BASE_DIR, "stats.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(stats, ensure_ascii=False, indent=2) + "\n")

    update_readme(v2_stats, clash_stats)
    print("-" * 60)
    print("已生成: sub.txt / nodes.txt / clash.yaml / stats.json，并更新 README。")


if __name__ == "__main__":
    main()