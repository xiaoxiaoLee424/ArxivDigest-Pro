<div align="center">

# ArxivDigest-Pro

**本地优先的 arXiv 论文发现 · 硬核反拼接筛选 · 创作与跨端协同工作台**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Windows%20%7C%20iOS%20%7C%20Android-lightgrey)]()
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PRs](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)]()
由 [@xiaoxiaoLee424](https://github.com/xiaoxiaoLee424) 和 [@Hawaii-xwy](https://github.com/Hawaii-xwy) 共同发起并开发。

</div>

---

## 我们为什么做这个

科研人每天面对海量 arXiv 新论文，但从**找论文 → 筛水文 → 记笔记 → 组会汇报**这条路总是割裂的：

- 网页端密密麻麻看不下去，刷十篇有一半是"工程拼接怪"
- 通勤时用手机刷到好论文，回到电脑却同步不了
- 开题想查 idea 有没有撞车、组会要出海报和讲论文，得在七八个工具之间来回切

于是我们从「自动爬论文」这个最朴素的想法出发，一步步打通了**筛选 → 阅读 → 创作 → 跨端协同**的完整链路。

> **ArxivDigest-Pro** 是一套面向科研人员的 **Local-First** 论文发现、硬核反拼接筛选与创作工作台。

---

## 功能一览

### 🖥️ PC / 手机双端独立空间玻璃工作台

一套 FastAPI 后端，配合**完全独立**的 PC 端与手机端 PWA。

| | PC 端 | 手机端 |
|---|---|---|
| 形态 | 可打包 Win / Mac 桌面客户端 | PWA，适配 iOS 灵动岛与安卓安全区 |
| 壁纸 | 6 套动态粒子壁纸 | visionOS 风格**动态视频背景** + 4 套静态壁纸 |
| 自定义壁纸 | ✅ 独立存储，不影响手机 | ✅ 独立存储，不影响 PC |
| 其他 | 放大镜开机动画、可拖动贴边的互动桌宠 | 同左 |

### 🎬 5 种沉浸式刷论文模式

| 模式 | 说明 |
|---|---|
| **抖音模式** | 竖屏无限刷论文，双击点赞收藏 |
| **探探模式** | 左滑跳过，右滑加入「24 小时待精读清单」 |
| **卡片速刷** | 精准检索 + 无限翻页 |
| **星河模式** | Paperscape 风格的论文宇宙可视化星图 |
| **摸鱼小游戏** | arXiv vs snarXiv 猜真假论文，刷累了测测学术直觉 |

### 🧪 AI 通用版 / 数学特化版 双模式 + 硬核「反拼接」打分

**AI 通用版**
- 聚合 arXiv 与 Hugging Face 实时论文流
- 用自然语言直接修改研究方向配置
- 两阶段深度筛选引擎，**工程拼接类论文强制打分 < 3.0 淘汰**
- 生成每日「精读日报」与「被拒日志」
- 自动提取 PDF、开源代码库、模型权重链接

**数学特化版**
- 接入 arXiv 与 Hexagon Math 预印本
- 数学证明级深度评审
- 内置离线 KaTeX 公式渲染，断网也能看复杂公式

### 🎨 科研创作与调研工具箱

- **学术海报工坊** — 一键生成三栏排版学术海报 PDF
- **解说视频工坊** — 自动提取论文配图，调用 ffmpeg 剪辑解说视频
- **新点子查重实验室** — 中英文 Idea，联动 arXiv + Semantic Scholar 做语义查重
- **全网热榜** — 融合 Hugging Face Daily Papers 与 Emergent Mind

### 🔗 跨网连手机、实时协同与定时推送

- **跨网连手机** — 内置 Cloudflare / Tailscale / ngrok 隧道，出门用 4G/5G 扫码直连家里电脑，手机可遥控抓取论文、一键打开本地 PDF
- **实时笔记 & 收藏** — 24h 待精读清单 + 永久收藏，手机与电脑双向同步
- **评论区** — 默认本机私密记录；另附轻量云端共享评论服务（Docker 一键部署），可与同门共享讨论
- **定时日报** — 每天早 8 点自动运行，支持 SMTP 邮件（带 PDF 附件）、Gmail OAuth、飞书、钉钉、免配置本机收件箱

### 🔒 本地优先、隐私安全、零门槛

- 默认**仅监听本机**
- 开启公网隧道强制口令登录 + 可撤销随机 Token
- 敏感设置仅限本机访问
- **不填大模型 API Key 也能启动**，海报 / 视频 / 查重自动降级为基础模式


---


---

## 界面预览

<div align="center">

### 🖥️ 电脑端 · 空间玻璃工作台

<img src="docs/screenshots/desktop.png" width="900" alt="电脑端工作台" />

<br/><br/>

### 📱 手机端 · PWA 沉浸式入口

<table><tr>
<td align="center"><img src="docs/screenshots/mobile.jpg" width="290" alt="手机端主页" /><br/><sub>手机端主页</sub></td>
<td align="center"><img src="docs/screenshots/splash.jpg" width="290" alt="手机端开机动画" /><br/><sub>放大镜开机动画</sub></td>
</tr></table>

</div>

---

## 快速开始

### 环境要求

| 项 | 要求 |
|---|---|
| Python | **3.10 ~ 3.12**（3.13 亦可，勿用 3.6/3.7） |
| 系统 | macOS / Windows / Linux |
| 磁盘 | 约 1 GB（依赖较重：PyMuPDF + scikit-learn + edge-tts） |
| 可选 | **ffmpeg**（仅「解说视频工坊」需要） |

> ⚠️ 不要装在 **Anaconda base** 或系统 Python 里，请用独立虚拟环境，否则容易出现依赖冲突或 `ModuleNotFoundError`。

### 1. 获取代码

```bash
git clone https://github.com/xiaoxiaoLee424/ArxivDigest-Pro.git
cd ArxivDigest-Pro/ArxivDigest-Pro        # 注意：这里有两层同名目录
```

### 2. 创建虚拟环境

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows（PowerShell / CMD）**

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
```

### 3. 安装依赖

```bash
python -m pip install -U pip
python -m pip install -r requirements.txt
```

国内网络建议加镜像（**可解决 `Could not find a version that satisfies the requirement ...`**）：

```bash
python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 4. 验证依赖（重要）

```bash
python -c "import fastapi, fitz, sklearn, edge_tts; print('依赖 OK')"
```

必须打印 `依赖 OK`。**若这步失败，后面启动一定报错**（最常见是 `No module named 'fastapi'` / `'fitz'`，后者会导致「学科画像」等模块整块 404）。

### 5. 启动

**必须在项目根目录执行**（`src` 会自动加入 `sys.path`，不要 `cd src`）：

```bash
python src/desktop_app.py        # 桌面窗口
# 或
python src/web_dashboard.py      # 浏览器模式，访问 http://127.0.0.1:8080/desktop
```

Windows 也可直接双击 `Start_Desktop_App.bat` / `Start_Web_Dashboard.bat`。

验证：

```
http://127.0.0.1:8080/api/health   → 200
http://127.0.0.1:8080/desktop      → 电脑版
http://127.0.0.1:8080/mobile       → 手机版
```

### 6. 打包桌面客户端（macOS）

```bash
bash build_mac_app.sh
# 产物：dist/ArxivDigest-Pro.app
```

> 打包必需参数见脚本内注释：`--paths ./src`、两个 UI 的 `--add-data`、`assets`、`config.math.yaml`，缺一个就会白屏或资源 404。

### 7. 部署云端共享评论服务（可选）

```bash
cd comment-service
docker compose up -d --build        # 记得替换 Caddyfile 里的域名
```

### 安装排错

Windows 用户的完整排错步骤见 **[WINDOWS-安装说明.md](WINDOWS-安装说明.md)**，涵盖：

- `tqdm` / `fastapi` / `fitz` 等依赖装不上的处理
- 中文路径导致的问题
- 端口占用、界面空白、验证码收不到
- 相对路径与数据目录规则

---

## 项目结构

```
ArxivDigest-Pro/
├── src/
│   ├── desktop_ui.html    # PC 端独立前端
│   ├── mobile_ui.html     # 手机端独立前端（PWA）
│   ├── web_dashboard.py   # FastAPI 统一后端
│   ├── desktop_app.py     # 桌面窗口启动器
│   ├── relevancy.py       # 反拼接硬核打分引擎
│   ├── paper_analyzer.py  # AI / 数学双模式深度评审
│   ├── media_studio.py    # 海报 PDF 与解说视频
│   ├── live_feed.py       # arXiv + HF + Hexagon 论文流
│   └── ...
├── assets/                # 壁纸 / 背景视频 / 离线 KaTeX
├── config.yaml            # AI 通用版配置
└── config.math.yaml       # 数学特化版配置

comment-service/           # 云端共享评论服务（FastAPI + SQLite + Docker）
```

---

## 配置说明

所有密钥都放在 `.env`（**不会进入版本库**）：

```bash
cp ArxivDigest-Pro/.env.template ArxivDigest-Pro/.env
# 填入 OPENAI_API_KEY / OPENAI_BASE_URL / SMTP_* 等
```

支持任何 **OpenAI 兼容接口**（OpenAI、Gemini、DeepSeek、本地 vLLM 均可）。

---

## 参与贡献

项目还在持续打磨中，欢迎 **Star** ⭐、提 Issue、发 PR。

- 发现 bug → 提 [Issue](https://github.com/xiaoxiaoLee424/ArxivDigest-Pro/issues)
- 想加功能 → 先开 Issue 讨论，避免重复劳动
- 提交代码 → Fork + PR，附上改动说明

---

<div align="center">

**如果这个项目帮你省下了一点读水文的时间，欢迎点个 Star ⭐**

</div>
