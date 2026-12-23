"""Turn tracker applications into retrievable documents.

One document per application. The text combines the structured fields with
the free-text notes so both kinds of questions work: "which roles mention
machine learning?" (notes) and "what is the status of my Datadog
application?" (fields).
"""

from ..models import Application


def application_to_text(app: Application) -> str:
    parts = [
        f"Company: {app.company}",
        f"Role: {app.role}",
        f"Status: {app.status.value}",
    ]
    if app.location:
        parts.append(f"Location: {app.location}")
    if app.deadline:
        parts.append(f"Deadline: {app.deadline.isoformat()}")
    if app.resume_version:
        parts.append(f"Resume version sent: {app.resume_version}")
    if app.job_url:
        parts.append(f"Job posting: {app.job_url}")
    if app.notes:
        parts.append(f"Notes: {app.notes}")
    return "\n".join(parts)


def build_documents(applications: list[Application]) -> list[tuple[str, str]]:
    """Return (doc_id, text) pairs, one per application."""
    return [(f"application-{app.id}", application_to_text(app)) for app in applications]
