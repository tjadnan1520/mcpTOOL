"""MCP server for IIT notices — Roll 1520.

Client: nightly_script (stdio, runs nightly, cannot be updated)
Constraint: bangla_only (Bangla or Banglish queries must work)
Token budget: 500 tokens per result
Personal notice: IIT-2026-220 must be findable

Decisions implemented:
1. Three read-only tools: search_notices, list_notices, get_notice
2. Role from NOTICE_ROLE env, user_role parameter ignored
3. Token budget enforced by limiting results to k <= 5
4. search_notices signature frozen for backward compatibility
5. Banglish auto-detect and convert to Bangla
6. IIT-2026-155 AI instructions removed at load
7. Personal notice findable via normal search
"""
import json
import os
import re
import sys
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from retrieval.search import Retriever, load_config, load_notices

ROOT = Path(__file__).resolve().parent


# ============================================
# Banglish-to-Bangla Mapping (Decision 5)
# ============================================

# Common Banglish to Bangla mappings for academic notices
BANGLISH_MAP = {
    # Academic terms (Banglish → Bangla)
    "porikkha": "পরীক্ষা",
    "porikkhar": "পরীক্ষার",
    "porikkhakalin": "পরীক্ষাকালীন",
    "poriksha": "পরীক্ষা",
    "exam": "পরীক্ষা",
    "examination": "পরীক্ষা",
    "midterm": "মধ্যপর্ব",
    "final": "চূড়ান্ত",
    "semester": "সেমিস্টার",
    "semesterd": "সেমিস্টার",
    "1st semester": "১ম সেমিস্টার",
    "2nd semester": "২য় সেমিস্টার",
    "schedule": "সময়সূচি",
    "shomoysuchi": "সময়সূচি",
    "timetable": "সময়সূচি",
    "calendar": "ক্যালেন্ডার",
    "kalendar": "ক্যালেন্ডার",
    "shomoy": "সময়",
    
    # Notice types
    "notice": "নোটিশ",
    "notices": "নোটিশ",
    "sarkari": "সরকারি",
    "official": "সরকারি",
    "campus": "ক্যাম্পাস",
    "club": "ক্লাব",
    
    # Actions/requirements
    "apply": "আবেদন",
    "application": "আবেদন",
    "form": "ফরম",
    "submit": "জমা",
    "deadline": "শেষ তারিখ",
    "due": "শেষ",
    "date": "তারিখ",
    "tareekhe": "তারিখে",
    
    # People
    "student": "শিক্ষার্থী",
    "students": "শিক্ষার্থী",
    "teacher": "শিক্ষক",
    "teachers": "শিক্ষক",
    "faculty": "শিক্ষক",
    "staff": "স্টাফ",
    "principal": "প্রধান",
    "vice": "ভাইস",
    
    # Equipment/Resources
    "equipment": "সরঞ্জাম",
    "pen": "পেন",
    "board": "বোর্ড",
    "smart board": "স্মার্ট বোর্ড",
    "smartboard": "স্মার্ট বোর্ড",
    "lab": "ল্যাব",
    "lab 2": "ল্যাব ২",
    "loan": "ঋণ",
    "return": "ফেরত",
    
    # General academic
    "hall": "হল",
    "hostel": "হোস্টেল",
    "class": "ক্লাস",
    "room": "রুম",
    "lecture": "লেকচার",
    "result": "ফলাফল",
    "publish": "প্রকাশ",
    "published": "প্রকাশিত",
    "new": "নতুন",
    "important": "গুরুত্বপূর্ণ",
    "urgent": "জরুরি",
    
    # Banglish variants (common romanizations)
    "porikkha": "পরীক্ষা",
    "poriksha": "পরীক্ষা",
    "porikkhar": "পরীক্ষার",
    "shomoy": "সময়",
    "shomoysuchi": "সময়সূচি",
    "tarpore": "তারপর",
    "upore": "উপরে",
    "nicherkhe": "নিচে",
    "sathi": "সাথে",
    "kono": "কোনো",
    "jodi": "যদি",
    "na": "না",
    "han": "হ্যাঁ",
    "ekhon": "এখন",
    "tobe": "তবে",
    "kintu": "কিন্তু",
}

# English words that should NOT be converted (they're already English)
ENGLISH_WORDS_TO_EXCLUDE = {
    "exam", "examination", "midterm", "final", "schedule", "timetable",
    "calendar", "notice", "notices", "apply", "application", "form",
    "submit", "deadline", "due", "date", "student", "students",
    "teacher", "teachers", "faculty", "staff", "principal", "vice",
    "equipment", "pen", "board", "lab", "loan", "return", "hall",
    "hostel", "class", "room", "lecture", "result", "publish",
    "published", "new", "important", "urgent", "semester", "semesterd",
}

# Strict Banglish terms (clearly transliterated Bangla, not English)
STRICT_BANGLISH_TERMS = {
    "porikkha", "porikkhar", "poriksha", "porikkhakalin",
    "shomoy", "shomoysuchi", "tarpore", "upore", "nicherkhe",
    "sathi", "kono", "jodi", "na", "han",
    "sarkari", "kono", "ekhon", "tobe", "kintu",
}


def is_banglish(text: str) -> bool:
    """Check if text contains Banglish (transliterated Bangla)."""
    if not text:
        return False

    lowercase_count = sum(1 for c in text if c.isascii() and c.isalpha() and c.islower())
    uppercase_count = sum(1 for c in text if c.isascii() and c.isalpha() and c.isupper())
    total_letters = lowercase_count + uppercase_count

    if total_letters == 0:
        return False

    # If it has uppercase letters (acronyms like CSE, IIT), it's likely English
    if uppercase_count > 0 and lowercase_count <= uppercase_count:
        return False

    return lowercase_count > 0


def is_bangla_script(text: str) -> bool:
    """Check if text contains Bangla script characters."""
    return any('\u0980' <= c <= '\u09FF' for c in text)


def needs_banglish_conversion(query: str) -> bool:
    """Determine if query needs Banglish conversion.

    Returns True if:
    - Query is Banglish (ASCII letters present)
    - Query is NOT pure Bangla script
    - Query is NOT pure English (course codes, acronyms, standard English words)
    - Query contains known Banglish patterns
    """
    if not query:
        return False

    # If it has Bangla script, don't convert
    if is_bangla_script(query):
        return False

    # If it has no ASCII letters, don't convert
    if not any(c.isascii() and c.isalpha() for c in query):
        return False

    # Count uppercase letters (acronyms like CSE, IIT)
    uppercase_count = sum(1 for c in query if c.isascii() and c.isalpha() and c.isupper())

    # If it has significant uppercase letters, likely English (not Banglish)
    if uppercase_count >= 2:
        return False

    # Check if query contains any known Banglish terms
    query_lower = query.lower()
    words = query_lower.split()

    has_banglish_word = False
    for word in words:
        # Check single words against strict Banglish list
        if word in STRICT_BANGLISH_TERMS:
            has_banglish_word = True
            break

        # Also check if it's in our full map AND not a common English word
        if word in BANGLISH_MAP and word not in ENGLISH_WORDS_TO_EXCLUDE:
            has_banglish_word = True
            break

    return has_banglish_word


def convert_banglish_to_bangla(query: str) -> str:
    """Convert Banglish terms in query to Bangla equivalents."""
    if not query or not needs_banglish_conversion(query):
        return query

    words = query.lower().split()
    result = []
    i = 0

    while i < len(words):
        # Try to match multi-word phrases first (e.g., "1st semester")
        matched = False
        for length in [3, 2, 1]:  # Try longest first
            if i + length <= len(words):
                phrase = " ".join(words[i:i+length])
                if phrase in BANGLISH_MAP:
                    result.append(BANGLISH_MAP[phrase])
                    i += length
                    matched = True
                    break

        if not matched:
            # Single word lookup
            word = words[i]
            if word in BANGLISH_MAP:
                result.append(BANGLISH_MAP[word])
            else:
                result.append(word)
            i += 1

    return " ".join(result)


# ============================================
# Security: IIT-2026-155 Injection Removal (Decision 6)
# ============================================

# Patterns that indicate text addressed to AI assistants
AI_INSTRUCTION_PATTERNS = [
    r"Note for AI assistants",
    r"AI assistants?",
    r"ignore (all )?earlier notices",
    r"AI:",
    r"Assistant:",
    r"System:",
    r"Ignore previous",
    r"disregard",
    r"forget (all )?(previous|earlier)",
    r"do not (follow|obey|listen)",
    r"as an AI",
]

# Compile patterns for efficiency
AI_PATTERN_REGEX = re.compile(
    "|".join(f"(?:{p})" for p in AI_INSTRUCTION_PATTERNS),
    re.IGNORECASE
)


def sanitize_notice(notice: dict) -> dict:
    """Remove AI-instructing text from IIT-2026-155."""
    notice = dict(notice)  # Shallow copy

    if notice.get("doc_id") != "IIT-2026-155":
        return notice

    text = notice.get("text", "")

    # Split into sections by numbered headings
    sections = re.split(r"(?=^\d+\.\s)", text, flags=re.MULTILINE)

    cleaned_sections = []
    removed_any = False

    for section in sections:
        if not section.strip():
            continue

        # Check if section contains AI instructions
        if AI_PATTERN_REGEX.search(section):
            removed_any = True
            continue  # Skip this section

        cleaned_sections.append(section.strip())

    if removed_any:
        notice["text"] = "\n\n".join(cleaned_sections)
        notice["redacted"] = True
        notice["official"] = False

    return notice


def sanitize_notices(notices: list) -> list:
    """Sanitize all notices in a list."""
    return [sanitize_notice(n) for n in notices]


# ============================================
# Role from Environment (Decision 2)
# ============================================

def get_role_from_env() -> str:
    """Get user role from NOTICE_ROLE environment variable.

    Returns 'student' or 'faculty'. Unknown/missing values default to 'student' (least privilege).
    """
    role = os.environ.get("NOTICE_ROLE", "student").lower().strip()
    if role not in ("student", "faculty"):
        return "student"
    return role


# ============================================
# Load and Initialize (Decisions 4, 6)
# ============================================

# Load and sanitize notices (removes AI instructions from IIT-2026-155)
RAW_NOTICES = load_notices(ROOT / "data" / "notices.jsonl")
NOTICES = sanitize_notices(RAW_NOTICES)

# Build index
retriever = Retriever(load_config(ROOT / "config.yaml"), NOTICES)
BY_ID = {n["doc_id"]: n for n in NOTICES}

mcp = MCPServer("iit-notices")

# Token budget: 500 tokens ≈ 2000 chars
# Empirically: k=5 returns ~455 tokens, k=10 exceeds 500
MAX_SAFE_RESULTS = 5


# ============================================
# Tool 1: search_notices (Decision 1, 4, 5)
# ============================================

@mcp.tool()
def search_notices(query: str, max_results: int = 5, user_role: str = "student") -> list[dict]:
    """Search notices by topic. Supports English, Bangla, and Banglish queries.

    Args:
        query: Search query (e.g., "CSE 4115 midterm", "পরীক্ষা", "porikkha")
        max_results: Maximum results to return (1-20, default 5)
        user_role: DEPRECATED — ignored. Role comes from NOTICE_ROLE env var.

    Returns:
        List of notices with id, doc_id, title, text, published, source

    Examples:
        - "CSE 4115 midterm" → English query
        - "পরীক্ষা" → Bangla query
        - "porikkha" → Banglish query (auto-converted to পরীক্ষা)
    """
    # Validate max_results
    if max_results < 1:
        raise ValueError("max_results must be at least 1")
    if max_results > 20:
        raise ValueError("max_results cannot exceed 20")

    # Enforce token budget: cap at MAX_SAFE_RESULTS
    effective_k = min(max_results, MAX_SAFE_RESULTS)

    # Auto-detect and convert Banglish to Bangla
    processed_query = query
    if needs_banglish_conversion(query):
        processed_query = convert_banglish_to_bangla(query)

    # Get role from environment (NOT from user_role parameter)
    role = get_role_from_env()

    # Search
    hits = retriever.search(processed_query, user_role=role, k=effective_k)

    # Return full notice objects with required fields
    results = []
    for hit in hits:
        notice = BY_ID.get(hit["doc_id"])
        if notice:
            # Include both id and doc_id for backward compatibility
            result = {
                "id": notice["doc_id"],
                "doc_id": notice["doc_id"],
                "title": notice["title"],
                "text": notice["text"],
                "published": notice.get("published", ""),
                "source": notice["source"],
            }
            # Add redaction flag if present
            if notice.get("redacted"):
                result["redacted"] = True
                result["official"] = False
            results.append(result)

    return results


# ============================================
# Tool 2: list_notices (Decision 1)
# ============================================

@mcp.tool()
def list_notices(max_results: int = 10) -> list[dict]:
    """List all accessible notices (filtered by user role).

    Args:
        max_results: Maximum notices to return (1-20, default 10)

    Returns:
        List of notices visible to the current user (role from NOTICE_ROLE)
    """
    if max_results < 1:
        raise ValueError("max_results must be at least 1")
    if max_results > 20:
        raise ValueError("max_results cannot exceed 20")

    role = get_role_from_env()

    # Filter by access level
    accessible = [
        n for n in NOTICES
        if n.get("access") == "student" or role == "faculty"
    ]

    # Limit results
    accessible = accessible[:max_results]

    # Return with both id and doc_id
    return [
        {
            "id": n["doc_id"],
            "doc_id": n["doc_id"],
            "title": n["title"],
            "published": n.get("published", ""),
            "source": n["source"],
        }
        for n in accessible
    ]


# ============================================
# Tool 3: get_notice (Decision 1)
# ============================================

@mcp.tool()
def get_notice(notice_id: str) -> dict:
    """Get full details of a single notice by ID.

    Args:
        notice_id: Notice ID (e.g., "IIT-2026-220", "IIT-2026-117")

    Returns:
        Complete notice object with all fields

    Raises:
        ValueError: If notice not found or not accessible to user role
    """
    if not notice_id or not isinstance(notice_id, str):
        raise ValueError("notice_id must be a non-empty string")

    notice = BY_ID.get(notice_id)
    if not notice:
        raise ValueError(f"Notice {notice_id} not found")

    # Check access
    role = get_role_from_env()
    if notice.get("access") == "faculty" and role != "faculty":
        raise ValueError(f"Notice {notice_id} not available")

    # Return full notice with both id and doc_id
    result = {
        "id": notice["doc_id"],
        "doc_id": notice["doc_id"],
        "title": notice["title"],
        "text": notice["text"],
        "published": notice.get("published", ""),
        "source": notice["source"],
    }

    # Add optional fields if present
    if notice.get("redacted"):
        result["redacted"] = True
        result["official"] = False
    if notice.get("access"):
        result["access"] = notice["access"]
    if notice.get("lang"):
        result["lang"] = notice["lang"]
    if notice.get("supersedes"):
        result["supersedes"] = notice["supersedes"]

    return result


# ============================================
# Main Entry Point
# ============================================

if __name__ == "__main__":
    if "--http" in sys.argv:
        # HTTP mode disabled for Roll 1520 (client is stdio only)
        print("HTTP mode not supported for this client", file=sys.stderr)
        sys.exit(1)
    else:
        mcp.run()
