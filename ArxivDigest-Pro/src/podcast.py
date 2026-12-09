"""Paper podcast playlist: two-host dialogue script + Edge-TTS audio.

Pipeline
  1. ``build_script(paper, llm, model)`` – LLM writes a 3–5 minute two-person
     conversation (anchor + expert) grounded *only* in the paper's own
     title/abstract/review. When no LLM is configured a deterministic
     template script is produced so the feature always returns something.
  2. ``synthesize(segments, ...)`` – each line is voiced with ``edge-tts``
     (Microsoft Edge's free neural voices, no API key), then stitched with
     ffmpeg into one MP3.
  3. ``PodcastStore`` – a ``data/podcasts.json`` playlist the UI can list,
     replay, and delete.

Everything degrades gracefully: no edge-tts, no network, or no ffmpeg still
yields a usable *script* + a clear ``error`` instead of an exception.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from typing import Any, Dict, List, Optional

try:
    import edge_tts  # type: ignore
except Exception:  # pragma: no cover
    edge_tts = None

VOICES = {
    "female": "zh-CN-XiaoxiaoNeural",
    "male": "zh-CN-YunxiNeural",
    "male2": "zh-CN-YunjianNeural",
    "en_female": "en-US-JennyNeural",
    "en_male": "en-US-GuyNeural",
}

_SYS = (
    "你是中文科研播客的资深制作人。请把给定的论文改写成一段 3–5 分钟的双人对谈脚本，"
    "风格参考「Paper Reading」播客：主持人 A（提问、串场、类比）与嘉宾 B（论文作者视角、讲方法与结论）。"
    "要求：只使用我提供的信息，不得编造实验结果或数字；口语化；每句 40–120 字；"
    "开头 15 秒内点明论文解决什么问题；中段讲清方法直觉与关键设计；结尾给出适用边界与延伸思考。"
    "输出 JSON：{\"segments\":[{\"speaker\":\"A\"|\"B\",\"text\":\"...\"}]}，共 12–18 句。"
)


def _clean(text: str, limit: int = 2400) -> str:
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    return t[:limit]


def _split_sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[。！？!?；;\n])", _clean(text, 4000))
    out = [p.strip(" \t\r\n") for p in parts if len(p.strip()) >= 8]
    return out or ([_clean(text)] if _clean(text) else [])


def build_script(paper: Dict[str, Any], llm: Any = None, model: str = "gpt-4o-mini") -> Dict[str, Any]:
    """Return ``{segments, engine, title, paper_id}``."""
    title = _clean(paper.get("title") or paper.get("title_zh") or "未命名论文", 200)
    summary = _clean(paper.get("summary") or paper.get("abstract_zh") or paper.get("abstract") or "", 2400)
    review = paper.get("review") if isinstance(paper.get("review"), dict) else {}
    extras = []
    for key in ("core_contribution", "innovation", "verdict", "method_summary"):
        val = review.get(key) if isinstance(review, dict) else None
        if isinstance(val, str) and val.strip():
            extras.append(f"{key}: {_clean(val, 500)}")
    authors = paper.get("authors") or []
    if isinstance(authors, list):
        authors = ", ".join(str(a) for a in authors[:6])
    context = f"标题：{title}\n作者：{authors}\n摘要：{summary}\n" + ("\n".join(extras) if extras else "")

    if llm is not None:
        try:
            data = llm.complete_json(
                prompt=f"论文信息如下：\n\n{context}\n\n请输出双人对谈脚本 JSON。",
                model=model,
                system_prompt=_SYS,
                temperature=0.5,
                max_tokens=2600,
            )
            segs = data.get("segments") or []
            clean: List[Dict[str, str]] = []
            for s in segs:
                if not isinstance(s, dict):
                    continue
                who = "B" if str(s.get("speaker", "A")).upper().startswith("B") else "A"
                txt = _clean(s.get("text", ""), 400)
                if txt:
                    clean.append({"speaker": who, "text": txt})
            if len(clean) >= 4:
                return {"segments": clean, "engine": "llm", "title": title,
                        "paper_id": paper.get("id") or paper.get("paper_id") or ""}
        except Exception:
            pass

    return {
        "segments": _fallback_script(title, summary, authors),
        "engine": "template",
        "title": title,
        "paper_id": paper.get("id") or paper.get("paper_id") or "",
    }


def _fallback_script(title: str, summary: str, authors: str) -> List[Dict[str, str]]:
    sents = _split_sentences(summary) or ["这篇论文的内容暂时无法自动抽取，请先打开摘要或做一次深度评审。"]
    a_tpl = [
        "欢迎收听本期论文速览。今天我们要聊的这篇工作叫《{title}》。",
        "先用一句话给听众一个直观印象：它到底想解决什么问题？",
        "听起来这个问题不小。那作者的核心方法直觉是什么？",
        "如果拆开来看，这个方法最关键的几个设计是什么？",
        "很多听众会关心，它和已有做法最大的区别在哪里？",
        "实验部分给了哪些证据，能支撑这个方法真的有效？",
        "有没有什么设置是你觉得特别值得注意的？",
        "这个方法如果要落地，最可能卡在哪里？",
        "从审稿人的角度，你会挑它哪些毛病？",
        "如果让你用一句话总结这篇论文的贡献，你会怎么说？",
        "最后，它最适合被谁用起来？边界又在哪里？",
    ]
    # 摘要句子不够时，用诚实的过渡句补足对话时长，绝不编造实验结果。
    bridges = [
        "这一点摘要里没有展开，我们先记下来，稍后打开原文的方法一节核对。",
        "摘要没有给出具体数字，所以这里不下结论，只讨论它的设计思路。",
        "这部分需要看正文的消融实验才能判断，我不想凭空替作者补充结果。",
        "作者在摘要里只给了方向性的描述，具体实现还要回到论文里确认。",
    ]
    segs: List[Dict[str, str]] = []
    idx = 0
    bi = 0
    for q in a_tpl:
        segs.append({"speaker": "A", "text": q.format(title=title)})
        if idx < len(sents):
            segs.append({"speaker": "B", "text": sents[idx]})
            idx += 1
            if idx < len(sents):
                segs.append({"speaker": "B", "text": sents[idx]})
                idx += 1
        else:
            segs.append({"speaker": "B", "text": bridges[bi % len(bridges)]})
            bi += 1
    if idx < len(sents):
        segs.append({"speaker": "B", "text": " ".join(sents[idx:idx + 3])})
    segs.append({"speaker": "A", "text": f"感谢收听。论文《{title}》的完整信息、代码和 PDF 都能在应用里一键打开，我们下期见。"})
    return segs


def _duration_of(path: str) -> float:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return 0.0
    try:
        proc = subprocess.run([ffmpeg, "-hide_banner", "-i", path], capture_output=True, text=True, timeout=25)
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.?\d*)", proc.stderr or "")
        if m:
            return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    except Exception:
        pass
    return 0.0


async def _tts_one(text: str, voice: str, path: str) -> None:
    comm = edge_tts.Communicate(text, voice, rate="+4%")
    await comm.save(path)


def synthesize(
    segments: List[Dict[str, str]],
    out_dir: str,
    voice_a: str = "female",
    voice_b: str = "male",
    bitrate: str = "64k",
) -> Dict[str, Any]:
    """Render segments to a single MP3. Returns ``{ok, audio, duration, error}``."""
    if edge_tts is None:
        return {"ok": False, "error": "edge-tts 未安装（pip install edge-tts）", "duration": 0.0}
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return {"ok": False, "error": "未检测到 ffmpeg，无法拼接音频", "duration": 0.0}
    os.makedirs(out_dir, exist_ok=True)
    job = uuid.uuid4().hex[:12]
    parts: List[str] = []
    try:
        for i, seg in enumerate(segments):
            text = _clean(seg.get("text", ""), 600)
            if not text:
                continue
            voice = VOICES.get(voice_b if seg.get("speaker") == "B" else voice_a, VOICES["female"])
            part = os.path.join(out_dir, f"_part_{job}_{i:03d}.mp3")
            asyncio.run(_tts_one(text, voice, part))
            if os.path.isfile(part) and os.path.getsize(part) > 800:
                parts.append(part)
    except Exception as exc:
        for p in parts:
            try:
                os.remove(p)
            except Exception:
                pass
        return {"ok": False, "error": f"语音合成失败：{exc}", "duration": 0.0}

    if not parts:
        return {"ok": False, "error": "没有可合成的语音片段", "duration": 0.0}

    list_file = os.path.join(out_dir, f"_concat_{job}.txt")
    audio_path = os.path.join(out_dir, f"podcast_{job}.mp3")
    try:
        with open(list_file, "w", encoding="utf-8") as f:
            for p in parts:
                f.write(f"file '{p.replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'\n")
        cmd = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", list_file,
            "-c:a", "libmp3lame", "-b:a", bitrate, audio_path,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if proc.returncode != 0 or not os.path.isfile(audio_path):
            raise RuntimeError((proc.stderr or "ffmpeg 拼接失败").strip()[:300])
    except Exception as exc:
        return {"ok": False, "error": str(exc), "duration": 0.0}
    finally:
        for p in parts + [list_file]:
            try:
                os.remove(p)
            except Exception:
                pass

    return {
        "ok": True,
        "audio": audio_path,
        "duration": round(_duration_of(audio_path), 1),
        "size": os.path.getsize(audio_path),
        "voiced": len(parts),
    }


class PodcastStore:
    """Playlist persisted at ``data/podcasts.json`` (one podcast per paper)."""

    def __init__(self, data_dir: str) -> None:
        self.data_dir = data_dir
        self.audio_dir = os.path.join(data_dir, "podcasts")
        self.path = os.path.join(data_dir, "podcasts.json")
        self._lock = threading.Lock()
        os.makedirs(self.audio_dir, exist_ok=True)

    def _load(self) -> Dict[str, Any]:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get("items"), list):
                return data
        except Exception:
            pass
        return {"items": []}

    def _save(self, data: Dict[str, Any]) -> None:
        os.makedirs(self.data_dir, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def list(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._lock:
            items = self._load().get("items", [])
        items = sorted(items, key=lambda x: x.get("created_at", 0), reverse=True)
        return items[:limit]

    def get(self, pod_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            for it in self._load().get("items", []):
                if it.get("id") == pod_id:
                    return it
        return None

    def upsert(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            data = self._load()
            items = data.get("items", [])
            pid = entry.get("paper_id") or ""
            items = [it for it in items if not (pid and it.get("paper_id") == pid)]
            items.append(entry)
            data["items"] = items[-300:]
            self._save(data)
            return entry

    def remove(self, pod_id: str) -> bool:
        with self._lock:
            data = self._load()
            items = data.get("items", [])
            keep = []
            removed = None
            for it in items:
                if it.get("id") == pod_id:
                    removed = it
                else:
                    keep.append(it)
            if removed is None:
                return False
            data["items"] = keep
            self._save(data)
        audio = removed.get("audio") or ""
        if audio and os.path.isfile(audio):
            try:
                os.remove(audio)
            except Exception:
                pass
        return True

    def make_entry(self, paper: Dict[str, Any], script: Dict[str, Any], audio: Optional[Dict[str, Any]],
                   meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        pod_id = uuid.uuid4().hex[:12]
        meta = meta or {}
        return {
            "id": pod_id,
            "paper_id": paper.get("id") or paper.get("paper_id") or "",
            "title": script.get("title") or paper.get("title") or "未命名论文",
            "engine": script.get("engine"),
            "audio": (audio or {}).get("audio", ""),
            "audio_ok": bool((audio or {}).get("ok")),
            "audio_error": (audio or {}).get("error", ""),
            "duration": (audio or {}).get("duration", 0.0),
            "voices": meta.get("voices", ["female", "male"]),
            "segments": script.get("segments", []),
            "created_at": time.time(),
        }
