# v2ray 订阅聚合器 (v2ray Subscription Aggregator)

每日自动抓取并整合多个公开免费的 V2Ray / VLess / SS / Trojan / Hysteria2 / AnyTLS 节点订阅源，去重后输出一个统一的订阅地址，可直接填入客户端使用。

## 🚀 订阅地址

在任意支持订阅的客户端（v2rayN / v2rayNG / Shadowrocket / Clash 等）中添加以下订阅地址即可：

```
https://raw.githubusercontent.com/ches2010/v2ray-sub-aggregator/main/sub.txt
```

- `sub.txt` 为 **base64 编码** 的聚合订阅内容（客户端会自动解码）。
- 如需查看明文节点列表，访问 [`nodes.txt`](./nodes.txt)（一行一个代理链接）。

## 📖 使用方法

**v2rayN (Windows)**：订阅 → 订阅分组设置 → 添加 → 粘贴上述订阅地址 → 确定 → 更新订阅 → 选中全部节点 → 设为默认服务器。

**v2rayNG (Android)**：右上角 + → 粘贴订阅地址 → 确定 → 返回后点右下角三个点 → 订阅分组更新。

**Shadowrocket (iOS)**：类型选 `Subscribe`，地址粘贴上述订阅地址 → 完成 → 顶部下拉刷新。

> 提示：免费节点时效性较强、可用性会波动，属正常现象；本仓库每日自动更新以尽量保持节点可用。

## ⏰ 更新频率

由 GitHub Actions **每天自动运行一次**（北京时间约 08:00），抓取最新节点并自动提交。也可在 Actions 页面手动触发（Run workflow）。

## 📡 订阅源

| 来源 | 说明 |
|---|---|
| peasoft/NoMoreWalls | 综合免费节点 |
| free-nodes/v2rayfree | 免费节点 |
| zhuhaiuk/free-nodes | 免费节点 |
| absslk | 订阅转换节点 |
| snakem982/proxypool | 代理池 |
| ripaojiedian/freenode | 免费节点 |
| Pawdroid/Free-servers | 免费服务器 |
| clashgithub | 每日 RSS 节点（日期动态生成） |
| v2rayshare | 每日免费节点（日期动态生成） |
| wanzhuanmi | 每日节点（日期动态生成） |

> 带日期的源会按运行当天（北京时间）自动生成 URL；若当天文件尚未生成，会自动回退最近可用日期。任一源抓取失败会被跳过，不影响其余源整合。

## 📊 当前状态

<!-- STATUS:BEGIN -->
**节点数量**: 498

**更新时间（北京时间）**: 2026-12-21 22:56:04

| 来源 | 状态 | 节点数 |
|---|---|---|
| peasoft/NoMoreWalls | ✅ | 377 |
| free-nodes/v2rayfree | ✅ | 61 |
| zhuhaiuk/free-nodes | ✅ | 4 |
| absslk | ❌ | 0 |
| snakem982/proxypool | ✅ | 64 |
| ripaojiedian/freenode | ✅ | 28 |
| Pawdroid/Free-servers | ✅ | 9 |
| clashgithub | ✅ | 1 |
| v2rayshare | ❌ | 0 |
| wanzhuanmi | ✅ | 51 |
<!-- STATUS:END -->

## 🛠 本地运行

```bash
python3 aggregate.py
```

仅依赖 Python 标准库，无需安装第三方包。运行后会在当前目录生成 `sub.txt`、`nodes.txt`、`stats.json` 并更新本 README 的状态区块。

## ⚠️ 免责声明

本仓库所有节点均收集自公开网络，仅供学习交流使用，不做任何可用性、安全性保证，请勿用于违法用途。节点的版权与归原发布方所有；若来源认为侵犯了您的权益，请联系仓库所有者删除。