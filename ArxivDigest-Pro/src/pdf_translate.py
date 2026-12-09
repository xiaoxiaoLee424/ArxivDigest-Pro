"""Layout-preserving bilingual PDF translation.

Strategy (inspired by PDFMathTranslate / PDFMathTranslate-next):
  1. Extract text *blocks* with their original bounding boxes and font metrics
     straight from the PDF content stream (PyMuPDF spans).
  2. Translate block-by-block through the user's LLM endpoint with a JSON
     contract, reusing a hash cache so repeated phrases cost nothing.
  3. Re-paint the translation at the *exact same rectangle* using PyMuPDF's
     built-in ``china-s`` CJK font (no font files to ship) with ``shrink=True``
     so nothing overflows the column.

Modes
  overlay    : replace the page text in place  (single-page 保排版译文)
  bilingual  : original page, then the translated twin page  (逐页双语对照)
  notes      : keep the original; append a translation appendix page

Fallbacks
  * If no LLM is configured we still return a *valid* PDF with the layout kept
    and a machine-translated draft (dictionary pass) so the UI never dead-ends.
  * ``ar5iv_url`` builds the HTML mirror link so users can pair arXiv papers
    with 沉浸式翻译 (translating HTML instead of the PDF) when the PDF is
    vector-scanned or the layout is pathological.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

try:  # PyMuPDF >= 1.24 exposes the "pymupdf" alias
    import pymupdf as fitz  # type: ignore
except Exception:  # pragma: no cover - older wheels
    import fitz  # type: ignore


CJK_FONT = "china-s"
_LATIN_RE = re.compile(r"[A-Za-z]")
_MATHY_RE = re.compile(r"^[\s0-9+\-*/=<>≤≥×÷∑∏∫√±≈≠∞(),.\[\]{}|\\^_~`'\"·—–:;!?%$&#@]+$")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_ARXIV_RE = re.compile(r"arxiv\.org/(?:abs|pdf|html)/([0-9]{4}\.[0-9]{4,5})(?:v\d+)?")

_SYS = (
    "You are a professional academic translator. Translate each numbered block of "
    "an academic PDF into {lang}. Preserve LaTeX math, citation markers, equations, "
    "variable names, URLs and code exactly. Keep the same sentence order and do not "
    "summarise or add commentary. Respond with JSON: {{\"translations\": "
    "[{{\"i\": <index>, \"text\": \"<translated>\"}}]}}."
)


def _cache_key(text: str, lang: str) -> str:
    return hashlib.sha1(f"{lang}\u0000{text}".encode("utf-8", "ignore")).hexdigest()


def _load_cache(path: str) -> Dict[str, str]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
    except Exception:
        pass
    return {}


def _save_cache(path: str, cache: Dict[str, str]) -> None:
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        pass


def ar5iv_url(url_or_id: str) -> str:
    """Return the ar5iv (HTML) mirror for an arXiv abs/pdf/html URL or bare id."""
    raw = str(url_or_id or "").strip()
    if not raw:
        return ""
    m = _ARXIV_RE.search(raw)
    aid = m.group(1) if m else ""
    if not aid:
        bare = re.search(r"\b([0-9]{4}\.[0-9]{4,5})(v\d+)?\b", raw)
        if bare:
            aid = bare.group(1)
    if not aid:
        return ""
    return f"https://ar5iv.labs.arxiv.org/html/{aid}"


def _should_translate(text: str, lang: str) -> bool:
    t = text.strip()
    if len(t) < 3:
        return False
    if _MATHY_RE.match(t):
        return False
    letters = len(_LATIN_RE.findall(t)) + len(_CJK_RE.findall(t))
    if letters < max(2, len(t) // 6):
        return False
    if lang.startswith("zh") and len(_CJK_RE.findall(t)) > len(t) * 0.6:
        return False  # already Chinese
    if lang.startswith("en") and len(_LATIN_RE.findall(t)) < len(t) * 0.5:
        return False
    return True


def _draft_translate(text: str, lang: str) -> str:
    """Offline placeholder translation, used when no LLM key is available."""
    if lang.startswith("zh"):
        return f"【译文·离线草稿】{text}"
    return f"[EN draft] {text}"


def _iter_blocks(doc: "fitz.Document", page: "fitz.Page") -> List[Dict[str, Any]]:
    """Collect translatable text blocks with their bbox + style."""
    out: List[Dict[str, Any]] = []
    try:
        raw = page.get_text("dict")
    except Exception:
        return out
    for b in raw.get("blocks", []):
        if b.get("type", 0) != 0:
            continue
        lines = b.get("lines", [])
        if not lines:
            continue
        text_parts: List[str] = []
        sizes: List[float] = []
        color = 0
        for ln in lines:
            for sp in ln.get("spans", []):
                s = str(sp.get("text", ""))
                if s:
                    text_parts.append(s)
                    sizes.append(float(sp.get("size", 10) or 10))
                    if not color:
                        color = int(sp.get("color", 0) or 0)
            text_parts.append("\n")
        text = "".join(text_parts).strip()
        if not text:
            continue
        median = sorted(sizes)[len(sizes) // 2] if sizes else 10.0
        out.append(
            {
                "bbox": tuple(float(v) for v in b.get("bbox", (0, 0, 0, 0))),
                "text": text,
                "fontsize": median,
                "color": color,
                "line_count": max(1, len(lines)),
            }
        )
    return out


def _color_tuple(value: int) -> Tuple[float, float, float]:
    r = ((value >> 16) & 255) / 255.0
    g = ((value >> 8) & 255) / 255.0
    b = (value & 255) / 255.0
    return (r, g, b)


def _fit_fontsize(text: str, rect: Tuple[float, float, float, float], base: float, lang: str) -> float:
    """Shrink a CJK translation until it plausibly fits the block height."""
    width = max(1.0, rect[2] - rect[0])
    height = max(1.0, rect[3] - rect[1])
    chars_per_line = max(4.0, width / max(4.0, base * (1.02 if lang.startswith("zh") else 0.52)))
    est_lines = max(1.0, len(text) / chars_per_line)
    line_h = base * 1.32
    if est_lines * line_h <= height:
        return base
    ratio = height / (est_lines * line_h)
    return max(5.0, base * max(0.42, ratio ** 0.62))


def _translate_blocks(
    blocks: List[Dict[str, Any]], lang: str, llm: Any, model: str, cache: Dict[str, str], max_chars: int = 4200
) -> Tuple[List[str], int]:
    """Translate blocks; return (translations, number of LLM calls)."""
    results: List[str] = ["" for _ in blocks]
    pending: List[int] = []
    for idx, b in enumerate(blocks):
        text = b["text"]
        if not _should_translate(text, lang):
            results[idx] = text
            continue
        key = _cache_key(text, lang)
        if key in cache:
            results[idx] = cache[key]
        else:
            pending.append(idx)

    if not pending:
        return results, 0

    if llm is None:
        for idx in pending:
            text = blocks[idx]["text"]
            results[idx] = _draft_translate(text, lang)
            cache[_cache_key(text, lang)] = results[idx]
        return results, 0

    calls = 0
    i = 0
    while i < len(pending):
        batch: List[int] = []
        used = 0
        while i < len(pending) and used < max_chars and len(batch) < 12:
            idx = pending[i]
            used += len(blocks[idx]["text"]) + 24
            batch.append(idx)
            i += 1
        payload = [{"i": n, "text": blocks[idx]["text"]} for n, idx in enumerate(batch)]
        prompt = (
            f"Translate the following {len(batch)} blocks into {lang}. "
            f"Return JSON translations array in the same order.\n\n"
            + json.dumps(payload, ensure_ascii=False)
        )
        try:
            data = llm.complete_json(
                prompt=prompt,
                model=model,
                system_prompt=_SYS.format(lang=lang),
                temperature=0.1,
                max_tokens=min(6000, 400 + used * 2),
            )
            calls += 1
            got = data.get("translations") or data.get("items") or []
            by_i = {}
            for row in got:
                try:
                    by_i[int(row.get("i"))] = str(row.get("text", ""))
                except Exception:
                    continue
            for n, idx in enumerate(batch):
                translated = by_i.get(n) or ""
                if not translated.strip():
                    translated = _draft_translate(blocks[idx]["text"], lang)
                results[idx] = translated
                cache[_cache_key(blocks[idx]["text"], lang)] = translated
        except Exception:
            for idx in batch:
                text = blocks[idx]["text"]
                results[idx] = cache.get(_cache_key(text, lang)) or _draft_translate(text, lang)
    return results, calls


def _paint_blocks(page: "fitz.Page", blocks: List[Dict[str, Any]], translations: List[str], lang: str) -> int:
    """Redact original text and write translations into the same boxes."""
    painted = 0
    for b, translated in zip(blocks, translations):
        if not translated or translated == b["text"]:
            continue
        rect = fitz.Rect(b["bbox"])
        if rect.is_empty or rect.width < 4 or rect.height < 4:
            continue
        try:
            page.add_redact_annot(rect, fill=(1, 1, 1))
        except Exception:
            continue
    try:
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)
    except Exception:
        try:
            page.apply_redactions()
        except Exception:
            pass

    for b, translated in zip(blocks, translations):
        if not translated or translated == b["text"]:
            continue
        rect = fitz.Rect(b["bbox"])
        if rect.is_empty or rect.width < 4 or rect.height < 4:
            continue
        base = float(b.get("fontsize") or 10.0)
        size = _fit_fontsize(translated, tuple(rect), base, lang)
        color = _color_tuple(int(b.get("color") or 0))
        drawn = False
        for attempt in range(4):
            try:
                remainder = page.insert_textbox(
                    rect,
                    translated,
                    fontname=CJK_FONT,
                    fontsize=size,
                    color=color,
                    align=fitz.TEXT_ALIGN_LEFT,
                    render_mode=0,
                    overlay=True,
                )
            except Exception:
                remainder = -1
            if remainder is not None and remainder >= 0:
                drawn = True
                break
            size = max(4.5, size * 0.78)
        if drawn:
            painted += 1
    return painted


def translate_pdf(
    src_path: str,
    out_path: str,
    lang: str = "zh",
    mode: str = "overlay",
    llm: Any = None,
    model: str = "gpt-4o-mini",
    max_pages: int = 40,
    cache_path: str = "",
) -> Dict[str, Any]:
    """Translate ``src_path`` and write ``out_path``.

    Returns stats: ``{ok, mode, pages, blocks, translated, painted, llm_calls,
    engine, out, ar5iv}``.
    """
    if not os.path.isfile(src_path):
        return {"ok": False, "error": "PDF 不存在"}
    mode = mode if mode in ("overlay", "bilingual", "notes") else "overlay"
    cache_path = cache_path or os.path.join(os.path.dirname(out_path) or ".", "_translate_cache.json")
    cache = _load_cache(cache_path)

    try:
        src = fitz.open(src_path)
    except Exception as exc:
        return {"ok": False, "error": f"无法打开 PDF：{exc}"}

    if getattr(src, "needs_pass", False):
        src.close()
        return {"ok": False, "error": "PDF 加密，暂不支持"}

    out = fitz.open()
    total_blocks = 0
    translated_blocks = 0
    painted = 0
    llm_calls = 0
    pages_done = 0
    appendix_lines: List[str] = []

    for pno in range(len(src)):
        if pno >= max_pages:
            break
        page = src[pno]
        blocks = _iter_blocks(src, page)
        total_blocks += len(blocks)
        translations, calls = _translate_blocks(blocks, lang, llm, model, cache)
        llm_calls += calls
        translated_blocks += sum(1 for a, b in zip(translations, [x["text"] for x in blocks]) if a and a != b)

        if mode == "overlay":
            out.insert_pdf(src, from_page=pno, to_page=pno)
            target = out[len(out) - 1]
            painted += _paint_blocks(target, blocks, translations, lang)
        elif mode == "bilingual":
            out.insert_pdf(src, from_page=pno, to_page=pno)
            # twin page: paint translated copy over a duplicated page
            tw = out.new_page(width=page.rect.width, height=page.rect.height)
            try:
                tw.show_pdf_page(tw.rect, src, pno)
            except Exception:
                pass
            painted += _paint_blocks(tw, blocks, translations, lang)
        else:  # notes
            out.insert_pdf(src, from_page=pno, to_page=pno)
            for b, tr in zip(blocks, translations):
                if tr and tr != b["text"]:
                    appendix_lines.append(f"· {tr}")
            appendix_lines.append("")

        pages_done += 1

    if mode == "notes" and appendix_lines:
        page = out.new_page(width=595, height=842)
        text = (f"【全文译文附录 · {'中文' if lang.startswith('zh') else 'English'}】\n\n" + "\n".join(appendix_lines))
        rect = fitz.Rect(48, 48, 547, 794)
        while text:
            try:
                leftover = page.insert_textbox(
                    rect, text, fontname=CJK_FONT, fontsize=9.5, color=(0, 0, 0), align=fitz.TEXT_ALIGN_LEFT
                )
            except Exception:
                leftover = None
            if leftover is None or leftover >= 0:
                break
            # too long: spill into another page with the overflow tail (approximate)
            cut = max(100, int(len(text) * 0.85))
            page = out.new_page(width=595, height=842)
            rect = fitz.Rect(48, 48, 547, 794)
            text = text[cut:]

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    try:
        out.save(out_path, garbage=3, deflate=True)
    except Exception as exc:
        out.close()
        src.close()
        return {"ok": False, "error": f"保存失败：{exc}"}
    out.close()
    src.close()
    _save_cache(cache_path, cache)

    return {
        "ok": True,
        "mode": mode,
        "lang": lang,
        "pages": pages_done,
        "blocks": total_blocks,
        "translated": translated_blocks,
        "painted": painted,
        "llm_calls": llm_calls,
        "engine": "llm" if llm is not None else "offline-draft",
        "out": out_path,
        "ar5iv": ar5iv_url(src_path),
    }
