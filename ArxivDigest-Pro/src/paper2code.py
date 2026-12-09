"""源码复现工作台：静态架构解析 + 论文→代码的多智能体流水线（规划 / 分析 / 生成）。

针对两个已知痛点做了改进：

1. **解决「AI 幻觉 & 缓存滞后」（DeepWiki / GitDiagram 的问题）**
   架构图不靠大模型猜，直接静态解析源码：Python 用 ``ast`` 取 import / class / 函数，
   JS/TS 用正则取 import / require；再按目录聚合模块、算 fan-in / fan-out 耦合度，
   输出 **100% 来自真实代码** 的 Mermaid 依赖图。

2. **解决「看起来像、跑起来全错」（Paper2Code 的问题）**
   不做「一口气生成整个仓库」，而是人机协同 + 单元测试驱动：
   Planner 先拆算法步骤 → Analyzer 定张量接口契约 → Generator 只生成核心模块，
   并强制附带 shape / 前向传播的断言测试；训练循环与超参留到最后一步再由人确认。
"""
import ast
import json
import os
import re
import shutil
import tarfile
import tempfile
import zipfile
from typing import Any, Dict, List, Optional, Tuple

import requests

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".idea", ".mypy_cache",
             ".pytest_cache", "site-packages", ".next", "coverage"}
CODE_EXT = {".py", ".js", ".ts", ".tsx", ".jsx", ".m", ".cpp", ".c", ".h", ".hpp", ".java", ".go", ".rs"}
MAX_FILES = 500


# ---------------------------------------------------------------- repo fetching
def parse_repo_source(source: str) -> Tuple[str, str]:
    """'owner/repo' | github url | 本地路径 → (kind, value)。"""
    s = (source or "").strip()
    if not s:
        raise ValueError("请填写 GitHub 仓库地址或本地源码目录")
    if os.path.isdir(s):
        return "path", os.path.abspath(s)
    m = re.search(r"github\.com/([^/]+)/([^/#?]+)", s)
    if m:
        return "github", f"{m.group(1)}/{m.group(2).replace('.git', '')}"
    if re.match(r"^[\w.\-]+/[\w.\-]+$", s):
        return "github", s.replace(".git", "")
    raise ValueError("无法识别的仓库地址，请填 owner/repo 或 https://github.com/owner/repo")


def fetch_repo(source: str, workdir: str) -> Dict[str, Any]:
    kind, value = parse_repo_source(source)
    if kind == "path":
        return {"path": value, "source": value, "kind": "local", "temp": False}
    owner_repo = value
    dest = os.path.join(workdir, "repo")
    os.makedirs(dest, exist_ok=True)
    last_err = ""
    for branch in ("main", "master"):
        url = f"https://codeload.github.com/{owner_repo}/tar.gz/refs/heads/{branch}"
        try:
            resp = requests.get(url, timeout=60, stream=True)
            if resp.status_code != 200:
                last_err = f"HTTP {resp.status_code} ({branch})"
                continue
            tgz = os.path.join(workdir, "repo.tar.gz")
            with open(tgz, "wb") as f:
                for chunk in resp.iter_content(65536):
                    f.write(chunk)
            with tarfile.open(tgz, "r:gz") as tar:
                members = [m for m in tar.getmembers() if m.isfile()]
                if len(members) > 4000:
                    raise ValueError("仓库文件过多（>4000），请改用本地路径分析")
                tar.extractall(dest)
            roots = [d for d in os.listdir(dest) if os.path.isdir(os.path.join(dest, d))]
            root = os.path.join(dest, roots[0]) if len(roots) == 1 else dest
            return {"path": root, "source": owner_repo, "kind": "github", "branch": branch,
                    "temp": True, "temp_dir": workdir}
        except Exception as err:  # noqa: BLE001
            last_err = str(err)
    raise ValueError(f"拉取仓库失败：{last_err}")


# ---------------------------------------------------------------- static analysis
def _py_info(path: str) -> Dict[str, Any]:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            src = f.read()
    except Exception:
        return {"imports": [], "classes": [], "functions": [], "loc": 0, "doc": ""}
    loc = len([l for l in src.splitlines() if l.strip() and not l.strip().startswith("#")])
    imports: List[str] = []
    classes: List[str] = []
    functions: List[str] = []
    doc = ""
    try:
        tree = ast.parse(src)
        doc = (ast.get_docstring(tree) or "").strip().split("\n")[0][:200]
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.append(node.module)
            elif isinstance(node, ast.ClassDef):
                classes.append(node.name)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append(node.name)
    except SyntaxError:
        imports = re.findall(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))", src, re.M)
        imports = [a or b for a, b in imports] if imports and isinstance(imports[0], tuple) else []
    return {"imports": imports, "classes": classes[:80], "functions": functions[:200], "loc": loc, "doc": doc}


def _js_info(path: str) -> Dict[str, Any]:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            src = f.read()
    except Exception:
        return {"imports": [], "classes": [], "functions": [], "loc": 0, "doc": ""}
    loc = len([l for l in src.splitlines() if l.strip()])
    imports = re.findall(r"""(?:import\s+.*?from\s+['"]([^'"]+)['"]|require\(\s*['"]([^'"]+)['"]\s*\))""", src)
    flat = [a or b for a, b in imports]
    classes = re.findall(r"\bclass\s+([A-Za-z_$][\w$]*)", src)
    functions = re.findall(r"\bfunction\s+([A-Za-z_$][\w$]*)", src)
    return {"imports": flat, "classes": classes[:60], "functions": functions[:120], "loc": loc, "doc": ""}


def _module_name(rel: str) -> str:
    rel = rel.replace(os.sep, "/")
    for ext in CODE_EXT:
        if rel.endswith(ext):
            rel = rel[: -len(ext)]
            break
    return rel.replace("/", ".")


def _resolve_import(imp: str, modules: List[str]) -> str:
    cand = imp.replace("/", ".").lstrip(".")
    if cand in modules:
        return cand
    for m in modules:
        if m.endswith("." + cand) or m == cand:
            return m
    head = cand.split(".")[0]
    for m in modules:
        if m == head or m.endswith("." + head) or m.split(".")[0] == head:
            return m
    return ""


def analyze_repo(source: str, workdir: Optional[str] = None) -> Dict[str, Any]:
    tmp = None
    if workdir is None:
        tmp = tempfile.mkdtemp(prefix="adp_repo_")
        workdir = tmp
    try:
        info = fetch_repo(source, workdir)
        root = info["path"]
        files: List[str] = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
            for fn in filenames:
                if os.path.splitext(fn)[1].lower() in CODE_EXT:
                    files.append(os.path.relpath(os.path.join(dirpath, fn), root))
                if len(files) >= MAX_FILES:
                    break
            if len(files) >= MAX_FILES:
                break

        modules: Dict[str, Dict[str, Any]] = {}
        for rel in files:
            full = os.path.join(root, rel)
            ext = os.path.splitext(rel)[1].lower()
            meta = _py_info(full) if ext == ".py" else _js_info(full)
            name = _module_name(rel)
            meta.update({"path": rel.replace(os.sep, "/"), "name": name, "ext": ext})
            modules[name] = meta

        names = list(modules.keys())
        edges: List[Tuple[str, str]] = []
        for name, meta in modules.items():
            for imp in meta.get("imports", [])[:60]:
                target = _resolve_import(imp, names)
                if target and target != name:
                    edges.append((name, target))
        edges = sorted(set(edges))

        fan_out: Dict[str, int] = {n: 0 for n in names}
        fan_in: Dict[str, int] = {n: 0 for n in names}
        for a, b in edges:
            fan_out[a] = fan_out.get(a, 0) + 1
            fan_in[b] = fan_in.get(b, 0) + 1

        total_loc = sum(m.get("loc", 0) for m in modules.values())
        # 只画体积最大的 28 个模块，避免图变成蜘蛛网
        top = sorted(names, key=lambda n: modules[n].get("loc", 0), reverse=True)[:28]
        top_set = set(top)
        mermaid = ["flowchart LR"]
        dirs: Dict[str, List[str]] = {}
        for n in top:
            parts = modules[n]["path"].split("/")
            group = parts[0] if len(parts) > 1 else "."
            dirs.setdefault(group, []).append(n)
        for gi, (group, nodes) in enumerate(sorted(dirs.items())):
            mermaid.append(f'  subgraph G{gi}["{group}"]')
            for n in nodes:
                label = n.split(".")[-1]
                mermaid.append(f'    {_safe_id(n)}["{label}<br/>{modules[n].get("loc", 0)} LOC"]')
            mermaid.append("  end")
        for a, b in edges:
            if a in top_set and b in top_set:
                mermaid.append(f"  {_safe_id(a)} --> {_safe_id(b)}")
        for n in top:
            if fan_in.get(n, 0) == 0 and fan_out.get(n, 0) == 0:
                mermaid.append(f"  {_safe_id(n)}")

        # 依赖环（简单 2 跳检测）
        cycles = []
        edge_set = set(edges)
        for a, b in edges:
            if (b, a) in edge_set and a < b:
                cycles.append([a, b])

        entry = [n for n in names if n.split(".")[-1] in ("main", "app", "cli", "__main__", "index", "server", "run")]
        tests = [n for n in names if "test" in n.lower() or n.lower().startswith("tests")]
        deps = []
        for req in ("requirements.txt", "pyproject.toml", "package.json", "environment.yml"):
            p = os.path.join(root, req)
            if os.path.isfile(p):
                deps.append(req)
        readme = ""
        for rn in ("README.md", "readme.md", "README.rst"):
            p = os.path.join(root, rn)
            if os.path.isfile(p):
                try:
                    with open(p, "r", encoding="utf-8", errors="ignore") as f:
                        readme = f.read()[:1500]
                except Exception:
                    pass
                break

        hotspots = sorted(names, key=lambda n: (fan_in.get(n, 0) * 2 + fan_out.get(n, 0)), reverse=True)[:10]
        return {
            "status": "ok",
            "repo": info.get("source", source),
            "kind": info.get("kind", ""),
            "root_files": sorted(os.listdir(root))[:40],
            "stats": {
                "files": len(files), "modules": len(modules), "loc": total_loc,
                "edges": len(edges), "cycles": len(cycles),
                "classes": sum(len(m.get("classes", [])) for m in modules.values()),
                "functions": sum(len(m.get("functions", [])) for m in modules.values()),
            },
            "modules": [
                {
                    "name": n,
                    "path": modules[n]["path"],
                    "loc": modules[n].get("loc", 0),
                    "classes": modules[n].get("classes", [])[:20],
                    "functions": modules[n].get("functions", [])[:30],
                    "fan_in": fan_in.get(n, 0),
                    "fan_out": fan_out.get(n, 0),
                    "imports": [b for a, b in edges if a == n][:20],
                    "doc": modules[n].get("doc", ""),
                }
                for n in top
            ],
            "graph_mermaid": "\n".join(mermaid),
            "cycles": cycles[:10],
            "entrypoints": entry[:10],
            "tests": tests[:20],
            "manifests": deps,
            "hotspots": [{"module": n, "fan_in": fan_in.get(n, 0), "fan_out": fan_out.get(n, 0),
                          "loc": modules[n].get("loc", 0)} for n in hotspots],
            "readme": readme,
        }
    finally:
        if tmp and os.path.isdir(tmp):
            shutil.rmtree(tmp, ignore_errors=True)


def _safe_id(name: str) -> str:
    return "m_" + re.sub(r"[^A-Za-z0-9_]", "_", name)[:48]


# ---------------------------------------------------------------- multi-agent scaffold
_PLAN_SYS = (
    "你是论文复现流水线里的「规划 Agent」。只输出 JSON，不要解释。"
    '格式：{"steps":[{"id":"S1","name":"...","input":"...","output":"...","tensor":"...","risk":"..."}],'
    '"unknowns":["..."],"stop_conditions":["..."]}'
)
_ANALYZE_SYS = (
    "你是论文复现流水线里的「接口分析 Agent」。只输出 JSON。"
    '格式：{"interfaces":[{"name":"...","signature":"...","shapes":"...","notes":"..."}],'
    '"deps":["..."],"test_targets":["..."]}'
)
_GEN_SYS = (
    "你是论文复现流水线里的「生成 Agent」。只输出 JSON。"
    '格式：{"files":[{"path":"...","purpose":"...","code":"..."}],"tests":[{"path":"...","code":"..."}]}'
)


def _paper_brief(paper: Dict[str, Any]) -> str:
    fields = [
        ("标题", paper.get("title") or paper.get("title_zh")),
        ("摘要", (paper.get("abstract") or paper.get("summary") or "")[:1200]),
        ("核心思想", paper.get("core_idea") or ""),
        ("创新点", "；".join(paper.get("innovation_core_points") or [])[:800]),
        ("方法模块", "；".join(f"{m.get('module_name', '')}:{m.get('analysis', '')[:120]}"
                           for m in (paper.get("method_modules") or []))[:900]),
    ]
    return "\n".join(f"{k}：{v}" for k, v in fields if v)


def _llm_json(client, model: str, system: str, user: str) -> Optional[Dict[str, Any]]:
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        text = resp.choices[0].message.content or "{}"
        return json.loads(text)
    except Exception:
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                temperature=0.1,
            )
            text = resp.choices[0].message.content or "{}"
            m = re.search(r"\{.*\}", text, re.S)
            return json.loads(m.group(0)) if m else None
        except Exception:
            return None


def _offline_plan(paper: Dict[str, Any]) -> Dict[str, Any]:
    mods = [m.get("module_name", "") for m in (paper.get("method_modules") or []) if m.get("module_name")]
    core = paper.get("core_idea") or paper.get("title") or "论文核心算法"
    steps = [
        {"id": "S1", "name": "数据与输入契约", "input": "原始输入张量", "output": "标准化张量",
         "tensor": "[B, ...]", "risk": "维度顺序与论文不一致"},
        {"id": "S2", "name": f"实现核心模块：{core[:40]}", "input": "S1 输出",
         "output": "核心表征", "tensor": "[B, D]", "risk": "论文未给通道数/隐维度"},
    ]
    for i, m in enumerate(mods[:4], start=3):
        steps.append({"id": f"S{i}", "name": f"模块 {m}", "input": "上一阶段输出",
                      "output": f"{m} 输出", "tensor": "[B, D]", "risk": "是否存在工程拼接"})
    steps.append({"id": f"S{len(steps) + 1}", "name": "损失与训练循环", "input": "前向输出 + 标签",
                  "output": "loss / 指标", "tensor": "scalar", "risk": "超参与论文不一致"})
    return {
        "steps": steps,
        "unknowns": ["论文未公开的超参", "预处理细节", "数据集划分"],
        "stop_conditions": ["shape 断言全部通过后才生成训练循环"],
        "degraded": True,
    }


def _offline_interfaces(paper: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "interfaces": [
            {"name": "build_model", "signature": "build_model(cfg: dict) -> nn.Module",
             "shapes": "输入 [B, C, H, W]；输出 [B, num_classes]", "notes": "先跑通 shape，再谈精度"},
            {"name": "forward_step", "signature": "forward_step(batch) -> dict",
             "shapes": "返回 {'logits': [B, K], 'loss': scalar}", "notes": "便于单测"},
        ],
        "deps": ["torch", "numpy", "pytest"],
        "test_targets": ["张量维度", "前向传播", "损失可下降"],
        "degraded": True,
    }


def _offline_files(paper: Dict[str, Any]) -> Dict[str, Any]:
    title = (paper.get("title") or "paper").replace('"', "")[:60]
    model_py = f'''"""复现骨架：{title}

由 ArxivDigest-Pro 多智能体流水线生成（离线模板版）。
只包含「核心模块 + shape 断言」，训练循环请确认维度后再补。
"""
import torch
import torch.nn as nn


class CoreModule(nn.Module):
    """TODO: 按论文公式替换 forward 内的实现。"""

    def __init__(self, in_dim: int = 128, hidden: int = 256):
        super().__init__()
        self.proj = nn.Linear(in_dim, hidden)
        self.act = nn.GELU()
        self.out = nn.Linear(hidden, in_dim)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        assert x.dim() >= 2, f"输入至少 2 维，实际 {{tuple(x.shape)}}"
        h = self.act(self.proj(x))
        y = self.out(h)
        assert y.shape == x.shape, f"残差形状不一致：{{tuple(y.shape)}} vs {{tuple(x.shape)}}"
        return y + x


def build_model(cfg: dict) -> nn.Module:
    return CoreModule(int(cfg.get("in_dim", 128)), int(cfg.get("hidden", 256)))


def forward_step(batch: dict, model: nn.Module) -> dict:
    x = batch["x"]
    logits = model(x)
    loss = logits.float().pow(2).mean()  # 占位损失，替换为论文损失
    return {{"logits": logits, "loss": loss}}
'''
    test_py = '''import torch

from model import build_model, forward_step


def test_shape_and_forward():
    model = build_model({"in_dim": 32, "hidden": 64})
    x = torch.randn(4, 32)
    out = model(x)
    assert out.shape == x.shape, out.shape


def test_forward_step_loss():
    model = build_model({"in_dim": 16, "hidden": 32})
    batch = {"x": torch.randn(2, 16)}
    res = forward_step(batch, model)
    assert "loss" in res and torch.isfinite(res["loss"])
'''
    return {
        "files": [
            {"path": "model.py", "purpose": "核心模块与前向（含 shape 断言）", "code": model_py},
            {"path": "README.md", "purpose": "复现说明", "code":
                f"# {title}\n\n本目录由多智能体流水线生成。\n\n1. `pip install torch pytest`\n2. `pytest -q` 先跑通 shape 与前向\n3. 用论文公式替换 `CoreModule.forward`，再补训练循环\n"},
        ],
        "tests": [{"path": "tests/test_model.py", "code": test_py}],
        "degraded": True,
    }


def build_scaffold(paper: Dict[str, Any], llm_client=None, model: str = "gpt-4o") -> Dict[str, Any]:
    """三阶段智能体流水线：规划 → 接口分析 → 生成（含单元测试）。"""
    brief = _paper_brief(paper)
    stages: List[Dict[str, Any]] = []

    plan = None
    interfaces = None
    generated = None
    if llm_client is not None and brief:
        plan = _llm_json(llm_client, model, _PLAN_SYS, brief)
        stages.append({"agent": "Planner", "ok": bool(plan)})
        if plan:
            interfaces = _llm_json(llm_client, model, _ANALYZE_SYS,
                                   brief + "\n\n规划结果：" + json.dumps(plan, ensure_ascii=False)[:2000])
            stages.append({"agent": "Analyzer", "ok": bool(interfaces)})
        if interfaces:
            generated = _llm_json(llm_client, model, _GEN_SYS,
                                  brief + "\n\n规划：" + json.dumps(plan, ensure_ascii=False)[:1500] +
                                  "\n\n接口：" + json.dumps(interfaces, ensure_ascii=False)[:1500] +
                                  "\n\n要求：只生成核心模块，必须带 shape 断言和 pytest 测试。")
            stages.append({"agent": "Generator", "ok": bool(generated)})

    degraded = False
    if not plan:
        plan = _offline_plan(paper)
        degraded = True
    if not interfaces:
        interfaces = _offline_interfaces(paper)
        degraded = True
    if not generated:
        generated = _offline_files(paper)
        degraded = True

    files = []
    for f in (generated.get("files") or []):
        if isinstance(f, dict) and f.get("path") and f.get("code"):
            files.append({"path": str(f["path"])[:200], "purpose": str(f.get("purpose", ""))[:200],
                          "code": str(f["code"])})
    tests = []
    for t in (generated.get("tests") or []):
        if isinstance(t, dict) and t.get("path") and t.get("code"):
            tests.append({"path": str(t["path"])[:200], "code": str(t["code"])})
    if not any(f["path"].startswith("tests/") for f in files) and tests:
        files.extend({"path": t["path"], "purpose": "单元测试", "code": t["code"]} for t in tests)

    return {
        "paper_id": paper.get("paper_id", ""),
        "title": paper.get("title") or paper.get("title_zh") or "",
        "plan": plan,
        "interfaces": interfaces,
        "files": files,
        "tests": tests,
        "stages": stages,
        "degraded": degraded,
        "degraded_reason": "" if not degraded else "未配置可用大模型，已使用确定性骨架（含 shape 断言与 pytest）",
        "policy": {
            "shape_first": True,
            "no_one_shot_repo": True,
            "human_in_the_loop": True,
            "note": "先跑通核心模块的 shape 与前向单测，确认无误后再补训练循环与超参。",
        },
    }


def write_scaffold_zip(scaffold: Dict[str, Any], out_dir: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_\-]", "_", scaffold.get("paper_id") or "scaffold")[:40]
    path = os.path.join(out_dir, f"repro_{safe}.zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("PLAN.json", json.dumps({
            "plan": scaffold.get("plan"), "interfaces": scaffold.get("interfaces"),
            "policy": scaffold.get("policy"),
        }, ensure_ascii=False, indent=2))
        for f in scaffold.get("files", []):
            z.writestr(f["path"], f["code"])
        for t in scaffold.get("tests", []):
            if not any(f["path"] == t["path"] for f in scaffold.get("files", [])):
                z.writestr(t["path"], t["code"])
    return path
