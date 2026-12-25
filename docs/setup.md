# 接入与维护

[返回项目首页](../README.md) · [小板内页图集](inner-pages.png)

以下命令从仓库根目录运行。部署脚本保留了原作者的环境配置，迁移前请先修改。

## 自托管前的准备

1. 准备运行 Python、aiohttp、SQLite、systemd 和 Caddy 的 Linux 主机。先检查 `deploy/` 下的域名、站点匹配表达式、SSH 别名、用户、目录与服务检查。去掉与自己环境无关的 Flag Command 服务检查。当前安装脚本假设网关属于 ubuntu 用户，且部署用户有相应 sudo 权限。
2. 将 `clients/hermes.py`、`clients/wsl.in`、`mac/collector.py`、`mac/office_voice.py`、`tools/credentials.py` 和测试中的示例域名替换成自己的 HTTPS 地址。用 `python3 tools/build-installer.py` 重新生成安装器。不要把设备配对到陌生的中心。
3. 在 Mac 上生成独立凭据，再按下文「运行与维护」部署中心、配置站点。网页密码和一次性配对码保存在本机 PixelOffice 应用支持目录的 `接入信息.txt`，用途不同。服务重启后需重新登录。
4. 确认服务器网关空闲后，用网关所属用户执行 `systemctl --user restart hermes-gateway` 加载插件。Mac 桌面桥与实体屏幕另需下文列出的原项目依赖。

## Windows 电脑接入

在运行 Hermes 网关的同一个 WSL 用户终端，进入已经替换域名、重新生成安装器的项目目录。使用自定义配置目录时，先设置 `HERMES_HOME`。脚本需要 bash、curl 和 python3。

```bash
bash clients/install-wsl.sh
```

按提示输入一次性配对码，输入不会回显。配对只允许写入一楼的 Hermes（WSL）。首次成功后，配置保存在 `~/.config/pixel-office/hermes.json`。同一用户重复安装会复用它。不要删除配置或复制到其他电脑。首次安装或更新后，等任务结束再执行 `hermes gateway restart` 加载事件插件。若找不到 hermes 命令且网关由用户服务管理，使用 `systemctl --user restart hermes-gateway`。采集器显示 active 只表明上报服务已启动。

- 已启用 systemd 用户服务时，运行 `systemctl --user status pixel-office.service` 检查。停止上报用 `systemctl --user disable --now pixel-office.service`。
- 没有用户服务时，安装器在当前用户的登录脚本中增加一行启动命令。日志在 `~/.local/share/pixel-office/report.log`。移除带有 `# pixel-office` 的一行可取消下次登录启动。
- 单次确认可运行 `python3 ~/.local/share/pixel-office/hermes.py --once`。WSL 本身关闭、Windows 睡眠或断网后，网页会显示心跳中断。未运行 Linux 环境时没有采集进程。
- 配对码已用且配置丢失时，需要在服务器端撤销旧设备、重新生成配对码。网页密码和 Mac 凭据不具备此权限。

## 工位语音与额度

在 Mac 安装已有 PixelPetStation 的配对文件、蓝牙助手、本地转写模型和依赖后，运行 `/usr/bin/python3 mac/install.py` 更新桌面桥。构建助手需 Swift 编译器。语音需要蓝牙和 Mac 桌面桥，USB 供电或状态同步不能替代语音通道。点进工位单击录音，再单击结束。录音期间工位锁定。转写核对前不会发起任务。

| 工位 | 确认后的操作 | 额度或活动来源 |
|---|---|---|
| Codex、Claude Code | 本机命令行 | Codex 账户限额、余额和重置卡。Claude 尝试读取应用的明确剩余标签 |
| Antigravity | agy 命令行 | `agy usage --json`，Gemini 组和 Claude/GPT 组分开显示 |
| WorkBuddy、Gemini | WorkBuddy 自带的 CodeBuddy CLI、独立的 Gemini CLI | WorkBuddy 自动读取桌面账户积分，Gemini 读取用量限额页 |
| Kimi、QwenWorkCN、DoubaoWork | 打开对应应用并覆盖 Mac 剪贴板，需手动粘贴发送 | 千问办公优先尝试已登录的 `qwenwork user balance -o json`，也可自动读取桌面账户积分。其他应用读取明确的剩余量 |
| Mini Harness | 本机控制器创建任务，审批保留在控制台 | 在线节点、活跃任务 |
| Hermes（服务器、WSL） | 对应机器的 Hermes CLI，支持按会话编号续聊 | 各自网关的活跃任务。独立 CLI 不计入网关任务 |

**Codex 套餐** 桌面桥约每分钟从已登录的 Codex 读取套餐和额度。小板在工位名旁显示套餐，Plus 显示「5 小时」和「本周」，Pro（含 `prolite`）只显示「本周剩余」。点击进度条可查看对应的重置时间。套餐变更后会自动切换，缺少读数时显示 `--`。更新时需同时更新 Mac 桌面桥和小板固件。

**桌面额度同步** 仅在本机运行。在 macOS「隐私与安全性 → 辅助功能」中添加并开启 `~/Library/Application Support/PixelPetStation/Pixel Office Usage.app`。如果是从旧版升级并且存在 `updates/Pixel Office Usage.app`，请授权该目录下的新版。新版等待授权期间，已授权的旧版仍可读取手动打开的菜单。

**自动同步积分** 在 WorkBuddy 和千问办公桌面端登录后，保留主窗口，切到别的应用即可。无需复制 token。Mac 解锁且客户端在后台时，采集器会尝试展开账号菜单，读取「积分余额」后收起自己打开的菜单。WorkBuddy 的余额行如果有明确的「刷新」按钮，也会尝试刷新。后台菜单可能短暂出现。应用在前台、隐藏或没有可识别的账户按钮时跳过自动操作。用户自行打开的菜单只读不关。

桌面桥约每 10 秒检查可见额度，后台菜单读取成功后约 5 分钟再试，缺少读数约 1 分钟后重试。小板时间是本机看到该读数的时间，不能保证客户端刚从服务器更新。积分缓存最多保留 24 小时，查询失败不会记成零。账号退出、切换或加减积分后，请以各客户端的账单为准。若只想被动读取，在 `~/Library/Application Support/PixelPetStation/runtime/` 创建空文件 `no-auto-balance` 即可，移走后恢复。

命令行和接口约每 90 秒查询一次。千问办公仅使用 CLI 自己已有的登录状态，忽略旧配置的 `qwen.token` 和 `base_url`。WorkBuddy 兼容已配置的个人或企业接口，仅请求 `www.workbuddy.cn`，不会自动获取或续期该接口的 token。默认无需配置。Gemini 和 Kimi 仍需将下面的用量页保持打开约 20 秒。

| 应用 | 打开位置 | 小板读数 |
|---|---|---|
| WorkBuddy、千问办公 | 后台自动读取，也可手动打开账号菜单 | 带采集时间的可用积分，不从消息数或余额差额推算累计消费 |
| Gemini 桌面版 | 账号和设置 → 设置 → 用量限额，点重新加载 | 当前周期和本周的剩余百分比，独立于 Gemini CLI 和 Antigravity |
| Kimi | 设置 → 我的订阅 → 用量进度 | 由总使用量计算的剩余百分比，取整显示。不使用聊天的上下文占用 |

Gemini 和 Kimi 的快照最多显示 1 小时，到对应重置时间后失效。切换账号时请重新打开额度页以更新快照。没有可信来源时会出现提示或 `--`。授权检查可读取 `~/Library/Application Support/PixelPetStation/runtime/seat-labels.status`，`ok` 表示应用有访问权限，`locked` 表示锁屏，`permission` 表示系统拒绝。若同目录的 `usage-update.status` 显示 `permission`，请授权新版应用，约一分钟后自动重试。网页和远端设备收不到这些数值。

**继续聊** 仅在收到可继续的会话标识后出现。点击后直接录制下一句，确认后沿用原会话。关闭后再开始录音走新会话。服务器和 WSL 各自只保留最近一次小板请求的会话引用，接收端重启后失效。旧版 WSL 接收端只能接收单次请求，需要再执行一次带 `--voice` 的安装命令。Mini Harness 创建的是独立任务，剪贴板工位由桌面应用管理聊天。

![续聊和颜文字的模拟器示例](screens/follow-up.png)

**颜文字** 由 Mac 将回复中缺少的符号绘制成 16 × 16 的单色点阵，每页最多 48 个不同的补充字形。无法绘制的符号以 Unicode 编号显示。语音确认仍要求转写文字能用小板自带字库完整显示。

**远程语音单独启用**。在已配对的 WSL 终端运行 `bash clients/install-wsl.sh --voice`。安装器复用原凭据，启用用户服务 `pixel-office-voice`。没有用户 systemd 时，按安装器提示单独前台运行接收端。Linux 服务器部署后按需运行 `sudo systemctl enable --now pixel-office-voice`。两端均需相应用户的 Hermes CLI 已配置可用。停用时，WSL 运行 `systemctl --user disable --now pixel-office-voice`，服务器运行 `sudo systemctl disable --now pixel-office-voice`。

确认发送后，Mac 使用设备凭据把文字交给指定接收端。接收端以当前用户的 Hermes 权限运行，请妥善保管设备凭据。每个目标同时只接收一条任务。中心在内存中保留待领取文字最多约 20 秒，领取后移除文字，回复被读取或约 45 秒后清理。中心重启会丢失待处理任务，超时不自动重发。目标助手仍按自身设置处理和保存会话。

## 状态来源

| 数据源 | 判定方式 |
|---|---|
| Codex、Claude Code | 读取已有任务钩子状态。等待确认优先，结束状态保留 30 秒，运行或等待超过 30 分钟没有事件就过期。 |
| WorkBuddy | 自动化与近期明确运行的任务，持久的 active 会话不计为忙。 |
| Mini Harness | 本地控制器的在线工作节点、当前占用和任务库的等待确认、近期完成及失败记录。所有节点合用一个工位。 |
| Antigravity、Kimi、QwenWorkCN | 读取本机会话或运行记录，过滤陈旧状态。 |
| Gemini、DoubaoWork | 检测应用进程。在线表示程序已打开，无法由此判断任务忙闲。 |
| 两个远端 Hermes | 读取各自的 gateway_state.json，核实 Linux 进程和启动时刻，再读取当前进程的任务事件快照。独立的 CLI 进程不计入网关工作量。 |

WSL 与服务器网关每秒检查一次，变化立即上报，稳定时每 10 秒一次心跳。中心按收件时间判定，超过 35 秒标记中断。待接入、明确离线、未知分开处理。小板通过 Mac 收发，Mac 断连超过 12 秒后不再沿用旧状态。

## 运行与维护

- 核心在 `hub/office.py`，依赖 Python 和 aiohttp。SQLite 位于服务器 `/var/lib/pixel-office/status.sqlite3`，状态表只保存固定工位、状态编号、数量和时间。事件窗口 24 小时，数据库最多保留 512 条变化。各设备写入范围固定，WSL 无权读取其他工位的状态和任务。
- 独立服务 `pixel-office.service` 以专用用户运行，绑定 `127.0.0.1:8769`。Caddy 负责 HTTPS。服务端采集器为 `pixel-office-hermes.service`。当前版本在 `/opt/pixel-office/current`，旧版本保留于 `/opt/pixel-office/releases`。检查服务用 `systemctl is-active pixel-office pixel-office-hermes`。
- Mac 上 `local.pixel-office` 登录自启。采集器只发送固定状态和数量，不上传对话、路径、任务标题、通知、语音或用量。独立网络线程向中心上报并获取远端状态。小板继续使用已配对的 PixelPetStation 桌面桥，新增消息类型 0x15。中心不可用时本地工位和消息仍可工作。
- 首次在空环境创建私有文件用 `python3 tools/credentials.py`。脚本拒绝覆盖已有凭据。Mac 更新运行 `/usr/bin/python3 mac/install.py`，依赖已安装的 PixelPetStation 及其 LaunchAgent。桌面桥模块变更前会备份。
- 日常更新服务器运行 `bash deploy/release.sh`。它使用脚本指定的 SSH 别名，上传服务代码和本机生成的校验值，不上传设备密钥或 Mac 密码。仅首次配置站点使用服务器端的 `deploy/site.sh`，该步骤先备份 Caddyfile，再验证并平滑重载。无需发布 Flag Command。
- 原部署将旧固件完整备份和校验文件保存在 `~/Library/Application Support/PixelOffice/backups/`。其中含设备私有信息，请保留在这台 Mac。原程序位于备份的 0x10000 偏移，应用分区长 0x330000。刷写前须核对板型、设备标识和备份。当前更新仅写应用分区。
- 原设备驱动及字体保留 [微雪许可证](../firmware/LICENSE.waveshare) 与 [字体许可](../firmware/PetStation/Montserrat-OFL.txt)。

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

在 Linux 上可额外执行 `.venv/bin/python tests/installer_linux.py`。该测试使用临时用户目录和回环服务，模拟用户服务管理器，测试首次安装和重复安装。网页回归测试会登录配置的站点，需要先核对测试域名并设置 `OFFICE_TEST_PASSWORD`。命令为 `node tests/browser.cjs`，依赖 Playwright 的 Chromium 或设置 `OFFICE_CHROMIUM` 指向已安装的 Chromium。

固件构建使用 Arduino CLI、ESP32 3.3.12、16 MB Flash、OPI PSRAM、CDC 和 default_8MB 分区。默认从相邻 board_apps 读取 LVGL 8，从原项目读取本机配对头文件，在私有目录编译。可设置 `BOARDS_DIR`、`STATION_KEYS` 或 `OFFICE_BUILD` 调整路径。构建脚本只编译。

## 小板颜色校验

绘图和 LVGL 都使用原生 RGB565，保持 `LV_COLOR_16_SWAP=0`。在 `panel_rgb565.h` 中旋转整帧时把高字节排在前面，供 AXS15231B 的 QSPI 接口读取。位图和头像无需再交换字节。

屏幕停留在办公室首页且未打开弹窗时，串口发送 `OFFICE?`。额外的 `PET_RGB565` 一行依次给出不匹配的像素数、核对的像素总数，以及名牌、地毯和桌沿的颜色。正常情况下前两项为 `0,65152`。此项核对的是送屏缓冲区，实际显示效果仍需看屏幕。

Codex 和 Claude 的事件钩子由原 PixelPetStation 桌面桥加载。项目中 `mac/pet_event.py` 与 `mac/pixel_station_bridge.py` 保存本次使用的版本，运行目录仍在本机的 PixelPetStation 应用支持目录。Codex 的 Interrupt 表示中断，显示为空闲。

WSL 和服务器上部署的 Hermes 都通过 hooks/pixel-office 监听 agent:start 和 agent:end，按尚未结束的网关请求统计，取消或提前返回时自动清理。等待用户确认期间若请求仍未返回也算进行中。独立 CLI、定时任务与脱离请求的后台工作不在此范围。插件每 10 秒写一次本地心跳，超过 30 秒或版本过旧显示未知。采集器每秒检查，变化时上报，每 10 秒保活。Mac 每 5 秒同步。服务器安装或升级插件后需在空闲时执行 systemctl --user restart hermes-gateway。
