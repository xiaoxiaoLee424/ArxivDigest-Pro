# ArxivDigest-Pro · Windows 安装说明（给协作者）

> 结论先说：你截图里的报错**不是路径问题**，是 `pip install` 第一步就失败了，导致 `fastapi` 没装上。
> 按下面顺序做，5 分钟能跑起来。

---

## 0. 先看一眼环境

打开 PowerShell 或 CMD，执行：

```bat
python --version
where python
```

要求：**Python 3.10 ~ 3.12**（3.13 也行）。
如果显示的是 `d:\anaconda3\...`，说明在用 Anaconda 的 base 环境 —— **不要在里面装**，下一步会建独立环境。

> 建议先把项目挪到**纯英文、无空格**的路径，例如 `C:\dev\arxivtools\ArxivDigest-Pro`。
> 你现在的路径 `D:\Users\chai\Desktop\工作\arxivtools\...` 含中文，部分依赖（尤其是 PyMuPDF、ffmpeg 相关）对中文路径偶尔会出问题。

---

## 1. 建一个独立虚拟环境

在**项目根目录**（能看到 `requirements.txt` 的那一层）打开终端：

```bat
cd /d C:\dev\arxivtools\ArxivDigest-Pro
py -3.12 -m venv .venv
.venv\Scripts\activate
```

激活成功的标志：命令行前面出现 `(.venv)`。

---

## 2. 装依赖（用国内镜像）

```bat
python -m pip install -U pip -i https://pypi.tuna.tsinghua.edu.cn/simple
python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

这一步会下载约 **300 MB**（PyMuPDF、scikit-learn、edge-tts 都不小），耐心等。

### 如果卡在 tqdm 上

你截图里的报错是：

```
ERROR: Could not find a version that satisfies the requirement tqdm>=4.68.0 (from versions: none)
```

处理办法（任选其一）：

```bat
:: 办法一：单独装，不锁版本
python -m pip install tqdm -i https://pypi.tuna.tsinghua.edu.cn/simple

:: 办法二：编辑 requirements.txt，把 tqdm>=4.68.0 改成 tqdm，再重跑第 2 步
```

> `from versions: none` 一般意味着**索引源不可达**，不是版本太高。换镜像基本都能解决。

### 其他常见安装失败

| 报错 | 处理 |
|---|---|
| `Could not find a version that satisfies the requirement xxx` | 换镜像；或把该行版本号去掉 |
| `Microsoft Visual C++ 14.0 is required` | 装 [VC++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) |
| `SSL: CERTIFICATE_VERIFY_FAILED` | 关掉公司代理/杀软，或加 `--trusted-host pypi.tuna.tsinghua.edu.cn` |

---

## 3. 确认依赖真的装上了

```bat
python -c "import fastapi, fitz, sklearn, edge_tts; print('依赖 OK')"
```

必须打印 `依赖 OK`。**如果这里报错，别往下走** —— 后面所有报错都是这一步的连锁反应。

---

## 4. 启动

必须在**项目根目录**执行（不要 `cd src`）：

```bat
python src\desktop_app.py
```

也可以双击 `Start_Desktop_App.command` 以外的：
- `Start_Desktop_App.bat` —— 桌面窗口
- `Start_Web_Dashboard.bat` —— 浏览器模式

### 关于路径（你的疑问）

| 事项 | 说明 |
|---|---|
| 必须在项目根目录运行 | `python src\desktop_app.py`，程序内部会自己把 `src` 加进 `sys.path` |
| 不用手动设 PYTHONPATH | 也不用 `cd src` 再跑 |
| 数据目录 | 在**脚本/App 同级**，不是终端当前目录，所以换目录启动不影响数据 |
| 整个文件夹可以随便移动 | 只要别单独挪 `src`、`config.yaml`、`prompts/` |

---

## 5. 验证跑起来了

浏览器打开：

```
http://127.0.0.1:8080/api/health      → 应返回 JSON，200
http://127.0.0.1:8080/desktop         → 电脑版界面
http://127.0.0.1:8080/mobile          → 手机版界面
```

再点开「🧭 学科画像」：能看到 **14 个门类**的选择器，不是"加载失败: Not Found"，就算成功。

---

## 6. 还需要的两个外部依赖

| 功能 | 依赖 | 安装 |
|---|---|---|
| 解说视频工坊 | **ffmpeg** | `winget install Gyan.FFmpeg`，装完重开终端 |
| PDF 翻译 / 代码复现 | PyMuPDF | 已包含在 requirements.txt |

检查 ffmpeg：

```bat
ffmpeg -version
```

---

## 7. 常见问题速查

| 现象 | 原因 | 处理 |
|---|---|---|
| `ModuleNotFoundError: No module named 'fastapi'` | 依赖没装上 | 回到第 2、3 步 |
| `No module named 'fitz'` | 同上（学科画像会整块 404） | `pip install pymupdf` |
| 端口 8080 被占用 | 已有实例在跑 | 关掉旧窗口，或程序会自动换端口 |
| 界面空白 / 全黑 | 资源没加载 | 确认 `assets/` 目录存在且完整 |
| 「加载失败: Not Found」 | 后端扩展路由没注册 | 见上一行，通常是 `fitz` 缺失 |
| 邮箱验证码收不到 | 本机 SMTP 被拦 | 界面会把验证码直接回显，复制即可登录 |

---

## 8. 最短路径总结

```bat
cd /d C:\dev\arxivtools\ArxivDigest-Pro
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install -U pip -i https://pypi.tuna.tsinghua.edu.cn/simple
python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
python -c "import fastapi, fitz, sklearn, edge_tts; print('依赖 OK')"
python src\desktop_app.py
```

有任何一步报错，把**完整报错文本**发我（不要只发最后一行），我按报错定位。
