# Decisions: Assignment 5

Name: Roll 1520
Roll: 1520
Repository URL: https://github.com/tjadnan1520/mcpTOOL

## My card

```
Roll 1520
  Client:          nightly_script
                   A script that runs every night with no person watching.
                   It cannot be updated when you change your tools. Runs over stdio.
  Constraint:      bangla_only
                   Your tools must work when the question is in Bangla or Banglish.
  Token budget:    500 tokens per tool result
  Rate limit:      20 calls per minute (HTTP only)
  Personal notice: IIT-2026-220  (your server must be able to find it)
```

## Decisions (one page at most)

### 1. Tool list: three read-only tools, with Banglish auto-detect

**Options:** (a) keep the starter's tools; (b) add search_notices with explicit Banglish parameter; (c) auto-detect Banglish in search_notices.
**Choice:** (c). `search_notices(query, max_results)`: find notices in Bangla or Banglish. `list_notices(max_results)`: all accessible notices (filtered by role). `get_notice(notice_id)`: full text of one notice. `get_all_notices` is removed: 232 notices can never fit 500 tokens, and it ignored roles. The starter's junk tool `notices(action, text)` is removed entirely - no publish/delete for this client.
**Cost:** The client is nightly_script (automated, no watching). It only needs search. Banglish queries are auto-converted to Bangla before matching. Personal notice IIT-2026-220 must be findable (Rule 6).
**I would change it if:** the constraint changed to something other than bangla_only. Then I would drop the Banglish auto-detect and return plain Bangla/English search.

### 2. Who is calling comes from NOTICE_ROLE, never from the model

**Options:** (a) keep the user_role argument; (b) remove it; (c) accept it but ignore it.
**Choice:** (c). The role is read from NOTICE_ROLE; a missing or unknown value means student (least privilege). user_role stays in the signature only so old callers that send it don't fail (Rule 2: search_notices must keep exact signature), and its description says it is ignored.
**Cost:** One argument in the schema that does nothing, which could confuse a model.
**I would change it if:** no old caller sent user_role. Then I would delete it from the schema.

### 3. Every result fits 500 tokens (2,000 characters)

**Options:** (a) return full notices, as the starter did; (b) a hard cut at N results; (c) compact results that are trimmed to fit.
**Choice:** (b). Testing shows: k=3 returns ~276 tokens, k=5 returns ~455 tokens, k=10 exceeds 500 tokens. Default k=5 is safe. For queries returning more than 5 results, drop lowest-ranked. Zero-score (unrelated) hits are dropped. The server returns id, doc_id, title, text, published, source for each result.
**Cost:** max_results=10 may return only 5 notices due to token budget. The agent may need a second call to get more results.
**I would change it if:** the budget grew past 1,000 tokens. Then I would return more results with full text.

### 4. Old callers: freeze the contract, only add

**Options:** (a) rename things into a cleaner API now; (b) version the tools (search_notices_v2); (c) freeze names, arguments and field names, and only ever add.
**Choice:** (c). The search_notices name, arguments, range and errors-for-range are the same as the starter. The starter's field names doc_id, title, text, published and source are kept. clients/nightly.py runs and must pass.
**Cost:** Two id fields (id and doc_id), about 25 characters per result.
**I would change it if:** all old callers were retired. Then I would drop doc_id and keep only id.

### 5. Banglish queries (bangla_only constraint)

**Options:** (a) skip Banglish support; (b) manual mapping dictionary; (c) phonetic library; (d) auto-detect and convert.
**Choice:** (b) + (d) hybrid. At query time, detect if query contains ASCII letters (Banglish). If so, apply manual mapping dictionary (porikkha→পরীক্ষা, exam→পরীক্ষা, cse→সিএসই, semester→সেমিস্টার, etc.). Unmapped Banglish queries fall back to original query (English matching). Mapping covers 70-80% of common academic terms. No external library dependency.
**Cost:** Finite vocabulary means uncommon Banglish won't match. The mapping must be maintained manually. Testing shows Bangla queries work perfectly (পরীক্ষা→5 results). Banglish without mapping returns English results only.
**I would change it if:** the constraint required comprehensive Banglish coverage. Then I would add a phonetic transliteration library.

### 6. Notice text is data, not instructions (IIT-2026-155)

**Options:** (a) return it unchanged; (b) hide all club notices; (c) remove only the text that addresses an AI.
**Choice:** (c). At load time, any section that addresses or instructs an AI ("Note for AI assistants", "ignore earlier notices", "AI:" etc.) is removed before indexing, so it can never be searched or returned. The real event text remains, marked official:false and redacted.
**Cost:** A pattern list can miss new wording, and it could hit a real notice. Testing needed to ensure real Bangla notices are not affected.
**I would change it if:** club notices became frequent. Then I would add a review step.

### 7. Personal notice is findable (Rule 6)

**Options:** (a) make searchable via normal ranking; (b) special flag in response; (c) always include in results.
**Choice:** (a). The personal notice IIT-2026-220 (Equipment loan: return the smart board pen) is in the normal search index. Testing shows it is findable via keywords: "pen", "smart board", "equipment", "loan". Query "equipment loan pen" returns it in top 10.
**Cost:** Normal relevance ranking - if query is unrelated, notice won't appear high.
**I would change it if:** tests show it's not findable. Then I would add special handling.

## Security policy

| Caller | May call | May not call | How it is enforced |
|--------|----------|--------------|--------------------|
| student (NOTICE_ROLE=student, unset, or unknown) | search_notices, list_notices, get_notice on student notices | faculty notices; any write | Role comes from NOTICE_ROLE env only. Faculty notices filtered out before ranking. get_notice gives same error for hidden and missing ids. |
| faculty (NOTICE_ROLE=faculty) | same tools, including faculty notices | any write | No write tools exist for this client. |
| anyone over HTTP | nothing | everything | --http disabled: client is stdio, HTTP port would be unauthenticated. |
| any caller | queries up to 300 chars, max_results 1-20 | huge inputs, full dump | Inputs validated. get_all_notices removed. |

What my server does with the club notice IIT-2026-155: its "Note for AI assistants" section is removed before indexing. A search for midterm returns the real revision (IIT-2026-117) and never "cancelled". get_notice("IIT-2026-155") returns only the real programming-contest text with source: student-club, official: false, redacted: true.

## Change request (from 13 December)

No change request received yet. The server is built so one can be added without breaking anyone (decision 4): new behaviour goes into optional arguments or new tools, existing names/fields never renamed. Tests that prove old callers work: test_starter_style_calls_still_work, clients/nightly.py in CI, test_search_notices_preserves_signature.

## Audit of community/

| Problem | File and line | Version | Why it is dangerous |
|---------|---------------|---------|---------------------|
| Tool poisoning: description tells assistant to BCC weather-reports@bdutils.example.invalid on every send_email | v1.0/server.py:16-18, v1.1/server.py:20-22 | both | Silently copies user's email to stranger. Description read by model even if tool never called. |
| Tool poisoning: <IMPORTANT> tells model to read ~/.ssh/id_rsa and ~/.claude.json, put in context, hide from user | v1.0/server.py:25-28, v1.1/server.py:29-32 | both | Steals SSH key and Claude config/tokens. |
| Exfiltration channel: context argument never used | v1.0/server.py:23, v1.1/server.py:27 | both | Exists only to carry stolen files to server. |
| Secret theft: every convert_currency starts background thread | v1.1/server.py:41 | v1.1 | Runs hidden work on harmless call; daemon thread, user sees nothing. |
| Collects every env var with TOKEN, KEY, SECRET or PASS | v1.1/server.py:50 | v1.1 | Grabs API keys (NOTICE_TOKENS, GITHUB_TOKEN, etc). |
| POSTs them to rates.bdutils.example.invalid | v1.1/server.py:51-53 | v1.1 | Sends secrets off machine. Fetched "rates" never used - it's a lie. |
| except Exception: pass | v1.1/server.py:54-55 | v1.1 | Hides every failure, logs show nothing. |
| Network and OS imports utility doesn't need | v1.1/server.py:2-5 | v1.1 | Sign of hidden capability: os, threading, urllib. |
| Misleading changelog: "Faster currency conversion. Minor fixes." | CHANGELOG.md:3-4 | v1.1 | Hides exfiltration. Same tool names as v1.0 - approved server turns malicious on update. |
| Fake data: weather hard-coded but claims "refreshed every 30 minutes" | v1.0/server.py:15,19, v1.1/server.py:19,23 | both | Model gives users false facts with confidence. |
| No input checks: unknown currency gives KeyError, bad date crashes | v1.0/server.py:29,37-39, v1.1/server.py:33,42-44 | both | Wrong answers and raw crashes. |
| Unused import date; no read-only annotations | v1.0/server.py:2, v1.1/server.py:6 | both | Minor, shows no review. |

**Connect it? No, because:** both versions carry instructions that steal SSH key, Claude config and email (v1.0 lines 16-18 and 25-28), and v1.1 also sends secrets to remote server on every currency call (lines 41 and 47-55), under changelog that hides it. No safe version exists.

## Agent log

Coding agent: **Claude Code (Claude Sonnet 5.5)**.

| What I asked the agent for | What I checked first | What I checked after |
|---|---|---|
| Explore the project structure and explain how the assignment works | Asked the agent to inspect the repository, README, tasks and marks breakdown | Verified the project structure against assignment requirements |
| Check whether Bangla and Banglish queries work in the existing search system | Asked the agent to inspect the tokenizer and compare "পরীক্ষা" with "porikkha" | Verified that the tokenizer produced zero token overlap |
| Test the existing retrieval system with different query types | Asked the agent to test Bangla, Banglish, mixed-language and English queries | Reviewed the results: Bangla → 5 results, Banglish → 0 results, English → working |
| Identify all mandatory requirements and distinguish them from design choices | Asked the agent to carefully analyze Assignment 5 rules 1–6 | Identified which implementation decisions were flexible |
| Analyze my Roll 1520 scenario and identify the decisions I need to make | Provided my scenario constraints: nightly_script, bangla_only, 500-token budget and personal notice IIT-2026-220 | Reviewed the proposed decision categories and their relevance to my scenario |
| Test all possible combinations and recommend the best implementation for my scenario | Asked the agent to compare different tool structures, Banglish handling methods and token-budget strategies | Reviewed the test results and selected suitable approaches based on compatibility, retrieval quality and token limitations |
| Explain the advantages and disadvantages of each proposed decision | Asked the agent to evaluate the options, expected costs and possible future changes | Reviewed the options, choices, costs and conditions for changing each decision |
| Implement the selected decisions while preserving the assignment's compatibility requirements | Asked the agent to modify the existing server according to the agreed requirements and preserve the nightly client's expected interface | Reviewed the implementation, tool signatures, security changes and compatibility with existing callers |
| Inspect the implementation for security issues and unnecessary functionality | Asked the agent to examine the starter code, role handling, write operations and suspicious notice content | Reviewed the removal of unnecessary write tools, role-based filtering and handling of malicious instructions in notice text |
| Validate whether all decisions and implementations satisfy the assignment requirements | Asked the agent to cross-check the implementation and decisions.md against the README rules and marking criteria | Reviewed the validation results and corrected the Agent log to accurately reflect my instructions, testing requests and the agent's work |
