# 轻浮待办 · Qingfu Todo

> 一条贴在屏幕边缘的待办胶囊，随手记下，不打断思路；到点还会主动叫你。

![Version](https://img.shields.io/badge/version-v3.1-6366F1)
![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D4)
![UI](https://img.shields.io/badge/UI-WebView2%20%2B%20HTML-5B8DEF)
![License](https://img.shields.io/badge/License-MIT-22C55E)

**轻浮待办**是一款常驻屏幕右侧的轻量 Windows 桌面待办浮窗。收起时，它只是一条不抢空间的贴边胶囊；展开后，是一块带毛玻璃质感的待办面板。

输入一句「明天下午 3 点半和产品开会」，它会自动拆出标题和时间；点一下麦克风，直接唤起 Windows 原生语音听写；到点后，它会用 Windows 原生通知主动提醒你。待办和设置全部保存在本机 JSON 文件里，不注册账号、不上传云端。

![轻浮待办界面预览](docs/preview.png)

> 界面预览使用内置示例数据；实际桌面版以无边框置顶浮窗运行，不占任务栏，并收纳在右下角系统托盘。

---

## 🆕 v3.1 更新亮点

- **🖼️ 修复黑底框**：移除 Windows 下容易渲染异常的 WebView2 透明通道，改为不透明窗口并将背景色严格同步深浅主题，收起胶囊与展开面板四周不再出现纯黑矩形底框。
- **📐 原生圆角裁切**：窗口紧贴胶囊 / 面板实际尺寸，右侧无缝贴边，左侧使用 Win32 `SetWindowRgn` 做原生平滑圆角，零黑边、零多余留白。
- **🩹 胶囊尺寸与白色亮边修复**：覆盖 pywebview 默认 200px 最小宽度限制，收起时真正做到 56px 宽、文字和数量角标完整居中；同时关闭 DWM 阴影外框，消除左侧圆角外沿的白色亮边。
- **🔁 保留全部 v3 能力**：到点通知、点 `×` 缩回胶囊、托盘收纳、不占任务栏、Win + H 语音输入与单实例运行全部保留。

## 🆕 v3 更新亮点

- **⏰ 到点原生弹窗提醒**：后台每 10 秒检查一次到期任务，到点直接弹出 Windows 10/11 原生 Toast 通知，并带应用内横幅与轻柔提示音；启动时也会补发 5 分钟内错过的提醒。
- **🔁 提醒去重不轰炸**：每条任务在 `todos.json` 中记录 `notified / notifiedAt` 状态，同一条只提醒一次；把时间改到未来或重新开启任务会自动重置提醒。
- **✕ 点 × 不再误退出**：右上角 `×`、`Esc`、`Alt + F4` 都只会缩回屏幕边缘胶囊，后台提醒线程继续运行；要真正退出请点顶部 `···` 菜单里的「彻底退出」。
- **⚙️ 提醒控制中心**：`···` 菜单里可以随时开关「到点弹通知」和「提醒提示音」，还能点「测试通知」立即确认电脑弹窗是否正常。

---

## ✨ 为什么是「轻浮」待办？

大多数待办应用的问题不是功能不够，而是**太重了**：打开它本身就需要一个决定。轻浮待办把记录成本压到最低：

- **不占任务栏**：普通窗口要么最小化，要么占任务栏；轻浮待办从任务栏消失，只留一个托盘图标在右下角的 `^` 收纳区里。
- **贴边隐身**：收起后只有 56px 宽的胶囊和待办数量角标，需要时点一下才展开。
- **一句话录入**：时间写在自然语言里就行，不用点日期选择器、不用选时区。
- **说完就记**：直接调用 Windows 自带的 `Win + H` 听写，不接第三方语音 API，也没有额外费用。
- **到点就喊**：Windows 原生 Toast 通知 + 提示音，不用一直盯着浮窗。
- **纯本地数据**：所有内容都在自己的电脑上，关掉网络也能用。

---

## 🚀 功能亮点

| 功能 | 说明 |
| --- | --- |
| 🧲 贴边悬浮胶囊 | 收起时贴靠屏幕右侧，始终置顶；可拖动小横条调整停靠高度 |
| 🪟 毛玻璃待办面板 | 展开后显示输入框、实时解析预览、筛选标签和任务列表 |
| 🗣️ 自然语言时间解析 | 支持「明天下午 3 点半」「今晚 7 点」「下周三 14:30」「30 分钟后」等表达 |
| 👀 实时解析预览 | 输入时直接显示识别出的时间与清理后的标题，按回车即可创建 |
| 🎙️ Windows 原生语音听写 | 点击麦克风按钮，通过系统 `Win + H` 语音输入，无需 API Key |
| ⏰ 到点 Windows 通知 | 后台每 10 秒巡检，到点弹出系统 Toast + 柔和提示音，支持 5 分钟内补发 |
| 🔁 去重与状态持久化 | `notified / notifiedAt` 写入本地文件，避免重复打扰；修改时间自动重置 |
| 🗂️ 任务管理 | 全部 / 待办 / 已完成筛选、完成勾选、双击编辑、删除、一键清除已完成 |
| 📌 状态提示 | 自动标记「已逾期」「今天」「明天」「已提醒」和具体日期，按时间自动排序 |
| 🌗 深浅主题 | 一键切换浅色 / 深色毛玻璃外观，主题随设置持久化 |
| 🧰 系统托盘收纳 | 不占任务栏；托盘左键展开 / 收起，右键可测试通知或彻底退出 |
| 🛡️ 防误关 | 点 `×` / `Esc` / `Alt+F4` 只缩回边缘胶囊，不终止后台提醒 |
| 🔒 本地持久化 | `todos.json` 保存任务，`settings.json` 保存主题、停靠位置和提醒开关 |
| 🧱 单实例运行 | 重复启动不会出现多个浮窗；屏幕缩放与 DPI 自动适配 |

---

## 🗣️ 自然语言时间解析

时间可以从句子里直接识别，并从标题中自动剔除：

| 输入 | 识别结果 |
| --- | --- |
| `30分钟后 喝水休息一下` | 标题「喝水休息一下」，30 分钟后提醒 |
| `今晚7点半 取快递` | 标题「取快递」，今天 19:30 |
| `明天上午10点提交周报` | 标题「提交周报」，明天 10:00 |
| `下周三 14:30 和设计师评审` | 标题「和设计师评审」，下周三 14:30 |
| `后天下午3点 交实验报告` | 标题「交实验报告」，后天 15:00 |
| `10月1日 交作业` | 标题「交作业」，10 月 1 日 09:00 |
| `in 30 minutes stand up` | 标题「stand up」，30 分钟后 |
| `tomorrow 10:00 submit report` | 标题「submit report」，明天 10:00 |

也支持「今晚 / 明早 / 明晚 / 大后天」「这周 / 下周 / 下下周」「一刻钟 / 半小时 / N 小时后」「上午 / 下午 / 晚上」等常见组合。没有识别到时间时会创建一条「未设时间」的待办，之后可以手动编辑时间。

> 想立刻体验提醒功能：展开面板后点 `···` → 「测试通知」，或直接输入一条 `1分钟后 喝水测试提醒`。

---

## 📦 快速开始

### 环境要求

- **系统**：Windows 10 1903+ 或 Windows 11
- **运行时**：Microsoft Edge WebView2 Runtime（Windows 11 已内置；Windows 10 可从 [微软官网](https://developer.microsoft.com/microsoft-edge/webview2/) 安装）
- **Python**：3.9 及以上，安装时勾选 `Add Python to PATH`

### 启动方式

```bash
git clone https://github.com/AndN0r/qingfu-todo.git
cd qingfu-todo
pip install -r requirements.txt
python app.py
```

也可以直接双击 **`启动浮窗.bat`**：它会自动检查并安装缺少的依赖，然后用 `pythonw` 启动，不会弹出黑色控制台窗口。

首次运行会在当前目录自动生成：

- `todos.json`：待办数据（初次运行会写入 3 条示例任务）
- `settings.json`：主题、停靠高度和提醒开关

这两个文件已加入 `.gitignore`，你的个人待办不会被提交到仓库。

---

## 🎮 使用说明

| 操作 | 效果 |
| --- | --- |
| 点击右侧胶囊 | 展开待办面板 |
| 点击面板右上角 `×`、按 `Esc` 或 `Alt+F4` | 缩回贴边胶囊，后台提醒继续运行 |
| 点击顶部 `···` | 打开提醒菜单：开关通知、开关提示音、测试通知、彻底退出 |
| 按住标题栏空白处 / 胶囊小横条拖动 | 调整浮窗位置，松手自动记忆停靠高度 |
| 输入内容后按 `Enter` 或点「添加」 | 创建待办并自动识别时间 |
| 点击麦克风按钮 | 唤起 Windows `Win + H` 语音听写 |
| 双击任务标题或点击铅笔图标 | 编辑标题和时间，可清空时间 |
| 点击任务左侧圆圈 | 切换完成 / 未完成 |
| 点击顶部标签 | 在「全部」「待办」「已完成」之间筛选 |
| 左键点击托盘图标 | 展开 / 收起待办浮窗 |
| 右键托盘图标 | 展开 / 收起、测试通知、彻底退出 |
| `···` 菜单 → 彻底退出 | 停止后台提醒并完全退出程序 |

> **找不到托盘图标？** 点击任务栏右下角的 `^` 箭头，图标「轻浮待办」收纳在隐藏图标区中。也可以把它从 `^` 面板拖到任务栏上固定显示。

**开机自启（可选）**：按 `Win + R` 输入 `shell:startup`，把 `启动浮窗.bat` 的快捷方式放进启动文件夹即可。

---

## 🔔 到点提醒是怎么工作的？

1. 程序启动后开启一个后台守护线程，每 **10 秒** 扫描一次尚未完成、尚未提醒且带有效 `dueAt` 的任务。
2. 当 `dueAt` 落在当前时间前 5 分钟到现在之间，就会触发提醒：
   - 先把任务标记为 `notified: true` 并写入 `notifiedAt`，避免重复弹窗；
   - 通过无窗口 PowerShell 调用 Windows `ToastNotificationManager` 弹出系统通知；
   - 同时在浮窗内显示提醒横幅并播放轻柔提示音（可在菜单中关闭）。
3. 如果把任务改到未来时间、取消完成或重新打开任务，`notified` 会自动重置，下一次到点会再次提醒。
4. 点右上角 `×` 只缩回胶囊，提醒线程继续工作；只有 `···` 菜单或托盘里的「彻底退出」才会真正停止提醒。

> 若没有弹出通知，请检查 Windows「设置 → 系统 → 通知」是否允许 PowerShell / 专注助手是否开启了勿扰模式，然后在 `···` 菜单点「测试通知」。

---

## 🏗️ 技术架构

```mermaid
flowchart LR
    subgraph Renderer["渲染层 · ui.html"]
        UI["毛玻璃界面<br/>自然语言时间解析<br/>交互与提醒横幅"]
    end

    subgraph Host["宿主层 · app.py"]
        API["FloatingTodoApi<br/>pywebview JS Bridge"]
        REMIND["后台提醒线程<br/>每 10 秒巡检 dueAt"]
        WIN["Win32 / ctypes<br/>DPI · Win+H · 任务栏隐藏"]
        TRAY["pystray 托盘图标"]
        TOAST["Windows 原生 Toast<br/>WinRT / PowerShell"]
    end

    DATA[("本地 JSON<br/>todos.json / settings.json")]
    WEBVIEW["Microsoft Edge WebView2<br/>硬件加速渲染"]

    UI <--> WEBVIEW
    UI <-->|"window.pywebview.api"| API
    API <--> DATA
    API --> REMIND
    REMIND --> TOAST
    REMIND -->|"evaluate_js 横幅"| UI
    API --> WIN
    API --> TRAY
```

### 技术选型

- **Python 3 + pywebview**：用系统自带的 Edge WebView2 承载界面，不需要打包 Chromium，也不用 Node.js 构建；窗口无边框、始终置顶，启动轻。
- **纯 HTML / CSS / JavaScript**：所有界面和交互都集中在单文件 `ui.html` 中，零构建、零前端依赖。直接用浏览器打开 `ui.html` 也能预览（数据写入浏览器 `localStorage`）。
- **自然语言解析器**：手写中文 + 简单英文时间解析，不依赖云端 NLP 或大模型，离线、即时、免费。
- **ctypes + Win32 API**：通过 `GetWindowLongW` / `SetWindowLongW` 把窗口设为 `WS_EX_TOOLWINDOW` 并移除 `WS_EX_APPWINDOW`，让窗口从任务栏隐藏；通过 `keybd_event` 触发 `Win + H`。
- **Windows 原生通知**：提醒线程通过 PowerShell WinRT 调用 `ToastNotificationManager`，不引入额外 Python 依赖；通知脚本以临时 UTF-8 文件执行，避免中文乱码和进程挂起。
- **pystray + Pillow**：在右下角系统托盘创建图标和菜单，关闭任务栏入口后仍能随时唤出浮窗。
- **原子写入**：JSON 先写 `.tmp` 再 `os.replace`，降低异常退出导致数据损坏的概率。

### 项目结构

```text
qingfu-todo/
├─ app.py              # pywebview 窗口宿主、JS API、提醒线程、Win32 能力、托盘
├─ ui.html             # 界面、毛玻璃样式、时间解析与交互逻辑
├─ icon.ico            # 应用与托盘图标
├─ 启动浮窗.bat         # Windows 一键启动脚本
├─ 使用说明.md          # 给普通用户的简明说明
├─ requirements.txt    # Python 依赖
├─ docs/
│  └─ preview.png      # 界面预览
├─ LICENSE             # MIT
└─ .gitignore
```

### 数据格式

`todos.json` 是一个任务数组：

```json
[
  {
    "id": "t_1797668692590_7k85",
    "title": "学习长除法",
    "dueAt": 1797672292590,
    "completed": false,
    "notified": false,
    "notifiedAt": null,
    "createdAt": 1797668692590,
    "completedAt": null
  }
]
```

- `dueAt` 为毫秒时间戳，`null` 表示未设置时间。
- `notified` / `notifiedAt` 用于去重，确保同一任务只弹一次通知。
- `settings.json` 保存 `theme`、`y_ratio`、`reminders_enabled`、`sound_enabled`。

---

## 🛠️ 开发与自定义

```bash
# 安装依赖
pip install -r requirements.txt

# 调试启动（保留控制台输出）
python app.py

# 仅预览界面（不启动桌面窗口，数据写入 localStorage）
start "" ui.html
```

- **改界面**：直接编辑 `ui.html`，刷新即可；桌面版重启后生效。
- **改时间解析**：`ui.html` 中的 `parseTaskInput()`。
- **改提醒频率**：`app.py` 顶部的 `REMINDER_POLL_SECONDS`、`REMINDER_MISSED_WINDOW_MS`。
- **改窗口尺寸**：`app.py` 顶部的 `PILL_W`、`PILL_H`、`PANEL_W`、`PANEL_H`。
- **改托盘行为**：`app.py` 中的 `setup_tray()`。

---

## ❓ 常见问题

**到点没有弹通知？**
先展开面板点 `···` → 「测试通知」。如果测试通知也没有，检查 Windows「设置 → 系统 → 通知」是否关闭了通知或开启了专注助手；并确认 `···` 菜单里的「到点弹通知」处于开启状态。

**点了 × 程序怎么没退出？**
这是 v3 的防误关设计：`×` / `Esc` / `Alt+F4` 只会缩回右侧边缘胶囊，提醒仍在后台运行。要退出请点 `···` → 「彻底退出」，或右键托盘图标选择「彻底退出」。

**托盘里没有图标？**
点击任务栏右下角的 `^` 展开隐藏图标区。如果仍找不到，确认已安装 `pystray` 和 `Pillow`，并检查应用是否仍在运行。

**按了麦克风没有反应？**
先确认 Windows 设置中开启了「语音输入 / 听写」并允许麦克风权限；也可以手动按 `Win + H` 测试系统听写是否正常工作。

**窗口打不开或空白？**
通常是缺少 Microsoft Edge WebView2 Runtime。安装后重新启动即可。

**不用 Python 可以吗？**
当前仓库提供源码运行方式；后续如需独立可执行文件，可用 PyInstaller 或 Nuitka 自行打包。

---

## 📄 License

本项目基于 [MIT License](LICENSE) 开源，欢迎 Star、Fork 和提 Issue。

如果轻浮待办让你的桌面清爽了一点，也欢迎分享给同样被臃肿待办软件折磨的朋友。