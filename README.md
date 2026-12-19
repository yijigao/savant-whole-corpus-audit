# Savant Whole-Corpus Audit

Point SubQ Savant at an entire codebase or document set in **one request** —
no chunking, no RAG, no embeddings — and get back the bugs that only exist
*between* files: rules that contradict each other across documents, stale
policies superseded by newer ones, responsibilities nobody owns.

Retrieval pipelines can't find these. A contradiction lives in two places at
once; chunk-and-retrieve shows the model one side at a time. Long context
shows it both.

## How it works

`savant_audit.py` bundles every text/source file under a directory
(redacting emails, IDs and keys), then sends the whole corpus plus one audit
instruction to Savant (`subq-savant-1.4`) via the SubQ API, streaming the
report back with token usage attached.

```bash
export SUBQ_API_KEY=...          # from console.subq.ai
python3 savant_audit.py ./docs --out report.md
python3 savant_audit.py ./docs --dry-run   # bundle + size estimate only
```

## Real runs (Dec 2026, Savant free window)

| Corpus | Prompt tokens (1 request) | Total tokens | What it found |
|---|---|---|---|
| Two iOS apps' Swift sources (50 files) | 89,102 | 110,473 | Cross-file subscription-entitlement gaps, main-thread long computations, unassigned notification-token paths |
| Agent governance docs (3 files) | 9,649 | 19,281 | 6 substantive contradictions between authorization / publishing / circuit-breaker rules |
| Capital manual vs 5 skill files | 2,886 | 11,560 | Frequency, threshold and pointer mismatches between the manual and its skills |

Every finding came back with file + function/quote evidence and a fix list
ranked by impact — and the two false alarms in the code audit were exactly
the kind a human reviewer could dismiss in minutes because the evidence was
attached.

## Try the sample

`sample-docs/` holds three short policy docs with planted cross-document
contradictions (refund authority, escalation timing, deploy days).
One run surfaces all three with citations.

## How Savant was used

Savant does the long-context work: the entire corpus goes in a single
`/chat/completions` request (`reasoning_effort: low`, streamed). Nothing is
retrieved, summarized or pre-filtered by another model.

Built with Savant for the Contextmaxxing Competition. #BuiltWithSavant
