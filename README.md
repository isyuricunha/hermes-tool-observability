# Tool observability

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
