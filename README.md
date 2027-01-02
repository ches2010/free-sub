# free-sub

每日自动整合发布的免费节点订阅，同时提供 **V2Ray** 与 **Clash Meta** 两种订阅格式。

## 🚀 订阅地址

### V2Ray（v2rayN / v2rayNG / Shadowrocket 等）

```
https://ches2010.github.io/free-sub/sub.txt
```

### Clash Meta / Mihomo（Clash Verge Rev、Clash Meta for Android 等）

```
https://ches2010.github.io/free-sub/clash.yaml
```

- `sub.txt`：base64 编码的 v2ray 系聚合订阅（vmess / vless / ss / trojan / hysteria2 / anytls 等链接）
- `clash.yaml`：Clash Meta 聚合配置，含 `proxies`、`proxy-groups`（PROXY 手动选择 + 自动选择 url-test）与基础规则
- `nodes.txt`：v2ray 节点明文列表（一行一个链接，便于查看）

> 以上为 GitHub Pages 地址。Pages 每次自动更新后约 1 分钟生效；若个别客户端尚未刷新，可稍后重试或改用 raw 备用地址。

## 📖 使用方法

**v2rayN (Windows)**：订阅 → 订阅分组设置 → 添加 → 粘贴上面的 V2Ray 订阅地址 → 确定 → 更新订阅。

**v2rayNG (Android)**：右上角 + → 粘贴 V2Ray 订阅地址 → 确定 → 订阅分组更新。

**Shadowrocket (iOS)**：类型选 `Subscribe` → 粘贴 V2Ray 订阅地址 → 完成 → 下拉刷新。

**Clash Verge Rev / Clash Meta for Android**：配置 → 从 URL 导入（或新建配置）→ 粘贴上面的 Clash Meta 订阅地址 → 导入后启用。

> 免费节点时效性较强、可用性会波动，属正常现象；本仓库每天自动更新。

## ⏰ 更新频率

GitHub Actions 每天 **北京时间 08:00** 自动运行一次并提交更新（同时触发 Pages 重新发布）；也可在 Actions 页面手动触发（Run workflow）。

## 📡 订阅源

### V2Ray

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

### Clash Meta

| 来源 | 说明 |
|---|---|
| peasoft/NoMoreWalls (meta) | Clash Meta 节点 |
| zhuhaiuk/free-nodes | Clash 节点 |
| absslk | 订阅转换节点 |
| snakem982/proxypool | Clash Meta 节点 |
| ripaojiedian/freenode | Clash 节点 |
| Pawdroid/Free-servers | v2ray 链接自动转换为 Clash 代理 |
| clashgithub | 每日 RSS Clash 节点（日期动态生成） |
| v2rayshare | 每日 Clash 节点（日期动态生成） |
| wanzhuanmi | v2ray 链接自动转换为 Clash 代理（日期动态生成） |

> 带日期的源按运行当天（北京时间）动态生成 URL；当天文件不存在时自动回退最近 7 天内可用日期。任一源抓取失败会被跳过，不影响其余源整合。

## 📊 当前状态

<!-- STATUS:BEGIN -->
**v2ray 节点数量**: 450

**Clash Meta 节点数量**: 380

**更新时间（北京时间）**: 2027-01-02 11:54:17

### v2ray 订阅源
| 来源 | 状态 | 节点数 |
|---|---|---|
| peasoft/NoMoreWalls | ✅ | 328 |
| free-nodes/v2rayfree | ✅ | 20 |
| zhuhaiuk/free-nodes | ✅ | 5 |
| absslk | ❌ | 0 |
| snakem982/proxypool | ✅ | 56 |
| ripaojiedian/freenode | ✅ | 14 |
| Pawdroid/Free-servers | ✅ | 11 |
| clashgithub | ✅ | 1 |
| v2rayshare | ❌ | 0 |
| wanzhuanmi | ✅ | 50 |

### Clash Meta 订阅源
| 来源 | 状态 | 节点数 |
|---|---|---|
| peasoft/NoMoreWalls (meta) | ✅ | 287 |
| zhuhaiuk/free-nodes | ✅ | 5 |
| absslk | ❌ | 0 |
| snakem982/proxypool | ✅ | 63 |
| ripaojiedian/freenode | ✅ | 14 |
| Pawdroid/Free-servers | ✅ | 11 |
| clashgithub | ⚠️ | 0 |
| v2rayshare | ❌ | 0 |
| wanzhuanmi | ✅ | 48 |
<!-- STATUS:END -->

## 🛠 本地运行

```bash
pip install pyyaml
python3 aggregate.py
```

运行后生成 `sub.txt`、`nodes.txt`、`clash.yaml`、`stats.json` 并更新本 README 状态区块。

## ⚠️ 免责声明

本仓库所有节点均收集自公开网络，仅供学习交流使用，不做任何可用性、安全性保证，请勿用于违法用途。节点版权归原发布方所有；若来源认为侵犯了您的权益，请联系仓库所有者删除。
