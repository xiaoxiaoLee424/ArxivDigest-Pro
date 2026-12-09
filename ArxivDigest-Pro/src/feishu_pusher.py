"""飞书（Lark）同步：自定义机器人卡片推送 + 多维表格（Bitable）自动入库。

整合了几个开源项目的思路（ArXivToday-Lark 的卡片模板 / ArxivWatcher 的全文精读 /
Arxiv-Daily-LLM 的多渠道 / PaperRobot 的极简 Webhook）：

* 卡片里带「标题 + AI 中文总结 + PDF 直达 + 评审详情」的按钮，群里可直接盖楼讨论；
* 多维表格按字段写入（标题 / 日期 / 摘要 / 方向 / 评分 / 链接 / 是否已读 / 笔记），
  形成可筛选的个人文献库；
* 自定义机器人若开了「签名校验」，会自动按 timestamp + secret 生成 sign。
"""
import base64
import hashlib
import hmac
import json
import os
import threading
import time
from typing import Any, Dict, List, Optional

import requests

WEBHOOK_URL = "https://open.feishu.cn/open-apis/bot/v2/hook/"
TOKEN_URL = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
BITABLE_TMPL = "https://open.feishu.cn/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/records"

DEFAULT_FIELDS = {
    "title": "标题",
    "date": "日期",
    "summary": "摘要",
    "direction": "方向",
    "score": "评分",
    "link": "链接",
    "read": "是否已读",
    "note": "笔记",
}


class FeishuConfig:
    def __init__(self, data_dir: str) -> None:
        self.path = os.path.join(data_dir, "feishu.json")
        self._lock = threading.Lock()
        os.makedirs(data_dir, exist_ok=True)
        if not os.path.exists(self.path):
            self._write({
                "enabled": False, "webhook": "", "secret": "",
                "app_id": "", "app_secret": "",
                "bitable_app_token": "", "bitable_table_id": "",
                "fields": dict(DEFAULT_FIELDS), "last_push": "", "last_result": {},
            })

    def _write(self, data: Dict[str, Any]) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def load(self) -> Dict[str, Any]:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f) or {}
        except Exception:
            data = {}
        base = {
            "enabled": False, "webhook": "", "secret": "", "app_id": "", "app_secret": "",
            "bitable_app_token": "", "bitable_table_id": "", "fields": dict(DEFAULT_FIELDS),
            "last_push": "", "last_result": {},
        }
        base.update({k: v for k, v in data.items() if v is not None})
        if not isinstance(base.get("fields"), dict):
            base["fields"] = dict(DEFAULT_FIELDS)
        return base

    def save(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            data = self.load()
            for key in ("enabled", "webhook", "secret", "app_id", "app_secret",
                        "bitable_app_token", "bitable_table_id"):
                if key in patch and patch[key] is not None:
                    data[key] = patch[key]
            if isinstance(patch.get("fields"), dict):
                data["fields"] = dict(DEFAULT_FIELDS, **patch["fields"])
            self._write(data)
            return data

    def record_push(self, result: Dict[str, Any]) -> None:
        with self._lock:
            data = self.load()
            data["last_push"] = time.strftime("%Y-%m-%d %H:%M:%S")
            data["last_result"] = result
            self._write(data)


def _sign(secret: str, timestamp: str) -> str:
    string_to_sign = f"{timestamp}\n{secret}".encode("utf-8")
    digest = hmac.new(string_to_sign, b"", digestmod=hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


def _mask(url: str) -> str:
    if not url:
        return ""
    if len(url) <= 18:
        return url[:6] + "…"
    return url[:34] + "…" + url[-6:]


def _summary_of(paper: Dict[str, Any], limit: int = 260) -> str:
    text = (paper.get("summary") or paper.get("abstract_zh") or paper.get("abstract") or "").strip()
    text = " ".join(text.split())
    return text[:limit] + ("…" if len(text) > limit else "")


def build_card(papers: List[Dict[str, Any]], title: str = "", footer: str = "") -> Dict[str, Any]:
    """生成飞书交互式卡片（带 PDF / 详情按钮，支持群内盖楼讨论）。"""
    elements: List[Dict[str, Any]] = []
    header_title = title or f"📚 今日论文精选 · {len(papers)} 篇"
    for p in papers[:10]:
        score = p.get("final_score") or p.get("score") or 0
        heading = p.get("title_zh") or p.get("title") or p.get("paper_id", "")
        pid = str(p.get("paper_id") or "")
        md = (
            f"**{heading}**\n"
            f"<font color='grey'>{p.get('source', 'arxiv')} · {pid} · 评分 {float(score):.1f}/5.0</font>\n"
            f"{_summary_of(p)}"
        )
        elements.append({"tag": "div", "text": {"tag": "lark_md", "content": md}})
        actions = []
        if p.get("pdf"):
            actions.append({
                "tag": "button", "text": {"tag": "plain_text", "content": "📄 PDF 原文"},
                "type": "primary", "url": p["pdf"],
            })
        if p.get("main_page"):
            actions.append({
                "tag": "button", "text": {"tag": "plain_text", "content": "🔗 论文主页"},
                "type": "default", "url": p["main_page"],
            })
        if p.get("code_urls"):
            actions.append({
                "tag": "button", "text": {"tag": "plain_text", "content": "💻 代码"},
                "type": "default", "url": p["code_urls"][0],
            })
        if actions:
            elements.append({"tag": "action", "actions": actions})
        elements.append({"tag": "hr"})

    if not papers:
        elements.append({"tag": "div", "text": {"tag": "lark_md", "content": "今天没有达到及格线的论文（宁缺毋滥）。"}})
    elements.append({
        "tag": "note",
        "elements": [{"tag": "plain_text",
                      "content": footer or "ArxivDigest-Pro · 可直接在卡片下盖楼讨论，或转存到多维表格"}],
    })
    return {
        "config": {"wide_screen_mode": True, "enable_forward": True},
        "header": {"template": "blue", "title": {"tag": "plain_text", "content": header_title}},
        "elements": elements,
    }


class FeishuPusher:
    def __init__(self, data_dir: str) -> None:
        self.cfg = FeishuConfig(data_dir)

    # ---------------- webhook ----------------
    def push_card(self, papers: List[Dict[str, Any]], title: str = "", footer: str = "") -> Dict[str, Any]:
        cfg = self.cfg.load()
        url = (cfg.get("webhook") or "").strip()
        if not url:
            raise ValueError("还没有填写飞书机器人 Webhook 地址")
        if not url.startswith("http"):
            url = WEBHOOK_URL + url
        payload: Dict[str, Any] = {"msg_type": "interactive", "card": build_card(papers, title, footer)}
        secret = (cfg.get("secret") or "").strip()
        if secret:
            ts = str(int(time.time()))
            payload["timestamp"] = ts
            payload["sign"] = _sign(secret, ts)
        resp = requests.post(url, json=payload, timeout=20)
        try:
            data = resp.json()
        except Exception:
            data = {"raw": resp.text[:300]}
        ok = resp.status_code == 200 and int(data.get("code", data.get("StatusCode", 0)) or 0) == 0
        result = {"ok": ok, "status": resp.status_code, "response": data, "papers": len(papers),
                  "webhook": _mask(cfg.get("webhook", ""))}
        self.cfg.record_push(result)
        return result

    def push_text(self, text: str) -> Dict[str, Any]:
        cfg = self.cfg.load()
        url = (cfg.get("webhook") or "").strip()
        if not url:
            raise ValueError("还没有填写飞书机器人 Webhook 地址")
        if not url.startswith("http"):
            url = WEBHOOK_URL + url
        payload: Dict[str, Any] = {"msg_type": "text", "content": {"text": text[:2000]}}
        secret = (cfg.get("secret") or "").strip()
        if secret:
            ts = str(int(time.time()))
            payload["timestamp"] = ts
            payload["sign"] = _sign(secret, ts)
        resp = requests.post(url, json=payload, timeout=20)
        try:
            data = resp.json()
        except Exception:
            data = {"raw": resp.text[:300]}
        return {"ok": resp.status_code == 200, "status": resp.status_code, "response": data}

    # ---------------- bitable ----------------
    def _tenant_token(self, app_id: str, app_secret: str) -> str:
        resp = requests.post(TOKEN_URL, json={"app_id": app_id, "app_secret": app_secret}, timeout=20)
        data = resp.json()
        if int(data.get("code", -1)) != 0:
            raise ValueError(f"飞书应用鉴权失败：{data.get('msg', '')}")
        return data.get("tenant_access_token", "")

    def push_bitable(self, papers: List[Dict[str, Any]]) -> Dict[str, Any]:
        cfg = self.cfg.load()
        app_id = (cfg.get("app_id") or "").strip()
        app_secret = (cfg.get("app_secret") or "").strip()
        app_token = (cfg.get("bitable_app_token") or "").strip()
        table_id = (cfg.get("bitable_table_id") or "").strip()
        if not (app_id and app_secret and app_token and table_id):
            raise ValueError("多维表格需要 App ID / App Secret / App Token / Table ID 四项齐全")
        token = self._tenant_token(app_id, app_secret)
        names = dict(DEFAULT_FIELDS, **(cfg.get("fields") or {}))
        url = BITABLE_TMPL.format(app_token=app_token, table_id=table_id)
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        created, failed = 0, []
        for p in papers[:50]:
            fields = {
                names["title"]: (p.get("title_zh") or p.get("title") or "")[:500],
                names["date"]: (p.get("published") or time.strftime("%Y-%m-%d"))[:10],
                names["summary"]: _summary_of(p, 900),
                names["direction"]: ", ".join(p.get("subjects", []) if isinstance(p.get("subjects"), list) else [])[:200],
                names["score"]: float(p.get("final_score") or p.get("score") or 0),
                names["link"]: {"link": p.get("main_page") or p.get("pdf") or "", "text": "arXiv"},
                names["read"]: False,
                names["note"]: "",
            }
            try:
                r = requests.post(url, headers=headers, json={"fields": fields}, timeout=20)
                data = r.json()
                if int(data.get("code", -1)) == 0:
                    created += 1
                else:
                    failed.append({"paper_id": p.get("paper_id", ""), "error": data.get("msg", "")})
            except Exception as err:  # noqa: BLE001
                failed.append({"paper_id": p.get("paper_id", ""), "error": str(err)})
        result = {"ok": created > 0 and not failed, "created": created, "failed": failed[:5]}
        self.cfg.record_push({"bitable": result})
        return result

    def status(self) -> Dict[str, Any]:
        cfg = self.cfg.load()
        return {
            "enabled": bool(cfg.get("enabled")),
            "webhook": _mask(cfg.get("webhook", "")),
            "webhook_configured": bool((cfg.get("webhook") or "").strip()),
            "secret_configured": bool((cfg.get("secret") or "").strip()),
            "bitable_configured": bool(cfg.get("bitable_app_token") and cfg.get("bitable_table_id")),
            "app_configured": bool(cfg.get("app_id") and cfg.get("app_secret")),
            "fields": cfg.get("fields") or dict(DEFAULT_FIELDS),
            "last_push": cfg.get("last_push", ""),
            "last_result": cfg.get("last_result") or {},
        }
