"""Query service: retrieve grounded chunks from a user's applications.

Answers are extractive by design — the response is the retrieved chunks with
their scores and source application ids, never generated text — so a result
can always be traced back to the application it came from.
"""

from dataclasses import dataclass

from ..models import Application
from .documents import build_documents
from .index import TfidfIndex

# Below this cosine score a match is treated as "nothing relevant found"
# rather than returning a weakly related chunk as if it were an answer.
MIN_SCORE = 0.05


@dataclass
class RagAnswer:
    query: str
    found: bool
    hits: list[dict]  # each: application_id, company, chunk, score


def answer_query(applications: list[Application], query: str, k: int = 3) -> RagAnswer:
    by_id = {app.id: app for app in applications}
    index = TfidfIndex()
    for doc_id, text in build_documents(applications):
        index.add_document(doc_id, text)
    index.build()

    hits: list[dict] = []
    seen_apps: set[int] = set()
    for hit in index.search(query, k=k * 2):
        if hit.score < MIN_SCORE:
            continue
        app_id = int(hit.doc_id.removeprefix("application-"))
        if app_id in seen_apps:
            continue  # one chunk per application in the answer
        seen_apps.add(app_id)
        app = by_id[app_id]
        hits.append(
            {
                "application_id": app_id,
                "company": app.company,
                "chunk": hit.chunk,
                "score": round(hit.score, 4),
            }
        )
        if len(hits) >= k:
            break
    return RagAnswer(query=query, found=len(hits) > 0, hits=hits)
