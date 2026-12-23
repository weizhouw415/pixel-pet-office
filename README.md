<h1 align="center">Pixel Pet Office · 像素办公室</h1>

<p align="center">
  <strong>给每个 AI Agent 一张办公桌。</strong><br>
  抬头看一眼，就知道谁在工作，谁在等你确认。
</p>

![一楼日景，Codex 和 Hermes 正在工作，Claude Code 等待确认，Mini Harness 已完成任务，右侧邮差有三条提醒](docs/screens/office.png)

<p align="center">
  <a href="#离线体验">离线体验</a>　·　
  <a href="#工位巡览">工位巡览</a>　·　
  <a href="#桌面小屏">桌面小屏</a>　·　
  <a href="#跨设备接入">跨设备接入</a>　·　
  <a href="docs/setup.md">部署与开发</a>
</p>

Pixel Pet Office 把 Mac、Linux 服务器和 Windows WSL 上的 Agent 放进同一间像素办公室。浏览器和 ESP32-S3 触摸屏共用一套 **640 × 172** 的像素画，每层六席，右侧留给消息专员。

看上图的第一排。Codex 桌边的绿色终端表示任务还在跑，Claude Code 头顶的黄色感叹号表示需要你确认。再看左下角，Mini Harness 已经打了勾。文中的画面均使用示例数据。

## 离线体验

[下载项目 ZIP](https://github.com/weizhouw415/pixel-pet-office/archive/refs/heads/main.zip)，解压后用浏览器打开 **`docs/preview.html`**。请保留旁边的 `web/` 目录。无需安装依赖、登录或连接小板。

试着点一下 Claude Code，让它从「待确认」变成「已完成」。再点左上角的楼层牌，切到二楼，点右上角的太阳换成夜景。

![二楼夜景，窗外亮起灯火，WorkBuddy 正在等确认，右下角留有一个空位](docs/screens/upstairs.png)

## 工位巡览

| 楼层 | 上排 · 从左到右 | 下排 · 从左到右 |
| --- | --- | --- |
| **1F** | Codex、Claude Code、Antigravity | Mini Harness、Hermes（服务器）、Hermes（WSL） |
| **2F** | WorkBuddy、Gemini、Kimi | QwenWorkCN、DoubaoWork、预留席 |

### 查看工位档案

![工位档案对照，左边是部署在 WSL 的 Hermes，右边是 Mac 上的 WorkBuddy](docs/screens/pupu.png)

服务器和 WSL 上分别部署了 Hermes，两处网关独立上报。点开小板上的工牌能看到来源和当前状态，用「下一位」就能从一楼 06 号走到二楼 01 号。

**在线和工作中有什么区别？** Gemini 和 DoubaoWork 目前只能检测应用是否打开。Hermes 则跟踪每次网关请求的开始、结束和取消。两个请求同时运行时，最后一个结束才恢复空闲。收不到有效的任务数据时，工位显示未知。

<details>
<summary>查看其他 Agent 的状态来源</summary>

| Agent | 状态依据 |
| --- | --- |
| Codex、Claude Code | 任务事件，优先显示待确认 |
| Mini Harness | 多个工作节点共用一席，汇总在线节点、进行中的任务和近期结果 |
| WorkBuddy | 自动化任务与近期运行记录 |
| Antigravity、Kimi、QwenWorkCN | 本机会话或运行记录，过滤过期状态 |

Hermes 的独立 CLI、定时任务和脱离请求的后台工作不计入工位。仍在等用户确认的网关请求计入进行中。详见[采集规则](docs/setup.md#状态来源)。

</details>

## 桌面小屏

### 邮差手里的两本账

![收发台左侧展示工位状态动态，右侧展示小板通知](docs/screens/mac.png)

**状态动态**和网页收发台共用近 24 小时的工位变化，小板展示最近 12 条。**小板通知**保留本机转发的最近 12 条提醒。打开通知详情可以在 Mac 上跳到对应应用。

### 在工位查看余额，直接说出任务

![Codex 工位的剩余额度与语音核对界面](docs/screens/voice.png)

点工位查看额度。Codex 和 Antigravity 可点进度条查看重置时间，Antigravity 再点一次切换模型组。WorkBuddy 和 QwenWorkCN 显示可用积分。只显示能从账户或应用明确读取的数字，缺少数据时提示来源或显示 **--**。Mini Harness 展示节点和任务，两个 Hermes 分别展示各自网关的任务数。

**按一下开始，再按一下结束**。实体键和触屏按钮可以交替使用，最长录音 30 秒。Mac 本地转写后，在小板核对收件人和文字，可以重录、取消或确认。回复页出现「继续聊」时，点一下就能沿用同一会话追问。Kimi、QwenWorkCN 和 DoubaoWork 使用「复制并打开」，最后在 Mac 粘贴并发送。[查看各工位的接入方式](docs/setup.md#工位语音与额度)

### 从办公室切到窗边时钟

![白天的城市窗景时钟与夜晚的月亮、灯火和待机邮差](docs/screens/day.png)

轻触墙钟放大时间。开启自动待机后，屏幕会在设定时间后切到低背光夜景，轻触即可唤醒。想让办公室一直亮着，可以在设置里关闭自动待机。

[查看全部小板界面，包括应用快捷方式、通知详情和设置 →](docs/inner-pages.png)

## 跨设备接入

```mermaid
flowchart LR
  S["Linux · Hermes"] -->|任务状态| H["状态中心 · SQLite"]
  W["WSL · Hermes"] -->|任务状态| H
  M["Mac · 本地采集器"] <-->|上报本机和读取远端| H
  H -->|登录后查看| B["浏览器"]
  M <-->|桌面桥| D["ESP32-S3 小屏"]
```

Mac 关机后，两个远端网关仍能独立上报，浏览器可以继续查看。实体小屏依赖 Mac 桌面桥。日常状态上报只含工位状态、数量和时间。录音在 Mac 本地转写。仅当你确认发给远端 Hermes 时，状态中心才会在内存中中转文字和回复，网页无法查看。

### 从哪里开始

| 想做什么 | 入口 | 需要准备 |
| --- | --- | --- |
| 看像素画如何绘制 | [场景与角色](web/art.js) · [离线预览源码](docs/preview.html) | 浏览器 |
| 接入自己的 Agent | [Mac 采集器](mac/collector.py) · [Hermes 事件插件](clients/task_hook.py) | 对应的应用或网关 |
| 自托管网页 | [状态中心](hub/office.py) · [部署指南](docs/setup.md) | Linux、Python、aiohttp、SQLite、systemd、Caddy |
| 制作实体屏幕 | [固件](firmware/PetStation/) · [构建与测试](docs/setup.md#构建与测试) | 兼容的 ESP32-S3 小板、LVGL 8、PixelPetStation 桌面桥和配对文件 |

> **部署前请先替换环境配置。** 仓库中的域名、SSH 别名和系统服务配置来自原部署。请使用自己的服务器和凭据，重新生成 WSL 安装器。离线预览不需要这些步骤。

---

驱动与字体许可见 [Waveshare](firmware/LICENSE.waveshare) 和 [Montserrat OFL](firmware/PetStation/Montserrat-OFL.txt)。
