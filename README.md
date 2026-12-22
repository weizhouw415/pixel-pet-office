# Pixel Pet Office · 像素办公室

[打开办公室](https://pets.weizhou.wang/)　·　[查看 WSL 安装脚本](clients/install-wsl.sh)

每层六个工位。网页和 ESP32-S3 小板共用一套 640 × 172 像素画。实时状态需要登录。Mac 关机后，服务器的 Hermes 和已接入的 WSL 仍可独立上报。

![两层工位的设计示意](docs/office-preview.png)

上图演示不同状态和昼夜配色。实际数据以登录后的页面为准。

| 楼层 | 上排，从左到右 | 下排，从左到右 |
|---|---|---|
| 1F | Codex、Claude Code、Antigravity | Mini Harness、Hermes 服务器、pupu（WSL） |
| 2F | WorkBuddy、Gemini、Kimi | QwenWorkCN、DoubaoWork、预留 |

## 进入办公室

网站密码与一次性 WSL 配对码在这台 Mac 的 `~/Library/Application Support/PixelOffice/接入信息.txt`，文件权限 600。两个值用途不同。服务重启后需要重新登录，登录凭据最长有效 7 天。

小板左上角切换楼层，墙钟显示 Mac 本地时间，点击可放大。点工位查看来源和状态，Codex 和 Claude Code 可进入语音与用量页。点方格打开应用快捷方式，齿轮里有自动待机开关、时长和消息设置。自动待机只影响屏幕，关闭后保持常亮。

小板右侧是消息专员。数字统计小板收到但还没查看的横幅，红点提示 Mac Dock 存在未读，两者独立。通知详情仍由原桌面助手在本地传递，网页收发台只展示最近 24 小时内最多 40 条工位状态变化。

## 小板内页

- 点击墙钟打开日间窗景，待机显示夜景翻页钟。时分、日期和星期跟随 Mac 校时，右上角电量来自小板。待机仍使用低背光和 80 MHz，轻触唤醒。
- 点开任意工位，用「上一位」「下一位」跨楼层查看，跳过预留席。一楼 06 号工位的显示名是 pupu，工牌为 PUPU。它继续使用原有的 `hermes-wsl` 标识、配对和历史。服务器端 Hermes 在一楼 05 号位。
- 「收发台」分为「Mac 未读」与「小板通知」。前者来自程序坞，点击后在 Mac 上打开应用。后者最多保存 12 条，点击后仅在小板标记已读。设置中可以单独控制通知转发和内容预览。
- 「语音与用量」点选要使用的助手，按键录音。发出语音指令前仍需在板上核对确认。

![固件内页模拟图，使用示例数据](docs/inner-pages.png)

## Windows 电脑接入

在运行 Hermes 网关的同一个 WSL 用户终端执行下面的一条命令。使用自定义配置目录时，先设置 `HERMES_HOME`。脚本需要 bash、curl 和 python3。

```bash
curl -fsSL https://pets.weizhou.wang/install-wsl.sh | bash
```

按提示输入一次性配对码，输入不会回显。配对只允许写入一楼 pupu（WSL）。首次成功后，配置保存在 `~/.config/pixel-office/hermes.json`。同一用户重复安装会复用它。不要删除配置或复制到其他电脑。首次安装或更新后，等任务结束再执行 `hermes gateway restart` 加载事件插件。

- 已启用 systemd 用户服务时，运行 `systemctl --user status pixel-office.service` 检查。停止上报用 `systemctl --user disable --now pixel-office.service`。
- 没有用户服务时，安装器在当前用户的登录脚本中增加一行启动命令。日志在 `~/.local/share/pixel-office/report.log`。移除带有 `# pixel-office` 的一行可取消下次登录启动。
- 单次确认可运行 `python3 ~/.local/share/pixel-office/hermes.py --once`。WSL 本身关闭、Windows 睡眠或断网后，网页会显示心跳中断。未运行 Linux 环境时没有采集进程。
- 配对码已用且配置丢失时，需要在服务器端撤销旧设备、重新生成配对码。网页密码和 Mac 凭据不具备此权限。

## 状态来源

| 数据源 | 判定方式 |
|---|---|
| Codex、Claude Code | 读取已有任务钩子状态。等待确认优先，结束状态保留 30 秒，运行或等待超过 30 分钟没有事件就过期。 |
| WorkBuddy | 自动化与近期明确运行的任务，持久的 active 会话不计为忙。 |
| Mini Harness | 本地控制器的在线工作节点、当前占用和任务库的等待确认、近期完成及失败记录。所有节点合用一个工位。 |
| Antigravity、Kimi、QwenWorkCN | 读取本机会话或运行记录，过滤陈旧状态。 |
| Gemini、DoubaoWork | 检测应用进程。在线表示程序已打开，无法由此判断任务忙闲。 |
| 两个远端 Hermes | 读取各自的 gateway_state.json，核实 Linux 进程和启动时刻，再读取当前进程的任务事件快照。独立的 CLI 进程不计入网关工作量。 |

WSL 与服务器网关每 2 秒检查一次，变化立即上报，稳定时每 10 秒一次心跳。中心按收件时间判定，超过 35 秒标记中断。待接入、明确离线、未知分开处理。小板通过 Mac 收发，Mac 断连超过 12 秒后不再沿用旧状态。

## 运行与维护

- 核心在 `hub/office.py`，依赖 Python 和 aiohttp。SQLite 位于服务器 `/var/lib/pixel-office/status.sqlite3`，状态表只保存固定工位、状态编号、数量和时间。事件窗口 24 小时，数据库最多保留 512 条变化。各设备写入范围固定，WSL 无读取权限。
- 独立服务 `pixel-office.service` 以专用用户运行，绑定 `127.0.0.1:8769`。Caddy 为 pets.weizhou.wang 终止 HTTPS。服务端采集器为 `pixel-office-hermes.service`。当前版本在 `/opt/pixel-office/current`，旧版本保留于 `/opt/pixel-office/releases`。检查服务用 `systemctl is-active pixel-office pixel-office-hermes`。
- Mac 上 `local.pixel-office` 登录自启。采集器只发送固定状态和数量，不上传对话、路径、任务标题、通知、语音或用量。独立网络线程向中心上报并获取远端状态。小板继续使用已配对的 PixelPetStation 桌面桥，新增消息类型 0x15。中心不可用时本地工位和消息仍可工作。
- 首次在空环境创建私有文件用 `python3 tools/credentials.py`。本机已经完成，脚本拒绝覆盖。Mac 更新运行 `/usr/bin/python3 mac/install.py`，依赖已安装的 PixelPetStation 及其 LaunchAgent。桌面桥模块变更前会备份。
- 日常更新服务器运行 `bash deploy/release.sh`。它使用现有 SSH 别名 TencentHermes，上传服务代码和本机生成的校验值，不上传设备密钥或 Mac 密码。仅首次配置站点使用服务器端的 `deploy/site.sh`，该步骤先备份 Caddyfile，再验证并平滑重载。无需发布 Flag Command。
- 旧固件完整备份和校验文件在 `~/Library/Application Support/PixelOffice/backups/`。其中含设备私有信息，请保留在这台 Mac。原程序位于备份的 0x10000 偏移，应用分区长 0x330000。刷写前须核对板型、设备标识和备份。当前更新仅写应用分区。
- 原设备驱动及字体保留 [微雪许可证](firmware/LICENSE.waveshare) 与 [字体许可](firmware/PetStation/Montserrat-OFL.txt)。

## 构建与测试

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r hub/requirements.txt
.venv/bin/python -m unittest discover -v -s tests
python3 tools/build-installer.py
bash -n clients/install-wsl.sh
npm ci
npm test
npm run art
c++ -std=c++17 -O2 tests/panel_rgb565.cpp -o /tmp/office-panel && /tmp/office-panel
bash tools/build-board.sh
```

运行下面的命令可以在本机用 LVGL 渲染示例页面，并检查触控、通知隐私、翻页和内存。测试使用模拟数据，不接触串口。默认读取相邻 `board_apps` 中的 LVGL 8.4，也可以用 `LVGL_DIR` 指定目录。

```bash
python3 tests/screen_preview.py build/screens
node tests/preview_sheet.cjs build/screens docs/inner-pages.png
```

`npm run art` 从网页和内页绘图代码生成工位、头像和压缩场景。固件与模拟器为 LVGL 分配 80 KiB，所有内页共用一张按需解码的 PSRAM 位图。

在 Linux 上可额外执行 `.venv/bin/python tests/installer_linux.py`。该测试使用临时用户目录和回环服务，模拟用户服务管理器，测试首次安装和重复安装。网页回归测试为 `node tests/browser.cjs`，依赖 Playwright 的 Chromium 或设置 `OFFICE_CHROMIUM` 指向已安装的 Chromium。

固件构建使用 Arduino CLI、ESP32 3.3.12、16 MB Flash、OPI PSRAM、CDC 和 default_8MB 分区。默认从相邻 board_apps 读取 LVGL 8，从原项目读取本机配对头文件，在私有目录编译。可设置 `BOARDS_DIR`、`STATION_KEYS` 或 `OFFICE_BUILD` 调整路径。构建脚本只编译。

## 小板颜色校验

绘图和 LVGL 都使用原生 RGB565，保持 `LV_COLOR_16_SWAP=0`。在 `panel_rgb565.h` 中旋转整帧时把高字节排在前面，供 AXS15231B 的 QSPI 接口读取。位图和头像无需再交换字节。

屏幕停留在办公室首页且未打开弹窗时，串口发送 `OFFICE?`。额外的 `PET_RGB565` 一行依次给出不匹配的像素数、核对的像素总数，以及名牌、地毯和桌沿的颜色。正常情况下前两项为 `0,65152`。此项核对的是送屏缓冲区，实际显示效果仍需看屏幕。

Codex 和 Claude 的事件钩子由原 PixelPetStation 桌面桥加载。项目中 `mac/pet_event.py` 与 `mac/pixel_station_bridge.py` 保存本次使用的版本，运行目录仍在本机的 PixelPetStation 应用支持目录。Codex 的 Interrupt 表示中断，显示为空闲。

pupu 与服务器 Hermes 都通过 hooks/pixel-office 监听 agent:start 和 agent:end，按尚未结束的网关请求统计，取消或提前返回时自动清理。等待用户确认期间若请求仍未返回也算进行中。独立 CLI、定时任务与脱离请求的后台工作不在此范围。插件每 10 秒写一次本地心跳，超过 30 秒或版本过旧显示未知。采集器每秒检查，变化时上报，每 10 秒保活。Mac 每 5 秒同步。服务器安装或升级插件后需在空闲时执行 systemctl --user restart hermes-gateway。
