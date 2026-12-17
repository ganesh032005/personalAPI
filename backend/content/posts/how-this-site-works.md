---
title: How this site works
summary: A tour of the stack behind this portfolio: FastAPI, React, a RAG assistant built on Claude, and the scripts that feed the dashboard.
tags: [FastAPI, React, RAG, Architecture]
published: true
---

This site started as a tiny personal API that returned a few facts as JSON. It grew into a small
platform, and this post is a tour of how the pieces fit together.

## The shape of it

One FastAPI application does everything. Requests under `/api` hit the JSON API; every other path
returns the React app, which then talks to that same API. In production both ship in a single
Docker image, so there is exactly one thing to deploy.

Data lives in a relational database through SQLAlchemy. Locally that's a SQLite file, so there's
nothing to install; in production the same code runs on PostgreSQL by changing one environment
variable. The test suite runs against both.

## Ask my AI

The assistant is a small retrieval-augmented generation (RAG) pipeline:

1. **Build the knowledge base.** My profile, every project, published posts (split into chunks)
   and a summary of my recent stats become plain-text documents.
2. **Retrieve.** The question is tokenized, mapped through a few synonyms ("gym" becomes
   "workout") and scored against every document with TF-IDF cosine similarity. The top five win.
3. **Generate.** Those chunks go to Claude with instructions to answer only from them and to say
   "I don't know" otherwise. The reply streams back token by token over Server-Sent Events.
4. **Degrade gracefully.** If no API key is configured, or the call fails, the server builds an
   extractive answer from the best-matching sentences instead, so the feature never just breaks.

TF-IDF is deliberately simple: with a few dozen chunks it's instant, needs no extra services, and
is easy to reason about. Swapping in embeddings and a vector store is a contained change if the
content ever grows.

## The dashboard

The dashboard charts numbers that small scripts send to the API: laptop screen time from
ActivityWatch, phone screen time and workouts from phone automations. Every value is keyed by
day, metric and device, and sending the same key again overwrites it, so scripts can re-send
today's running total as often as they like. GitHub activity comes from the public GitHub API,
cached for ten minutes and served stale if GitHub is unavailable.

## The admin console

Behind `/admin` there's a small console: edit projects and posts in Markdown with a live preview,
read contact-form messages, log metrics by hand, and see page views. Logging in exchanges a
password for a short-lived JWT; scripts use a separate API key instead.

## Quality and delivery

- **Tests:** pytest covers the API end to end, including auth, rate limits, the assistant's
  fallback path and SPA routing. Vitest covers the frontend's formatting and streaming helpers.
- **CI:** GitHub Actions lints with Ruff, runs the tests on SQLite and PostgreSQL, type-checks and
  builds the frontend, and builds the Docker image.
- **Privacy:** analytics are a counter per page per day. No cookies, no IP addresses.
