from app.content import parse_front_matter, reading_minutes
from app.services.knowledge import Doc, Retriever, best_snippet, tokenize

DOCS = [
    Doc("about", "About Ganesh", "profile", "Education: B.E. Computer Science at Sethu Institute."),
    Doc("skills", "Skills", "profile", "Languages: Java, Python. AI: RAG, LangChain."),
    Doc("p1", "Workout tracker", "project", "Logs gym sessions.", meta="Technologies: React"),
    Doc("p2", "Weather bot", "project", "Tells you the forecast.", meta="Technologies: Python"),
]


def test_tokenize_maps_synonyms_and_stems():
    assert tokenize("What does he study at college?") == ["education", "education"]
    assert tokenize("gym projects") == ["workout", "project"]


def test_retriever_ranks_relevant_docs_first():
    r = Retriever(DOCS, owner="Ganesh")
    assert r.search("Where did Ganesh study?")[0][0].id == "about"
    assert r.search("Does he exercise?")[0][0].id == "p1"
    assert r.search("Which project uses React?")[0][0].id == "p1"


def test_retriever_falls_back_to_overview():
    hits = Retriever(DOCS).search("zebra quantum banana")
    assert {d.id for d, _ in hits} == {"about", "skills"}
    assert all(score == 0 for _, score in hits)


def test_best_snippet_picks_matching_sentence():
    doc = Doc("x", "X", "post", "Intro sentence here. Python powers the backend. Short outro.")
    # The best sentence, plus the next one when the best is short.
    assert best_snippet(doc, "what about python") == "Python powers the backend. Short outro."
    long_doc = Doc("y", "Y", "post", "Intro. " + "Python " + "word " * 80 + "end. Next sentence.")
    snippet = best_snippet(long_doc, "python")
    assert snippet.startswith("Python word") and snippet.endswith("…") and len(snippet) <= 260


def test_front_matter():
    meta, body = parse_front_matter("---\ntitle: Hi: there\ntags: [a, b]\npublished: false\n---\n\nBody")
    assert meta == {"title": "Hi: there", "tags": ["a", "b"], "published": False}
    assert body == "Body"


def test_reading_minutes():
    assert reading_minutes("") == 1
    assert reading_minutes("word " * 1100) == 5
