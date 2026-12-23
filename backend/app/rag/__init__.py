"""Retrieval (RAG) feature for the Internship Tracker.

Indexes a user's own applications (company, role, status, deadline, notes,
resume version) as searchable documents and answers questions with grounded,
cited chunks retrieved from those documents. Retrieval is TF-IDF cosine
similarity implemented in pure Python — no external API keys or services —
and answers are extractive: the API returns the retrieved chunks themselves
as citations, so nothing is generated that is not in the user's own data.
"""
