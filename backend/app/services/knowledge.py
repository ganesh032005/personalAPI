"""The knowledge base behind the AI assistant: documents + a small TF-IDF retriever.

Documents are rebuilt from the live profile, projects, published posts and daily
stats on every question. The corpus is tiny (dozens of chunks), so this takes
milliseconds and answers are never stale. Swap `Retriever` for embeddings + a
vector store if the content ever grows to thousands of chunks.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..content import load_profile
from ..models import Post, Project
from . import metrics

STOPWORDS = frozenset(
    """
    a an and are as at be but by can could did do does for from had has have he her his how i
    if in into is it its me my of on or our she so than that the their them then there these
    they this to was we were what when where which who whom why will with would you your about
    tell any some much many s
    """.split()
)

# Map everyday words onto the vocabulary the content actually uses.
SYNONYMS = {
    "exercise": "workout",
    "gym": "workout",
    "fitness": "workout",
    "train": "workout",
    "phone": "screen",
    "screentime": "screen",
    "study": "education",
    "studies": "education",
    "college": "education",
    "university": "education",
    "degree": "education",
    "school": "education",
    "stack": "skills",
    "tech": "skills",
    "technologies": "skills",
    "tools": "skills",
    "language": "languages",
    "code": "skills",
    "programming": "languages",
    "built": "projects",
    "build": "projects",
    "made": "projects",
    "portfolio": "projects",
    "blog": "post",
    "article": "post",
    "wrote": "post",
    "writing": "post",
    "hobby": "interests",
    "hobbies": "interests",
    "fun": "interests",
    "live": "location",
    "from": "location",
    "based": "location",
    "contact": "links",
    "reach": "links",
    "github": "github",
    "ai": "ai",
    "ml": "ai",
    "llm": "ai",
}


@dataclass(frozen=True)
class Doc:
    id: str
    title: str
    kind: str  # profile | project | post | stats
    text: str  # prose shown to visitors and to the model
    url: str | None = None
    meta: str = ""  # extra searchable facts (e.g. technologies), also given to the model

    @property
    def context(self) -> str:
        return f"{self.text}\n{self.meta}".strip()


def _label(key: str) -> str:
    return {"ai": "AI", "ml": "ML", "ui": "UI"}.get(key, key.replace("_", " ").capitalize())


def tokenize(text: str, stop: frozenset[str] = STOPWORDS) -> list[str]:
    out = []
    for tok in re.findall(r"[a-z0-9][a-z0-9+#.]*", text.lower()):
        tok = tok.rstrip(".")
        if not tok or tok in stop:
            continue
        tok = SYNONYMS.get(tok, tok)
        if len(tok) > 4 and tok.endswith("s") and not tok.endswith("ss"):
            tok = tok[:-1]
        out.append(tok)
    return out


def _chunks(text: str, size: int = 900) -> list[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, cur = [], ""
    for p in paras:
        if cur and len(cur) + len(p) > size:
            chunks.append(cur)
            cur = ""
        cur = f"{cur}\n\n{p}" if cur else p
    if cur:
        chunks.append(cur)
    return chunks


def build_documents(session: Session, settings: Settings) -> list[Doc]:
    profile = load_profile(settings)
    about = profile.get("about", {})
    name = about.get("name", "the site owner")
    docs: list[Doc] = []

    about_lines = [f"{_label(k)}: {v}." for k, v in about.items() if v]
    docs.append(Doc("about", f"About {name}", "profile", "\n".join(about_lines), "/"))

    skills = profile.get("skills", {})
    if skills:
        lines = [f"{_label(k)}: {', '.join(v)}." for k, v in skills.items()]
        docs.append(Doc("skills", "Skills", "profile", "\n".join(lines), "/#skills"))

    links = profile.get("links", {})
    if links:
        lines = [f"{_label(k)}: {v}" for k, v in links.items()]
        docs.append(
            Doc(
                "links",
                "Links and contact",
                "profile",
                "\n".join(lines) + "\nVisitors can also use the contact form on this site.",
                "/#contact",
            )
        )

    if profile.get("interests"):
        docs.append(
            Doc(
                "interests",
                "Interests and hobbies",
                "profile",
                "Interests: " + ", ".join(profile["interests"]),
                "/",
            )
        )
    if profile.get("fun_facts"):
        docs.append(
            Doc("fun_facts", "Fun facts", "profile", "Fun facts: " + " ".join(profile["fun_facts"]), "/")
        )

    for p in session.scalars(select(Project).order_by(Project.sort_order, Project.id)):
        text = p.summary + (f"\n\n{p.body[:3000]}" if p.body else "")
        meta = f"Type: project. Technologies and topics: {', '.join(p.tags)}." if p.tags else "Type: project."
        if p.repo_url:
            meta += f" Source code: {p.repo_url}"
        docs.append(Doc(f"project:{p.slug}", p.name, "project", text, f"/projects/{p.slug}", meta))

    for post in session.scalars(select(Post).where(Post.published.is_(True))):
        for i, chunk in enumerate(_chunks(f"{post.summary}\n\n{post.body}")):
            docs.append(
                Doc(
                    f"post:{post.slug}:{i}",
                    post.title,
                    "post",
                    chunk,
                    f"/blog/{post.slug}",
                    f"Type: blog post. Tags: {', '.join(post.tags)}.",
                )
            )

    s = metrics.summary(session)
    facts = []
    if s["workout_days_30d"]:
        facts.append(
            f"{name} worked out on {s['workout_days_30d']} of the last 30 days "
            f"({s['workout_minutes_30d']} minutes in total); the current workout streak is "
            f"{s['workout_streak']} day{'' if s['workout_streak'] == 1 else 's'}."
        )
    if s["screen_time_7d_avg_min"] is not None:
        h, m = divmod(s["screen_time_7d_avg_min"], 60)
        facts.append(f"Average daily screen time over the last 7 days: {h}h {m}m.")
    if facts:
        docs.append(
            Doc("stats", "Daily stats (workouts and screen time)", "stats", " ".join(facts), "/dashboard")
        )
    return docs


class Retriever:
    def __init__(self, docs: list[Doc], owner: str = ""):
        self.docs = docs
        # Every document is about the owner, so their name carries no signal.
        self.stop = STOPWORDS | frozenset(owner.lower().split())
        self._tfs = [Counter(self._tok(f"{d.title} {d.title} {d.meta} {d.text}")) for d in docs]
        df: Counter = Counter()
        for tf in self._tfs:
            df.update(tf.keys())
        n = len(docs)
        self._idf = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}
        self._vecs = [self._weigh(tf) for tf in self._tfs]

    def _tok(self, text: str) -> list[str]:
        return tokenize(text, self.stop)

    def _weigh(self, tf: Counter) -> dict[str, float]:
        vec = {t: (1 + math.log(c)) * self._idf.get(t, 0.0) for t, c in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {t: v / norm for t, v in vec.items()}

    def search(self, query: str, k: int = 5) -> list[tuple[Doc, float]]:
        q = self._weigh(Counter(self._tok(query)))
        scored = [
            (doc, sum(w * vec.get(t, 0.0) for t, w in q.items()))
            for doc, vec in zip(self.docs, self._vecs, strict=True)
        ]
        hits = sorted((h for h in scored if h[1] > 0), key=lambda h: h[1], reverse=True)[:k]
        if not hits:  # nothing matched: fall back to the general overview
            hits = [(d, 0.0) for d in self.docs if d.id in ("about", "skills")]
        return hits


# Sentence ends: punctuation after a lowercase letter/digit, before a capital
# (so abbreviations like "B.E." don't split), or a line break.
SENTENCE_END = re.compile(r"(?<=[a-z0-9)][.!?])\s+(?=[A-Z\"'(])|\n+")


def best_snippet(doc: Doc, query: str, limit: int = 260, stop: frozenset[str] = STOPWORDS) -> str:
    """The sentence(s) of a document that overlap most with the question."""
    q = set(tokenize(query, stop))
    sentences = [s.strip() for s in SENTENCE_END.split(doc.text) if s.strip()]
    if not sentences:
        return ""
    best = max(range(len(sentences)), key=lambda i: (len(q & set(tokenize(sentences[i], stop))), -i))
    text = sentences[best]
    if best + 1 < len(sentences) and len(text) < limit // 2:
        text += " " + sentences[best + 1]
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"
