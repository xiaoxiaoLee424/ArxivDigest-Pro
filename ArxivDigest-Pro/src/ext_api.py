"""Universal-edition API routes: disciplines, recommendation streams, academic map,
platform directory, Paper2Code workshop, layout-preserving translation, podcast,
Feishu sync and email-code accounts.

Wired into ``web_dashboard.create_app`` right before ``return app`` so it can reuse
the dashboard's own config/state helpers through a small ``ctx`` dict.
"""

from __future__ import annotations

import html as _html
import json
import os
import re
import time
import traceback
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

import accounts as accounts_mod
import disciplines
import feishu_pusher
import paper2code
import pdf_translate
import platforms as platforms_mod
import podcast as podcast_mod
from research_profile import RecEngine, ResearchProfile, build_academic_map

try:
    import requests
except Exception:  # pragma: no cover
    requests = None


# ------------------------------------------------------------------ request models
class ProfileRequest(BaseModel):
    fields: Optional[List[str]] = None
    majors: Optional[List[str]] = None
    subfields: Optional[List[str]] = None
    nl: Optional[str] = None
    apply: bool = False


class StreamCreateRequest(BaseModel):
    name: str = ""
    nl: str = ""
    fields: Optional[List[str]] = None
    majors: Optional[List[str]] = None
    subfields: Optional[List[str]] = None


class FeedbackRequest(BaseModel):
    paper_id: str
    action: str = "like"          # like | dislike | skip | read | save
    stream_id: str = ""
    title: str = ""
    url: str = ""
    summary: str = ""
    score: float = 0.0


class RepoAnalyzeRequest(BaseModel):
    repo: str
    max_files: int = 400


class ScaffoldRequest(BaseModel):
    paper_id: str = ""
    date: str = ""
    title: str = ""
    abstract: str = ""
    repo: str = ""


class TranslateRequest(BaseModel):
    paper_id: str = ""
    url: str = ""
    mode: str = "overlay"          # overlay | bilingual | notes
    lang: str = "zh"
    max_pages: int = 20


class PodcastRequest(BaseModel):
    paper_id: str = ""
    date: str = ""
    voices: Optional[List[str]] = None
    with_audio: bool = True
    title: str = ""
    summary: str = ""


class FeishuConfigRequest(BaseModel):
    enabled: Optional[bool] = None
    webhook: Optional[str] = None
    secret: Optional[str] = None
    app_id: Optional[str] = None
    app_secret: Optional[str] = None
    bitable_app_token: Optional[str] = None
    bitable_table_id: Optional[str] = None


class FeishuPushRequest(BaseModel):
    paper_ids: Optional[List[str]] = None
    top_k: int = 5
    bitable: bool = False
    title: str = ""


class AccountCodeRequest(BaseModel):
    email: str


class AccountVerifyRequest(BaseModel):
    email: str
    code: str


class AccountUpdateRequest(BaseModel):
    name: Optional[str] = None
    avatar_emoji: Optional[str] = None
    bio: Optional[str] = None
    research: Optional[str] = None


class AvatarRequest(BaseModel):
    data_url: str = ""
    token: str = ""


def _safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.\-]", "_", str(name or ""))


def register_universal_routes(app: FastAPI, ctx: Dict[str, Any]) -> None:
    load_cfg = ctx["load_cfg"]
    data_dir = ctx["data_dir"]
    output_dir = ctx["output_dir"]
    resolve_paper = ctx["resolve_paper"]
    attach_user_data = ctx["attach_user_data"]
    mode_fn = ctx["mode"]
    categories_fn = ctx["categories"]
    sources_fn = ctx["sources"]
    notes_store = ctx["notes_store"]
    analysis_cache = ctx["analysis_cache"]
    logger = ctx.get("logger")

    profile = ResearchProfile(data_dir())
    rec = RecEngine(data_dir())
    rec.ensure_default(profile)
    feishu = feishu_pusher.FeishuPusher(data_dir())
    pod_store = podcast_mod.PodcastStore(data_dir())
    write_cfg = ctx.get("write_cfg")  # optional callable(cfg)->backup path

    translate_dir = os.path.join(data_dir(), "translations")
    repo_dir = os.path.join(output_dir(), "repro")
    os.makedirs(translate_dir, exist_ok=True)
    os.makedirs(repo_dir, exist_ok=True)

    accounts = accounts_mod.AccountStore(data_dir())

    def _warn(msg: str) -> None:
        if logger:
            logger.warning(msg)

    # ================================================================ 学科 + 画像
    @app.get("/api/disciplines")
    def api_disciplines() -> Dict[str, Any]:
        fields = []
        for f in disciplines.list_fields():
            f = dict(f)
            f["majors"] = disciplines.list_majors(f["field"])
            fields.append(f)
        total_majors = sum(int(f.get("major_count") or len(f.get("majors", {}))) for f in fields)
        total_subs = sum(int(f.get("subfield_count") or 0) for f in fields)
        return {"fields": fields, "total_fields": len(fields),
                "total_majors": total_majors, "total_subfields": total_subs}

    @app.get("/api/disciplines/majors")
    def api_disciplines_majors(field: str = "") -> Dict[str, Any]:
        return {"majors": disciplines.list_majors(field)}

    @app.get("/api/disciplines/subfields")
    def api_disciplines_subfields(major: str = "") -> Dict[str, Any]:
        return {"major": major, "subfields": disciplines.subfields(major),
                "field": disciplines.find_field(major)}

    @app.get("/api/disciplines/search")
    def api_disciplines_search(q: str = "", limit: int = 60) -> Dict[str, Any]:
        return {"items": disciplines.search(q, limit=limit)}

    @app.get("/api/profile")
    def api_profile_get() -> Dict[str, Any]:
        return {"profile": profile.get(), "summary": profile.summary(),
                "arxiv_categories": profile.arxiv_categories()}

    @app.post("/api/profile")
    def api_profile_save(req: ProfileRequest) -> Dict[str, Any]:
        data = profile.save(req.fields, req.majors, req.subfields, req.nl)
        backup = ""
        if req.apply:
            backup = _apply_profile_to_config(profile)
        return {"ok": True, "profile": data, "summary": profile.summary(),
                "arxiv_categories": profile.arxiv_categories(), "config_backup": backup}

    def _apply_profile_to_config(prof: ResearchProfile) -> str:
        cfg = load_cfg()
        cats = prof.arxiv_categories()
        if cats:
            cfg["categories"] = cats
        p = prof.get()
        nl = str(p.get("nl") or "").strip()
        subs = "、".join(p.get("subfields") or [])
        interest_bits = [x for x in (subs, nl) if x]
        if interest_bits:
            cfg["interest"] = "；".join(interest_bits)[:1200]
        cfg.setdefault("pipeline", {})
        cfg["pipeline"].setdefault("top_k", 12)
        if write_cfg is not None:
            return write_cfg(cfg)
        from prompt_configurator import save_config_with_backup
        return save_config_with_backup(cfg, os.path.join(ctx.get("cfg_dir", os.getcwd()), "config.yaml"))

    # ================================================================ 推荐流
    @app.get("/api/rec/streams")
    def api_rec_streams() -> Dict[str, Any]:
        return rec.list_streams()

    @app.post("/api/rec/streams")
    def api_rec_stream_create(req: StreamCreateRequest) -> Dict[str, Any]:
        name = (req.name or "").strip() or f"课题 {int(time.time()) % 1000}"
        stream = rec.create_stream(name, req.nl, req.fields, req.majors, req.subfields, profile)
        return {"ok": True, "stream": stream, **rec.list_streams()}

    @app.post("/api/rec/streams/{sid}/select")
    def api_rec_stream_select(sid: str) -> Dict[str, Any]:
        if not rec.set_active(sid):
            raise HTTPException(status_code=404, detail="推荐流不存在")
        return {"ok": True, **rec.list_streams()}

    @app.delete("/api/rec/streams/{sid}")
    def api_rec_stream_delete(sid: str) -> Dict[str, Any]:
        if not rec.delete_stream(sid):
            raise HTTPException(status_code=404, detail="推荐流不存在")
        return {"ok": True, **rec.list_streams()}

    @app.post("/api/rec/feedback")
    def api_rec_feedback(req: FeedbackRequest) -> Dict[str, Any]:
        if req.action not in ("like", "dislike", "skip", "read", "save"):
            raise HTTPException(status_code=400, detail="action 只能是 like/dislike/skip/read/save")
        stream = rec.get_stream(req.stream_id)
        if not stream:
            raise HTTPException(status_code=404, detail="推荐流不存在")
        ok = rec.feedback(stream["id"], req.paper_id, req.action,
                          {"title": req.title, "url": req.url, "summary": req.summary, "score": req.score})
        if not ok:
            raise HTTPException(status_code=400, detail="反馈失败")
        return {"ok": True, "stream": rec.get_stream(stream["id"]),
                "stats": rec.stats(stream["id"])}

    @app.get("/api/rec/feed")
    def api_rec_feed(stream_id: str = "", page: int = 0, page_size: int = 30,
                     q: str = "", explain: bool = True) -> Dict[str, Any]:
        from live_feed import build_feed
        try:
            feed = build_feed(
                mode=mode_fn(), categories=categories_fn(), sources=sources_fn(),
                page=page, page_size=max(1, min(page_size, 100)), query=q,
                output_dir=output_dir(), data_dir=data_dir(),
                force_refresh=False, hexagon_fetcher=ctx.get("hexagon_fetcher")(),
            )
        except Exception as err:
            raise HTTPException(status_code=502, detail=f"论文流抓取失败：{err}")
        items = feed.get("items", [])
        stream = rec.get_stream(stream_id)
        if stream:
            items = rec.rank(items, stream["id"], profile.get())
            if not explain:
                for it in items:
                    it.pop("rec", None)
        return {"items": items, "page": page, "page_size": page_size,
                "has_more": bool(feed.get("has_more")), "stream": stream,
                "stats": rec.stats(stream["id"]) if stream else {}}

    @app.get("/api/rec/stats")
    def api_rec_stats(stream_id: str = "") -> Dict[str, Any]:
        return rec.stats(stream_id)

    # ================================================================ 个人学术演进地图
    _map_cache: Dict[str, Any] = {"ts": 0.0, "data": None}

    @app.get("/api/map")
    def api_academic_map(limit: int = 400) -> Dict[str, Any]:
        from live_feed import build_feed
        now = time.time()
        if _map_cache["data"] and now - float(_map_cache["ts"]) < 120:
            return _map_cache["data"]
        papers: List[Dict[str, Any]] = []
        try:
            feed = build_feed(mode=mode_fn(), categories=categories_fn(), sources=sources_fn(),
                              page=0, page_size=min(max(limit, 40), 400), query="",
                              output_dir=output_dir(), data_dir=data_dir(),
                              force_refresh=False, hexagon_fetcher=ctx.get("hexagon_fetcher")())
            papers.extend(feed.get("items", []))
        except Exception as err:
            _warn(f"map feed failed: {err}")
        liked = notes_store.list_liked(limit=500)
        known = {str(p.get("paper_id") or p.get("id")) for p in papers}
        for e in liked:
            pid = str(e.get("paper_id") or "")
            if pid and pid not in known:
                papers.append({"paper_id": pid, "title": e.get("title", ""),
                               "summary": e.get("summary", ""), "main_page": e.get("url", "")})
                known.add(pid)
        read_ids, liked_ids = set(), set()
        try:
            records = notes_store.get_all_records()
            for pid, recd in (records or {}).items():
                if recd.get("note") or recd.get("comments") or recd.get("starred"):
                    read_ids.add(str(pid))
            for e in liked:
                liked_ids.add(str(e.get("paper_id") or ""))
        except Exception:
            pass
        try:
            result = build_academic_map(papers, read_ids, liked_ids, max_papers=min(max(limit, 40), 600))
            _map_cache.update({"ts": now, "data": result})
            return result
        except Exception as err:
            return {"nodes": [], "clusters": [], "gaps": [], "stats": {},
                    "error": f"地图生成失败：{err}"}

    # ================================================================ 平台导航
    @app.get("/api/platforms")
    def api_platforms(category: str = "") -> Dict[str, Any]:
        if category:
            return {"items": platforms_mod.search("", category, limit=200),
                    "categories": platforms_mod.CATEGORIES}
        return {"groups": platforms_mod.grouped(), "categories": platforms_mod.CATEGORIES,
                "total": len(platforms_mod.all_platforms())}

    @app.get("/api/platforms/search")
    def api_platforms_search(q: str = "", category: str = "", limit: int = 40) -> Dict[str, Any]:
        # 跨站检索：论文关键词不是平台名称，所以不按平台元数据过滤，而是给
        # 每个平台生成「该关键词」的站内检索链接（无模板时回落到 Google Scholar site:）。
        rows = platforms_mod.all_platforms()
        if category:
            rows = [r for r in rows if r.get("category") == category]
        items = []
        for it in rows[:max(1, min(limit, 200))]:
            row = dict(it)
            row["link"] = platforms_mod.search_url(row["name"], q) if q else row.get("url", "")
            items.append(row)
        return {"items": items, "query": q}

    @app.get("/api/platforms/link")
    def api_platforms_link(name: str = "", q: str = "") -> Dict[str, Any]:
        return {"name": name, "url": platforms_mod.search_url(name, q)}

    # ================================================================ Paper2Code 工坊
    @app.post("/api/research/analyze")
    def api_research_analyze(req: RepoAnalyzeRequest) -> Dict[str, Any]:
        if not (req.repo or "").strip():
            raise HTTPException(status_code=400, detail="请填写仓库地址")
        try:
            return paper2code.analyze_repo(req.repo, workdir=None)
        except ValueError as err:
            raise HTTPException(status_code=400, detail=str(err))
        except Exception as err:
            raise HTTPException(status_code=502, detail=f"仓库解析失败：{err}")

    @app.post("/api/research/scaffold")
    def api_research_scaffold(req: ScaffoldRequest) -> Dict[str, Any]:
        paper: Dict[str, Any] = {"title": req.title, "abstract": req.abstract, "summary": req.abstract}
        if req.paper_id:
            try:
                paper = dict(resolve_paper(req.paper_id, req.date))
            except HTTPException:
                pass
        if req.repo:
            paper["repo"] = req.repo
        if not (paper.get("title") or paper.get("abstract")):
            raise HTTPException(status_code=400, detail="请至少提供论文 ID 或标题/摘要")
        cfg = load_cfg()
        llm = None
        try:
            from llm_client import LLMClient
            llm = LLMClient()
        except Exception as err:
            _warn(f"scaffold llm unavailable: {err}")
        try:
            scaffold = paper2code.build_scaffold(paper, llm, cfg.get("llm", {}).get("stage2_model", "gpt-4o"))
        except Exception as err:
            raise HTTPException(status_code=500, detail=f"复现脚手架生成失败：{err}")
        store_id = re.sub(r"[^A-Za-z0-9_\-]", "_", str(paper.get("paper_id") or "scaffold"))[:60]
        try:
            path = paper2code.write_scaffold_zip(scaffold, repo_dir)
            scaffold["download"] = f"/api/research/scaffold/{_safe_name(os.path.basename(path))}"
        except Exception as err:
            _warn(f"scaffold zip failed: {err}")
        scaffold.pop("zip", None)
        return scaffold

    @app.get("/api/research/scaffold/{filename}")
    def api_research_scaffold_download(filename: str) -> FileResponse:
        name = _safe_name(filename)
        path = os.path.join(repo_dir, name)
        if not os.path.isfile(path):
            raise HTTPException(status_code=404, detail="脚手架文件不存在")
        return FileResponse(path, media_type="application/zip", filename=name)

    # ================================================================ 保排版翻译
    def _download_pdf(url: str, dest: str) -> str:
        if requests is None:
            raise RuntimeError("requests 未安装")
        resp = requests.get(url, timeout=90, headers={"User-Agent": "ArxivDigest-Pro/4.3 (+translation)"})
        if resp.status_code != 200 or not resp.content.startswith(b"%PDF"):
            raise RuntimeError(f"下载 PDF 失败（HTTP {resp.status_code}）")
        with open(dest, "wb") as f:
            f.write(resp.content)
        return dest

    @app.post("/api/translate/pdf")
    def api_translate_pdf(req: TranslateRequest) -> Dict[str, Any]:
        pdf_url = (req.url or "").strip()
        pid = ""
        paper = {}
        if req.paper_id:
            try:
                paper = dict(resolve_paper(req.paper_id, req.date if hasattr(req, "date") else ""))
            except HTTPException as err:
                if not pdf_url:
                    raise err
            pid = str(paper.get("paper_id") or req.paper_id)
            pdf_url = pdf_url or str(paper.get("pdf") or paper.get("pdf_url") or "")
        if not pdf_url:
            raise HTTPException(status_code=400, detail="请提供论文 ID 或 PDF 链接")
        base = _safe_name(pid or os.path.basename(pdf_url.split("?")[0]).replace(".pdf", ""))[:60] or "paper"
        src_pdf = os.path.join(translate_dir, f"src_{base}.pdf")
        if not (os.path.isfile(src_pdf) and os.path.getsize(src_pdf) > 2048):
            try:
                _download_pdf(pdf_url, src_pdf)
            except Exception as err:
                raise HTTPException(status_code=502, detail=f"下载 PDF 失败：{err}")
        out_name = f"{base}_{req.mode}_{req.lang}.pdf"
        out_pdf = os.path.join(translate_dir, out_name)
        llm = None
        try:
            from llm_client import LLMClient
            llm = LLMClient()
        except Exception as err:
            _warn(f"translate llm unavailable: {err}")
        cfg = load_cfg()
        stats = pdf_translate.translate_pdf(
            src_pdf, out_pdf, lang=req.lang, mode=req.mode, llm=llm,
            model=cfg.get("llm", {}).get("stage1_model", "gpt-4o-mini"),
            max_pages=max(1, min(req.max_pages, 60)),
            cache_path=os.path.join(translate_dir, "cache.json"),
        )
        if not stats.get("ok"):
            raise HTTPException(status_code=500, detail=stats.get("error", "翻译失败"))
        stats["download_url"] = f"/api/translate/files/{out_name}?download=1"
        stats["view_url"] = f"/api/translate/files/{out_name}"
        stats["source_url"] = pdf_url
        if not stats.get("ar5iv"):
            stats["ar5iv"] = pdf_translate.ar5iv_url(pid or pdf_url)
        return stats

    @app.get("/api/translate/files/{filename}")
    def api_translate_file(filename: str, download: int = 0) -> FileResponse:
        name = _safe_name(filename)
        path = os.path.join(translate_dir, name)
        if not os.path.isfile(path):
            raise HTTPException(status_code=404, detail="译文不存在")
        return FileResponse(path, media_type="application/pdf", filename=name if download else None)

    @app.get("/api/translate/ar5iv")
    def api_translate_ar5iv(paper_id: str = "", url: str = "") -> Dict[str, Any]:
        target = url
        if not target and paper_id:
            try:
                p = resolve_paper(paper_id)
                target = str(p.get("main_page") or p.get("pdf") or paper_id)
            except HTTPException:
                target = paper_id
        return {"ar5iv": pdf_translate.ar5iv_url(target),
                "hint": "ar5iv 是 arXiv 的 HTML 镜像，配合「沉浸式翻译」浏览器插件可整页双语，无需下载 PDF。"}

    # ================================================================ 论文播客
    @app.get("/api/podcast/list")
    def api_podcast_list() -> Dict[str, Any]:
        items = pod_store.list()
        for it in items:
            it["audio_url"] = f"/api/podcast/audio/{it['id']}" if it.get("audio_ok") else ""
        return {"items": items, "count": len(items),
                "edge_tts": podcast_mod.edge_tts is not None}

    @app.get("/api/podcast/{pod_id}")
    def api_podcast_get(pod_id: str) -> Dict[str, Any]:
        it = pod_store.get(pod_id)
        if not it:
            raise HTTPException(status_code=404, detail="播客不存在")
        it = dict(it)
        it["audio_url"] = f"/api/podcast/audio/{it['id']}" if it.get("audio_ok") else ""
        return it

    @app.post("/api/podcast/generate")
    def api_podcast_generate(req: PodcastRequest) -> Dict[str, Any]:
        paper: Dict[str, Any] = {"title": req.title, "summary": req.summary}
        if req.paper_id:
            try:
                paper = dict(resolve_paper(req.paper_id, req.date))
            except HTTPException:
                if not req.title:
                    raise
        if not (paper.get("title") or paper.get("summary")):
            raise HTTPException(status_code=400, detail="请提供论文 ID 或标题/摘要")
        cfg = load_cfg()
        llm = None
        try:
            from llm_client import LLMClient
            llm = LLMClient()
        except Exception as err:
            _warn(f"podcast llm unavailable: {err}")
        script = podcast_mod.build_script(paper, llm, cfg.get("llm", {}).get("stage2_model", "gpt-4o"))
        voices = req.voices or ["female", "male"]
        audio: Optional[Dict[str, Any]] = None
        if req.with_audio:
            audio = podcast_mod.synthesize(script["segments"], pod_store.audio_dir,
                                           voice_a=voices[0], voice_b=voices[1] if len(voices) > 1 else voices[0])
        entry = pod_store.make_entry(paper, script, audio, {"voices": voices, "title": req.title})
        pod_store.upsert(entry)
        entry = dict(entry)
        entry["audio_url"] = f"/api/podcast/audio/{entry['id']}" if entry.get("audio_ok") else ""
        return entry

    @app.delete("/api/podcast/{pod_id}")
    def api_podcast_delete(pod_id: str) -> Dict[str, Any]:
        if not pod_store.remove(pod_id):
            raise HTTPException(status_code=404, detail="播客不存在")
        return {"ok": True}

    @app.get("/api/podcast/audio/{pod_id}")
    def api_podcast_audio(pod_id: str) -> FileResponse:
        it = pod_store.get(pod_id)
        if not it or not it.get("audio") or not os.path.isfile(it["audio"]):
            raise HTTPException(status_code=404, detail="音频不存在")
        return FileResponse(it["audio"], media_type="audio/mpeg")

    # ================================================================ 飞书同步
    @app.get("/api/feishu/status")
    def api_feishu_status() -> Dict[str, Any]:
        return feishu.status()

    @app.post("/api/feishu/config")
    def api_feishu_config(req: FeishuConfigRequest) -> Dict[str, Any]:
        cfg = feishu.cfg.save({k: v for k, v in req.model_dump().items() if v is not None})
        return {"ok": True, "status": feishu.status(), "enabled": cfg.get("enabled")}

    @app.post("/api/feishu/test")
    def api_feishu_test() -> Dict[str, Any]:
        try:
            result = feishu.push_text("ArxivDigest-Pro 飞书通道测试 ✅\n如果你看到这条消息，说明 Webhook 已接通。")
        except Exception as err:
            raise HTTPException(status_code=400, detail=str(err))
        return result

    @app.post("/api/feishu/push")
    def api_feishu_push(req: FeishuPushRequest) -> Dict[str, Any]:
        papers: List[Dict[str, Any]] = []
        if req.paper_ids:
            for pid in req.paper_ids:
                try:
                    papers.append(dict(resolve_paper(pid)))
                except HTTPException:
                    continue
        if not papers:
            from live_feed import build_feed
            try:
                feed = build_feed(mode=mode_fn(), categories=categories_fn(), sources=sources_fn(),
                                  page=0, page_size=max(1, min(req.top_k, 20)), query="",
                                  output_dir=output_dir(), data_dir=data_dir(),
                                  force_refresh=False, hexagon_fetcher=ctx.get("hexagon_fetcher")())
                papers = feed.get("items", [])
            except Exception as err:
                raise HTTPException(status_code=502, detail=f"论文流抓取失败：{err}")
        if not papers:
            raise HTTPException(status_code=400, detail="没有可推送的论文")
        title = req.title or "📚 今日论文精选"
        try:
            card = feishu.push_card(papers, title)
        except Exception as err:
            raise HTTPException(status_code=400, detail=str(err))
        out: Dict[str, Any] = {"card": card}
        if req.bitable:
            try:
                out["bitable"] = feishu.push_bitable(papers)
            except Exception as err:
                out["bitable"] = {"ok": False, "error": str(err)}
        return out

    # ================================================================ 邮箱验证码账号
    def _uid_from_request(request: Request) -> str:
        token = request.headers.get("x-adp-token", "")
        auth = request.headers.get("authorization", "")
        if not token and auth.lower().startswith("bearer "):
            token = auth[7:].strip()
        return accounts.parse_token(token) if token else ""

    def _user_payload(email: str) -> Dict[str, Any]:
        return accounts.public(email)

    @app.post("/api/account/request-code")
    def api_account_request_code(req: AccountCodeRequest) -> Dict[str, Any]:
        try:
            issued = accounts.issue_code(req.email)
        except ValueError as err:
            raise HTTPException(status_code=400, detail=str(err))
        email, code = issued["email"], issued["code"]
        delivered, channels, errors = False, [], []
        subject = "📬 ArxivDigest-Pro 登录验证码"
        body = (
            f"<div style='font-family:-apple-system,Segoe UI,sans-serif;padding:24px'>"
            f"<h2 style='margin:0 0 8px'>ArxivDigest-Pro 登录验证码</h2>"
            f"<p style='color:#475569'>你正在登录 ArxivDigest-Pro。验证码 10 分钟内有效：</p>"
            f"<div style='font-size:34px;letter-spacing:10px;font-weight:700;color:#0ea5e9'>{code}</div>"
            f"<p style='color:#94a3b8;font-size:12px'>若非本人操作请忽略本邮件。</p></div>"
        )
        try:
            import gmail_pusher
            if gmail_pusher.status().get("authorized"):
                gmail_pusher.push(subject, body, to_email=email, deliver_to_inbox=True)
                delivered, channels = True, ["Gmail"]
        except Exception as err:
            errors.append(f"Gmail: {err}")
        if not delivered:
            try:
                from notifier import dispatch_notifications
                res = dispatch_notifications(subject, body, f"ArxivDigest-Pro 登录验证码：{code}",
                                             only=["SMTP"], local_outbox_dir=os.path.join(output_dir(), "outbox"))
                if res.get("sent"):
                    delivered, channels = True, res["sent"]
                else:
                    errors.extend([f"{f.get('channel')}: {f.get('error')}" for f in res.get("failed", [])])
            except Exception as err:
                errors.append(f"SMTP: {err}")
        out = {"ok": True, "email": email, "delivered": delivered, "channels": channels,
               "expires_in": issued["expires_in"]}
        if not delivered:
            # 本机离线时不让用户被锁在门外：回传验证码并明确标注未送达。
            out["code_preview"] = code
            out["hint"] = "未检测到可用的邮件通道，已直接显示验证码；配置 Gmail/SMTP 后会自动改为邮件发送。"
            out["errors"] = errors[:4]
        return out

    @app.post("/api/account/verify")
    def api_account_verify(req: AccountVerifyRequest) -> Dict[str, Any]:
        try:
            result = accounts.verify_code(req.email, req.code)
        except ValueError as err:
            raise HTTPException(status_code=400, detail=str(err))
        result["user"] = accounts.public(result["user"]["email"])
        return result

    @app.get("/api/account/me")
    def api_account_me(request: Request) -> Dict[str, Any]:
        email = _uid_from_request(request)
        if not email:
            raise HTTPException(status_code=401, detail="未登录或登录已过期")
        user = accounts.get_user(email)
        if not user:
            raise HTTPException(status_code=404, detail="账号不存在")
        return {"user": accounts.public(email)}

    @app.post("/api/account/update")
    def api_account_update(req: AccountUpdateRequest, request: Request) -> Dict[str, Any]:
        email = _uid_from_request(request)
        if not email:
            raise HTTPException(status_code=401, detail="未登录或登录已过期")
        try:
            user = accounts.update_user(email, name=req.name, avatar_emoji=req.avatar_emoji,
                                        bio=req.bio, disciplines_data=req.research)
        except ValueError as err:
            raise HTTPException(status_code=400, detail=str(err))
        return {"ok": True, "user": accounts.public(email)}

    @app.post("/api/account/avatar")
    def api_account_avatar(req: AvatarRequest, request: Request) -> Dict[str, Any]:
        email = _uid_from_request(request)
        if not email and req.token:
            email = accounts.parse_token(req.token)
        if not email:
            raise HTTPException(status_code=401, detail="未登录或登录已过期")
        try:
            user = accounts.save_avatar_image(email, req.data_url)
        except ValueError as err:
            raise HTTPException(status_code=400, detail=str(err))
        return {"ok": True, "user": accounts.public(email),
                "avatar_url": f"/api/account/avatar/{user.get('id')}?v={int(time.time())}"}

    @app.get("/api/account/avatar/{uid}")
    def api_account_avatar_file(uid: str) -> FileResponse:
        path = accounts.avatar_path(_safe_name(uid))
        if not path or not os.path.isfile(path):
            raise HTTPException(status_code=404, detail="头像不存在")
        return FileResponse(path, media_type="image/png")

    @app.get("/api/account/emojis")
    def api_account_emojis() -> Dict[str, Any]:
        return {"emojis": accounts_mod.AVATAR_EMOJIS}

    @app.post("/api/account/logout")
    def api_account_logout() -> Dict[str, Any]:
        return {"ok": True}

    _warn("[universal] extra routes registered: disciplines/profile/rec/map/platforms/research/translate/podcast/feishu/account")
