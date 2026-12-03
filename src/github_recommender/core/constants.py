# src/github_recommender/core/constants.py

from __future__ import annotations


REPOSITORY_MODEL = frozenset({
    "repository",
    "topics",
    "languages",
    "contributors",
    "commits",
    "releases",
    "branches",
    "tags",
    "issues",
    "pull_requests",
    "forks",
    "readme",
})

USER_MODEL = frozenset({
    "user",
    "profile",
    "repositories",
    "starred",
    "followers",
    "following",
    "organizations",
    "gists",
    "events",
    "received_events",
})
