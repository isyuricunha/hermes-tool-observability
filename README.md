# Hermes Tool Observability

Local, profile-scoped daily aggregates from Hermes' native post_tool_call observer.
The observer never changes tool results, performs network requests, invokes tools,
or records arguments, output text, error text, session IDs or credentials.
Stored fields: day (UTC), tool name, normalized outcome, count, timing count,
total/max duration, measured output bytes/count, and count taking at least 10 s.
Results are counted at the observer surface, not provider requests. Some tool
routes may not emit this event; no attempt is made to infer missing events.

Data: the plugin's native state directory, daily.sqlite3. Retention is 30 UTC
days, pruned on the next recorded event. At most 256 tool categories per day.
Database mode 0600; write contention is fail-open, so counts are best effort.
No shared metrics or remote exporters are enabled by this plugin.

Read only with SQLite, for example:
SELECT tool,status,SUM(calls),SUM(duration_sum_ms)/NULLIF(SUM(timed_calls),0),
MAX(duration_max_ms),SUM(output_bytes) FROM daily GROUP BY tool,status;

## Purpose and use cases

Provide lightweight operational visibility through local daily aggregates. Store counts, measured duration and output sizes instead of tool arguments, raw results or conversation text.

Typical use cases:

- Identify frequently failing tools from aggregate outcome counts.
- Find tool categories with high cumulative latency or repeated slow calls.
- Estimate tool-output volume while keeping raw transcripts out of the metrics database.

## Installation

Requires [Hermes Agent](https://github.com/NousResearch/hermes-agent) 1.0.0 or a compatible later 1.x release with the native plugin manager.

```bash
hermes plugins install isyuricunha/hermes-tool-observability --enable
hermes plugins doctor tool-observability --ci
```

## Update and removal

```bash
hermes plugins update tool-observability
hermes plugins disable tool-observability
```

Use the activation information printed by Hermes. Start a new session when required; restart an existing gateway only when idle if Hermes reports that it is necessary.

## Releases

[![CI](https://github.com/isyuricunha/hermes-tool-observability/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/isyuricunha/hermes-tool-observability/actions/workflows/test.yml) [![Release](https://img.shields.io/github/v/release/isyuricunha/hermes-tool-observability)](https://github.com/isyuricunha/hermes-tool-observability/releases)

CI runs offline regression tests against a pinned Hermes runtime. Semantic Release maintains version stamps and the changelog after successful tests on `main`. Releases do not deploy to a running agent.

## Release automation

After the test jobs pass on `main`, the workflow runs `@semantic-release/core` with locked dependencies under `release/`. Conventional Commits determine the next stable version. A release updates the version stamps and changelog, then verifies the Git tag and GitHub release. CI and documentation changes alone do not require a version bump.

Run `node --test release/manifest.test.mjs` from the checkout root with Node.js 26 to check version handling without publishing. After a release, fast-forward a clean development checkout with `git pull --ff-only`. Update the installed plugin separately with `hermes plugins update tool-observability`.

If publication stops after a version commit, compare the tested commit, changelog, tag, Git notes and GitHub release before retrying. Restore only missing artifacts from the verified release commit. Never move a published tag.
