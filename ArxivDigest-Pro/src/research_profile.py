"""个人研究画像 + 「养算法」推荐引擎 + 基于向量嵌入的学术演进地图。

推荐引擎刻意做成抖音式在线学习：
* 每个「推荐流」= 一个独立课题库（Semantic Scholar Library 的隔离思路），
  权重、喜欢/不喜欢、已读记录互不污染；
* 点赞把该论文的词权重推高，点踩压低，浏览做轻度衰减（曝光疲劳）；
* 分数解释会返回「为什么推它」，方便你判断算法有没有学歪。
"""
import datetime
import json
import math
import os
import re
import threading
import time
import uuid
from typing import Any, Dict, Iterable, List, Optional, Tuple

import disciplines

_STOP = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have", "has", "had",
    "not", "but", "can", "may", "our", "their", "its", "you", "your", "they", "them", "these", "those",
    "such", "than", "then", "when", "where", "which", "while", "into", "over", "under", "between",
    "using", "used", "use", "based", "via", "also", "more", "most", "much", "many", "some", "any",
    "all", "each", "both", "other", "new", "novel", "paper", "approach", "method", "results", "show",
    "shows", "propose", "proposed", "however", "therefore", "thus", "we", "it", "is", "of", "to", "in",
    "on", "by", "as", "at", "an", "be", "or", "we", "study", "analysis", "data", "model", "models",
    "研究", "方法", "模型", "论文", "本文", "提出", "结果", "分析", "问题", "我们", "一种", "基于",
}

_ZH_EN = {
    "扩散模型": "diffusion model", "大模型": "large language model", "大语言模型": "large language model",
    "强化学习": "reinforcement learning", "多模态": "multimodal", "具身智能": "embodied ai",
    "机器人": "robot", "抓取": "grasping", "策略": "policy", "在线": "online", "离线": "offline",
    "世界模型": "world model", "视频生成": "video generation", "图像生成": "image generation",
    "三维重建": "3d reconstruction", "点云": "point cloud", "图神经网络": "graph neural network",
    "知识图谱": "knowledge graph", "推荐系统": "recommender system", "联邦学习": "federated learning",
    "隐私": "privacy", "对抗": "adversarial", "鲁棒": "robustness", "可解释": "interpretability",
    "小样本": "few-shot", "零样本": "zero-shot", "自监督": "self-supervised", "对比学习": "contrastive learning",
    "蒸馏": "distillation", "量化": "quantization", "推理": "reasoning", "智能体": "agent",
    "多智能体": "multi-agent", "检索增强": "retrieval augmented", "长上下文": "long context",
    "注意力": "attention", "架构": "architecture", "训练": "training", "优化": "optimization",
    "证明": "proof", "定理": "theorem", "拓扑": "topology", "代数": "algebra", "几何": "geometry",
    "偏微分方程": "partial differential equation", "随机": "stochastic", "统计": "statistics",
    "因果": "causal", "临床": "clinical", "诊断": "diagnosis", "药物": "drug", "蛋白质": "protein",
    "基因": "gene", "单细胞": "single-cell", "材料": "materials", "电池": "battery", "催化": "catalysis",
    "量子": "quantum", "光学": "optics", "天文": "astronomy", "气候": "climate", "遥感": "remote sensing",
    "经济": "economics", "金融": "finance", "计量": "econometrics", "管理": "management",
    "教育": "education", "传播": "communication", "法律": "law", "设计": "design", "艺术": "art",
}

_ACTION_WEIGHT = {"like": 1.0, "dislike": -1.35, "skip": -0.18, "read": 0.25, "save": 0.8}


def _now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def tokens(text: str) -> List[str]:
    """英文词 + 中文词映射 + 中文二元组，足够做轻量语义相似度。"""
    raw = str(text or "")
    out: List[str] = []
    lowered = raw.lower()
    for zh, en in _ZH_EN.items():
        if zh in raw:
            out.extend(en.split())
    for w in re.findall(r"[a-z][a-z0-9\-]{2,}", lowered):
        if w not in _STOP:
            out.append(w)
    cjk = re.findall(r"[\u4e00-\u9fff]+", raw)
    for chunk in cjk:
        for i in range(len(chunk) - 1):
            bg = chunk[i:i + 2]
            if bg not in _STOP:
                out.append(bg)
    seen = set()
    uniq: List[str] = []
    for t in out:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    return uniq[:160]


def paper_tokens(paper: Dict[str, Any]) -> List[str]:
    parts = [
        paper.get("title", ""), paper.get("title_zh", ""),
        paper.get("abstract", ""), paper.get("summary", ""), paper.get("abstract_zh", ""),
        " ".join(paper.get("subjects", []) if isinstance(paper.get("subjects"), list) else [str(paper.get("subjects", ""))]),
    ]
    return tokens(" ".join(str(p) for p in parts if p))


class _JSONStore:
    def __init__(self, path: str, default: Dict[str, Any]) -> None:
        self.path = path
        self._lock = threading.Lock()
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        if not os.path.exists(path):
            self._write(default)

    def _read(self) -> Dict[str, Any]:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _write(self, data: Dict[str, Any]) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def read(self) -> Dict[str, Any]:
        with self._lock:
            return self._read()

    def update(self, fn) -> Dict[str, Any]:
        with self._lock:
            data = self._read()
            fn(data)
            self._write(data)
            return data


class ResearchProfile:
    """用户选择的专业 + 自然语言描述的具体方向。"""

    def __init__(self, data_dir: str) -> None:
        self.store = _JSONStore(os.path.join(data_dir, "research_profile.json"), {
            "fields": [], "majors": [], "subfields": [], "nl": "", "keywords": [], "updated_at": "",
        })

    def get(self) -> Dict[str, Any]:
        data = self.store.read()
        data.setdefault("fields", [])
        data.setdefault("majors", [])
        data.setdefault("subfields", [])
        data.setdefault("nl", "")
        if not data.get("keywords"):
            data["keywords"] = self._derive_keywords(data)
        return data

    def _derive_keywords(self, data: Dict[str, Any]) -> List[str]:
        base = disciplines.seed_keywords(data.get("fields", []), data.get("subfields", []))
        extra = [t for t in tokens(data.get("nl", "")) if len(t) > 2 and not t.isdigit()]
        merged = list(dict.fromkeys(base + extra))
        return merged[:60]

    def save(self, fields=None, majors=None, subfields=None, nl: Optional[str] = None) -> Dict[str, Any]:
        def _apply(data: Dict[str, Any]) -> None:
            if fields is not None:
                data["fields"] = [str(x) for x in fields]
            if majors is not None:
                data["majors"] = [str(x) for x in majors]
            if subfields is not None:
                data["subfields"] = [str(x) for x in subfields]
            if nl is not None:
                data["nl"] = str(nl)
            data["keywords"] = self._derive_keywords(data)
            data["updated_at"] = _now()

        data = self.store.update(_apply)
        return data

    def arxiv_categories(self, limit: int = 40) -> List[str]:
        p = self.get()
        return disciplines.arxiv_categories(p.get("fields", []), p.get("majors", []), limit=limit)

    def summary(self) -> str:
        p = self.get()
        bits = []
        if p.get("fields"):
            bits.append("门类：" + "、".join(p["fields"]))
        if p.get("majors"):
            bits.append("一级学科：" + "、".join(p["majors"][:8]))
        if p.get("subfields"):
            bits.append("方向：" + "、".join(p["subfields"][:10]))
        if p.get("nl"):
            bits.append("自然语言：" + p["nl"][:220])
        return " ｜ ".join(bits)


class RecEngine:
    """多推荐流（按课题隔离）+ 在线权重学习。"""

    def __init__(self, data_dir: str) -> None:
        self.streams_store = _JSONStore(os.path.join(data_dir, "rec_streams.json"), {"streams": [], "active": ""})
        self.state_store = _JSONStore(os.path.join(data_dir, "rec_state.json"), {"streams": {}})

    # ---------------- streams ----------------
    def list_streams(self) -> Dict[str, Any]:
        data = self.streams_store.read()
        streams = data.get("streams") or []
        states = (self.state_store.read().get("streams") or {})
        enriched = []
        for s in streams:
            st = states.get(s["id"], {})
            enriched.append(dict(s, liked=len(st.get("liked", [])), disliked=len(st.get("disliked", [])),
                                 seen=len(st.get("seen", []))))
        if not streams:
            return {"streams": [], "active": ""}
        active = data.get("active") or streams[0]["id"]
        return {"streams": enriched, "active": active}

    def ensure_default(self, profile: ResearchProfile) -> Dict[str, Any]:
        info = self.list_streams()
        if info["streams"]:
            return info
        p = profile.get()
        name = (p.get("majors") or p.get("fields") or ["我的第一个推荐流"])[0]
        self.create_stream(name=f"{name} · 主推荐流", nl=p.get("nl", ""),
                           fields=p.get("fields", []), majors=p.get("majors", []),
                           subfields=p.get("subfields", []), make_active=True)
        return self.list_streams()

    def create_stream(self, name: str, nl: str = "", fields=None, majors=None, subfields=None,
                      make_active: bool = False) -> Dict[str, Any]:
        sid = "s" + uuid.uuid4().hex[:8]
        stream = {
            "id": sid,
            "name": (name or "新推荐流").strip()[:60],
            "nl": nl or "",
            "fields": list(fields or []),
            "majors": list(majors or []),
            "subfields": list(subfields or []),
            "seed": tokens(nl or " ".join(list(majors or []) + list(subfields or [])))[:40],
            "created_at": _now(),
        }

        def _apply(data: Dict[str, Any]) -> None:
            data.setdefault("streams", []).append(stream)
            if make_active or not data.get("active"):
                data["active"] = sid

        self.streams_store.update(_apply)
        self.state_store.update(lambda d: d.setdefault("streams", {}).setdefault(sid, {
            "weights": {}, "liked": [], "disliked": [], "seen": [], "counts": {"like": 0, "dislike": 0, "skip": 0},
        }))
        return stream

    def delete_stream(self, sid: str) -> bool:
        def _apply(data: Dict[str, Any]) -> None:
            data["streams"] = [s for s in data.get("streams", []) if s.get("id") != sid]
            if data.get("active") == sid:
                data["active"] = (data["streams"][0]["id"] if data["streams"] else "")

        self.streams_store.update(_apply)
        self.state_store.update(lambda d: d.get("streams", {}).pop(sid, None))
        return True

    def set_active(self, sid: str) -> bool:
        def _apply(data: Dict[str, Any]) -> None:
            if any(s.get("id") == sid for s in data.get("streams", [])):
                data["active"] = sid

        self.streams_store.update(_apply)
        return True

    def get_stream(self, sid: str = "") -> Dict[str, Any]:
        data = self.streams_store.read()
        streams = data.get("streams") or []
        if not streams:
            return {}
        if not sid:
            sid = data.get("active") or streams[0]["id"]
        return next((s for s in streams if s.get("id") == sid), streams[0])

    # ---------------- learning ----------------
    def _state(self, sid: str) -> Dict[str, Any]:
        states = self.state_store.read().get("streams") or {}
        return states.get(sid) or {"weights": {}, "liked": [], "disliked": [], "seen": [],
                                   "counts": {"like": 0, "dislike": 0, "skip": 0}}

    def _bump(self, weights: Dict[str, float], toks: Iterable[str], delta: float) -> None:
        for t in toks:
            weights[t] = max(-6.0, min(12.0, float(weights.get(t, 0.0)) + delta))
        if len(weights) > 4000:
            keep = sorted(weights.items(), key=lambda kv: abs(kv[1]), reverse=True)[:2500]
            weights.clear()
            weights.update(dict(keep))

    def feedback(self, stream_id: str, paper_id: str, action: str,
                 paper: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        stream = self.get_stream(stream_id)
        if not stream:
            raise ValueError("推荐流不存在，请先创建推荐流")
        sid = stream["id"]
        action = (action or "like").lower()
        if action not in _ACTION_WEIGHT:
            action = "like"
        toks = paper_tokens(paper or {})
        delta = _ACTION_WEIGHT[action]

        def _apply(data: Dict[str, Any]) -> None:
            st = data.setdefault("streams", {}).setdefault(sid, {
                "weights": {}, "liked": [], "disliked": [], "seen": [],
                "counts": {"like": 0, "dislike": 0, "skip": 0},
            })
            weights = st.setdefault("weights", {})
            if action == "like":
                self._bump(weights, toks, delta)
                if paper_id and paper_id not in st["liked"]:
                    st["liked"].append(paper_id)
                st["disliked"] = [x for x in st.get("disliked", []) if x != paper_id]
                st.setdefault("counts", {})["like"] = int(st.get("counts", {}).get("like", 0)) + 1
            elif action == "dislike":
                self._bump(weights, toks, delta)
                if paper_id and paper_id not in st["disliked"]:
                    st["disliked"].append(paper_id)
                st["liked"] = [x for x in st.get("liked", []) if x != paper_id]
                st.setdefault("counts", {})["dislike"] = int(st.get("counts", {}).get("dislike", 0)) + 1
            elif action == "skip":
                self._bump(weights, toks, delta)
                st.setdefault("counts", {})["skip"] = int(st.get("counts", {}).get("skip", 0)) + 1
            else:  # read / save
                self._bump(weights, toks, delta)
            if paper_id and paper_id not in st["seen"]:
                st["seen"].append(paper_id)
            st["seen"] = st["seen"][-2000:]

        self.state_store.update(_apply)
        st = self._state(sid)
        return {"stream_id": sid, "action": action, "liked": len(st.get("liked", [])),
                "disliked": len(st.get("disliked", [])), "seen": len(st.get("seen", [])),
                "learned_terms": len(st.get("weights", {}))}

    # ---------------- scoring ----------------
    def score(self, paper: Dict[str, Any], stream: Dict[str, Any], state: Dict[str, Any],
              profile: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        toks = paper_tokens(paper)
        weights = state.get("weights") or {}
        reasons: List[Tuple[str, float]] = []
        base = 0.0
        for t in toks:
            w = float(weights.get(t, 0.0))
            if w:
                base += w
                if abs(w) >= 1.0:
                    reasons.append((t, w))
        # 画像先验：学科关键词命中（新用户也能有像样的推荐）
        prior = 0.0
        if profile:
            pk = set(profile.get("keywords", [])) | set(stream.get("seed", []))
            hits = [t for t in toks if t in pk]
            prior += 0.55 * len(hits)
            for h in hits[:6]:
                reasons.append((h, 0.55))
        # 跨流隔离：别的流点过赞的主题不算分；本流点踩过的直接压到底
        pid = str(paper.get("paper_id") or paper.get("id") or "")
        penalty = 0.0
        if pid and pid in (state.get("disliked") or []):
            penalty -= 12.0
        seen_bonus = -1.2 if pid in (state.get("seen") or []) else 0.0
        # 新鲜度：越新越靠前
        recency = 0.0
        pub = str(paper.get("published") or paper.get("updated") or "")
        if pub[:4].isdigit():
            try:
                year = int(pub[:4])
                recency = max(0.0, min(1.6, (year - 2022) * 0.5))
            except Exception:
                recency = 0.0
        likes = float(paper.get("upvotes") or 0)
        pop = math.log1p(max(0.0, likes)) * 0.25
        total = base + prior + penalty + seen_bonus + recency + pop
        reasons.sort(key=lambda kv: abs(kv[1]), reverse=True)
        return {
            "score": round(total, 4),
            "reasons": [{"term": t, "weight": round(w, 3)} for t, w in reasons[:8]],
            "prior_hits": len([1 for t in toks if profile and t in set(profile.get("keywords", []))]),
            "seen": bool(seen_bonus),
        }

    def rank(self, papers: List[Dict[str, Any]], stream_id: str = "",
             profile: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        stream = self.get_stream(stream_id)
        if not stream:
            return papers
        state = self._state(stream["id"])
        ranked = []
        for p in papers:
            info = self.score(p, stream, state, profile)
            item = dict(p)
            item["rec"] = info
            item["rec_score"] = info["score"]
            ranked.append(item)
        ranked.sort(key=lambda x: x.get("rec_score", 0.0), reverse=True)
        return ranked

    def stats(self, stream_id: str = "") -> Dict[str, Any]:
        stream = self.get_stream(stream_id)
        if not stream:
            return {"stream": {}, "counts": {}, "top_positive": [], "top_negative": []}
        st = self._state(stream["id"])
        weights = st.get("weights") or {}
        pos = sorted([(k, v) for k, v in weights.items() if v > 0], key=lambda kv: kv[1], reverse=True)[:20]
        neg = sorted([(k, v) for k, v in weights.items() if v < 0], key=lambda kv: kv[1])[:20]
        return {
            "stream": stream,
            "counts": st.get("counts", {}),
            "liked": len(st.get("liked", [])),
            "disliked": len(st.get("disliked", [])),
            "seen": len(st.get("seen", [])),
            "top_positive": [{"term": k, "weight": round(v, 2)} for k, v in pos],
            "top_negative": [{"term": k, "weight": round(v, 2)} for k, v in neg],
        }


# ---------------------------------------------------------------- academic map
def _fallback_project(vecs: List[List[float]]) -> List[List[float]]:
    """没有 sklearn 时的确定性投影（随机投影 + 归一化）。"""
    out = []
    for v in vecs:
        x = sum(v[0::3]) if v else 0.0
        y = sum(v[1::3]) if v else 0.0
        z = sum(v[2::3]) if v else 0.0
        out.append([x, y, z])
    return out


def build_academic_map(papers: List[Dict[str, Any]], read_ids: Optional[set] = None,
                       liked_ids: Optional[set] = None, max_papers: int = 600) -> Dict[str, Any]:
    """文本向量 → 三维坐标 → 聚类着色 + 知识盲区统计（个人学术演进地图）。"""
    read_ids = read_ids or set()
    liked_ids = liked_ids or set()
    items = [p for p in papers if str(p.get("paper_id") or p.get("id") or "")][:max_papers]
    if not items:
        return {"nodes": [], "clusters": [], "gaps": [], "stats": {"papers": 0}}

    texts = []
    ids = []
    for p in items:
        ids.append(str(p.get("paper_id") or p.get("id")))
        texts.append(" ".join(str(x) for x in [
            p.get("title", ""), p.get("abstract", ""), p.get("summary", ""),
            " ".join(p.get("subjects", []) if isinstance(p.get("subjects"), list) else []),
        ]))

    coords: List[List[float]] = []
    labels: List[int] = []
    try:
        from sklearn.cluster import KMeans
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer

        vec = TfidfVectorizer(max_features=1200, stop_words="english", sublinear_tf=True)
        X = vec.fit_transform(texts)
        n_comp = min(3, max(2, X.shape[1] - 1))
        svd = TruncatedSVD(n_components=n_comp, random_state=42)
        reduced = svd.fit_transform(X)
        if n_comp < 3:
            reduced = [list(r) + [0.0] * (3 - n_comp) for r in reduced]
        coords = [list(map(float, r[:3])) for r in reduced]
        k = max(2, min(8, len(items) // 25 + 2))
        km = KMeans(n_clusters=k, random_state=42, n_init="auto")
        labels = [int(x) for x in km.fit_predict(reduced)]
    except Exception:
        # 纯 Python 兜底：按词袋投影，保证地图永远能画出来
        dim = 24
        vecs = []
        for t in texts:
            v = [0.0] * dim
            for tok in paper_tokens({"title": t}):
                v[hash(tok) % dim] += 1.0
            vecs.append(v)
        coords = _fallback_project(vecs)
        labels = [hash(i) % 5 for i in ids]

    # 归一化到 [-1, 1]
    for axis in range(3):
        vals = [c[axis] for c in coords]
        lo, hi = (min(vals), max(vals)) if vals else (0.0, 1.0)
        span = (hi - lo) or 1.0
        for c in coords:
            c[axis] = round(((c[axis] - lo) / span) * 2 - 1, 4)

    # 学科归类（按 arXiv 分类前缀）
    def field_of(p: Dict[str, Any]) -> str:
        cats = p.get("subjects") or []
        if isinstance(cats, str):
            cats = [cats]
        text = " ".join(str(c) for c in cats).lower()
        table = [
            ("cs.", "计算机 / 人工智能"), ("stat.", "统计"), ("math.", "数学"), ("eess.", "电子电气"),
            ("q-bio", "生物医学"), ("q-fin", "金融"), ("econ", "经济学"), ("astro-ph", "天文"),
            ("cond-mat", "凝聚态 / 材料"), ("quant-ph", "量子"), ("physics", "物理"), ("nlin", "非线性"),
            ("econ", "经济"),
        ]
        for key, name in table:
            if key in text:
                return name
        return "其他"

    nodes = []
    for i, p in enumerate(items):
        pid = ids[i]
        nodes.append({
            "id": pid,
            "title": str(p.get("title", ""))[:120],
            "field": field_of(p),
            "x": coords[i][0], "y": coords[i][1], "z": coords[i][2],
            "cluster": labels[i] if i < len(labels) else 0,
            "read": pid in read_ids,
            "liked": pid in liked_ids,
            "score": float(p.get("final_score") or p.get("score") or 0.0),
        })

    fields: Dict[str, Dict[str, int]] = {}
    for n in nodes:
        f = fields.setdefault(n["field"], {"total": 0, "read": 0})
        f["total"] += 1
        if n["read"] or n["liked"]:
            f["read"] += 1
    gaps = [
        {"field": f, "total": v["total"], "read": v["read"],
         "coverage": round(v["read"] / v["total"], 3)}
        for f, v in fields.items()
    ]
    gaps.sort(key=lambda x: (x["coverage"], -x["total"]))
    return {
        "nodes": nodes,
        "clusters": sorted(set(labels)),
        "gaps": gaps,
        "stats": {"papers": len(nodes), "read": sum(1 for n in nodes if n["read"]),
                  "liked": sum(1 for n in nodes if n["liked"]), "fields": len(fields)},
    }
