"""'Ask my AI': retrieval-augmented answers about the site owner.

Pipeline: question -> TF-IDF retrieval over profile/projects/posts/stats ->
Claude (streamed) grounded in the retrieved chunks. Without ANTHROPIC_API_KEY,
or if the API call fails, it degrades to an extractive answer built from the
best-matching sentences, so the feature always works.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from functools import lru_cache
from html import escape

import anthropic

from ..config import Settings
from ..schemas import ChatTurn
from .knowledge import STOPWORDS, Doc, best_snippet

log = logging.getLogger(__name__)

# Models that accept server-side refusal fallbacks (beta). Others get a plain request.
FALLBACK_MODELS = {
    "claude-opus-5-5",
    "claude-opus-5",
    "claude-sonnet-5-5",
    "claude-fable-5-1",
    "claude-fable-5-2",
}
FALLBACK_BETA = "server-side-fallback-2026-07-01"

SYSTEM_PROMPT = """\
You are the assistant on {name}'s personal portfolio website. Visitors ask you about {name}: \
background, education, skills, projects, blog posts, and the daily stats shown on the site.

Answer only from the facts inside the <context> documents that come with each question. If the \
context doesn't cover something, say you don't know and suggest the contact form. Never guess or \
invent details such as dates, employers, grades or numbers. Refer to {name} by name or as "they".

Keep answers short and friendly: two to five sentences, or a brief bulleted list when listing \
things. Use plain Markdown. Mention pages naturally ("see the Projects page") instead of printing \
raw URLs.

If a question has nothing to do with {name} or this website, say briefly that you can only help \
with questions about {name} and their work."""


@lru_cache(maxsize=4)
def _client(api_key: str) -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=api_key, timeout=60.0, max_retries=2)


def _context_block(hits: list[tuple[Doc, float]]) -> str:
    parts = [
        f'<document title="{escape(d.title)}" type="{d.kind}">\n{d.context}\n</document>' for d, _ in hits
    ]
    return "<context>\n" + "\n".join(parts) + "\n</context>"


def _messages(question: str, history: list[ChatTurn], hits) -> list[dict]:
    msgs = [{"role": t.role, "content": t.content} for t in history[-10:]]
    while msgs and msgs[0]["role"] != "user":  # the API wants a user turn first
        msgs.pop(0)
    msgs.append({"role": "user", "content": f"{_context_block(hits)}\n\nVisitor's question: {question}"})
    return msgs


def llm_stream(question: str, history: list[ChatTurn], hits, settings: Settings, name: str) -> Iterator[str]:
    """Yield answer text from Claude as it streams."""
    client = _client(settings.anthropic_api_key or "")
    kwargs = dict(
        model=settings.assistant_model,
        max_tokens=settings.assistant_max_tokens,
        system=SYSTEM_PROMPT.format(name=name),
        messages=_messages(question, history, hits),
        # Short, factual Q&A: low effort keeps latency and cost down.
        output_config={"effort": "low"},
    )
    if settings.assistant_model in FALLBACK_MODELS:
        stream_ctx = client.beta.messages.stream(**kwargs, betas=[FALLBACK_BETA], fallbacks="default")
    else:
        stream_ctx = client.messages.stream(**kwargs)

    with stream_ctx as stream:
        yield from stream.text_stream
        final = stream.get_final_message()

    if final.stop_reason == "refusal":
        yield "\n\nI can't help with that one. Try asking about projects, skills or background."
    elif final.stop_reason == "max_tokens":
        yield " …"


def retrieval_answer(question: str, hits: list[tuple[Doc, float]], name: str = "") -> str:
    stop = STOPWORDS | frozenset(name.lower().split())
    top = max((s for _, s in hits), default=0.0)
    matched, titles = [], set()
    for d, s in hits:
        # Keep clearly relevant documents only, one entry per page.
        if s > 0 and s >= 0.35 * top and d.title not in titles:
            matched.append((d, s))
            titles.add(d.title)
    matched = matched[:3]
    if not matched:
        lines = [f"- **{d.title}**: {best_snippet(d, question, stop=stop)}" for d, _ in hits[:2]]
        intro = "I couldn't find anything specific about that, but here's an overview:"
    else:
        lines = [f"- **{d.title}**: {best_snippet(d, question, stop=stop)}" for d, _ in matched]
        intro = "Here's what I found on the site:"
    return (
        f"{intro}\n\n" + "\n".join(lines) + "\n\n"
        "_The AI model isn't connected right now, so this answer is assembled directly from "
        "the site's content._"
    )


def sources(hits: list[tuple[Doc, float]]) -> list[dict]:
    seen, out = set(), []
    for d, _ in hits:
        key = d.url or d.id
        if key in seen:
            continue
        seen.add(key)
        out.append({"title": d.title, "kind": d.kind, "url": d.url})
    return out


def answer_events(
    question: str, history: list[ChatTurn], hits, settings: Settings, name: str
) -> Iterator[tuple[str, dict]]:
    """The full answer as a sequence of (event, data) pairs, ready for SSE or JSON."""
    yield "sources", {"sources": sources(hits)}

    if settings.assistant_uses_llm:
        sent_any = False
        try:
            for text in llm_stream(question, history, hits, settings, name):
                sent_any = True
                yield "delta", {"text": text}
            yield "done", {"mode": "llm"}
            return
        except anthropic.APIError as e:
            log.warning("assistant: Claude request failed (%s); using retrieval answer", e)
            if sent_any:
                yield "error", {"message": "The answer was cut off. Please try again."}
                yield "done", {"mode": "llm"}
                return

    yield "delta", {"text": retrieval_answer(question, hits, name)}
    yield "done", {"mode": "retrieval"}
