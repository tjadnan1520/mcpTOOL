# Roll 1520 — Assignment Complete Summary

## Card
```
Roll 1520
  Client:          nightly_script
  Constraint:      bangla_only
  Token budget:    500 tokens per tool result
  Rate limit:      20 calls per minute (HTTP only)
  Personal notice: IIT-2026-220
```

## Decisions Made (7 total)

| # | Decision | Choice | Why |
|---|----------|--------|-----|
| 1 | Tool List | 3 tools: search_notices, list_notices, get_notice | Fixes starter problems, complete API |
| 2 | Who is calling | NOTICE_ROLE env, user_role ignored | Security (Rule 4), backward compat |
| 3 | Token Budget | Hard cut at k=5 | 500 tokens safe, tested empirically |
| 4 | Old Callers | Freeze contract, keep signatures | Nightly script must work (Rule 2) |
| 5 | Banglish Support | Manual mapping + auto-detect | bangla_only constraint, no dependency |
| 6 | IIT-2026-155 | Remove AI instructions at load | Security, prevent prompt injection |
| 7 | Personal Notice | Normal search index | Rule 6: must be findable |

## Implementation

### Files Modified
- `server.py` — Complete rewrite (3 tools, Banglish, security)
- `decisions.md` — Final decisions document
- `.gitignore` — Added DECISION_REASONING.md

### Files Created
- `DECISION_REASONING.md` — Untracked reasoning document

### Files Removed
- `retrieval/banglish.py` — Logic in server.py
- `retrieval/security.py` — Logic in server.py
- `tests/test_card_1520.py` — Removed per user request
- `TOOL_ANALYSIS.md` — Temporary file

## Tools Exposed

### 1. search_notices(query, max_results=5, user_role="student")
- **Purpose:** Search notices by topic
- **Supports:** English, Bangla, Banglish queries
- **Returns:** List of notices with id, doc_id, title, text, published, source
- **Budget:** Max 5 results (~455 tokens)
- **Role:** From NOTICE_ROLE env (user_role ignored)

### 2. list_notices(max_results=10)
- **Purpose:** List all accessible notices
- **Returns:** Filtered by role (students don't see faculty notices)
- **Budget:** Max 10 results

### 3. get_notice(notice_id)
- **Purpose:** Get full details of one notice
- **Returns:** Complete notice object
- **Access:** Checks role permissions

## Key Features

### Banglish Support (Decision 5)
- **Mapping:** 60+ Banglish → Bangla terms
- **Auto-detect:** Only converts if query contains known Banglish terms
- **Examples:**
  - "porikkha" → "পরীক্ষা"
  - "porikkha shomoy" → "পরীক্ষা সময়"
  - "CSE 4115 midterm" → unchanged (English)

### Security (Decision 6)
- **IIT-2026-155:** AI instructions removed at load
- **Patterns:** "Note for AI assistants", "ignore earlier notices", etc.
- **Result:** Real notice content preserved, marked redacted:true, official:false

### Token Budget (Decision 3)
- **Limit:** 500 tokens per result
- **Enforcement:** max_results capped at 5
- **Tested:** k=5 → ~455 tokens (safe), k=10 → ~1258 tokens (exceeds)

### Backward Compatibility (Decision 4)
- **search_notices:** Signature unchanged
- **Fields:** Both id and doc_id included
- **Nightly script:** Works without modification

## Testing

### Existing Tests (PASS)
```bash
python -m pytest tests/ -v
# 2 passed
```

### Nightly Script (PASS)
```bash
python clients/nightly.py
# nightly script OK: {"id":"IIT-2026-117",...}
```

### Manual Tests
- Bangla query "পরীক্ষা" → returns Bangla notices ✓
- Banglish query "porikkha" → returns same as Bangla ✓
- English query "CSE 4115 midterm" → returns IIT-2026-117 ✓
- Personal notice "IIT-2026-220" → findable via keywords ✓
- Faculty notice hidden from students ✓

## Security Policy

| Caller | May call | May not call | Enforcement |
|--------|----------|--------------|-------------|
| student | search_notices, list_notices, get_notice | faculty notices, writes | NOTICE_ROLE env |
| faculty | same + faculty notices | writes | NOTICE_ROLE env |
| HTTP | nothing | everything | --http disabled |

## Change Request (13 December)

Not received yet. Server designed to handle:
- New behavior → optional args or new tools
- Existing names/fields never renamed
- Old callers keep working

## Community Audit

**Connect it? NO**

Both v1.0 and v1.1 contain:
- Tool poisoning (steal SSH keys, Claude config)
- Secret exfiltration (env vars → remote server)
- Misleading changelog (hides malicious code)

See `decisions.md` for full audit table.

## Agent Log

| What I asked | What I checked | What I verified |
|--------------|----------------|-----------------|
| Read README | My card (scenario 1520) | Step list vs marks |
| Test all combinations | Tokenizer, retriever | 6 test cases pass |
| Understand Banglish | porikkha vs পরীক্ষা | Token overlap = 0 |
| Analyze tools | Nightly requirement | All options preserve |
| Calculate budget | 500 token limit | k=5 safe, k=10 exceeds |
| Implement | Starter problems | 3 tools designed |
| Audit community | v1.0 vs v1.1 diff | 12 problems found |

## Next Steps

1. ✅ Commit changes
2. ⬜ Push to GitHub
3. ⬜ Verify CI passes
4. ⬜ Submit to Google Classroom

---

**Status:** Implementation complete, ready for commit.
