"""Tokenization study helpers (Week 4): script of a name and per-name token statistics."""

import unicodedata


def script_of(text: str) -> str:
    """Majority script of the letters in `text` (first word of the Unicode letter name)."""
    counts: dict[str, int] = {}
    for c in text:
        if c.isalpha():
            name = unicodedata.name(c, "").split()
            s = name[0] if name else "OTHER"
            s = "HAN" if s == "CJK" else s
            counts[s] = counts.get(s, 0) + 1
    return max(counts, key=counts.get) if counts else "NONE"


def token_stats(tok, text: str) -> dict:
    """Tokens for one string. `broken` counts tokens that are not valid text alone: byte-level
    pieces of a split character (decode to U+FFFD) for byte-BPE tokenizers, [UNK] for others."""
    ids = tok(text, add_special_tokens=False)["input_ids"]
    unk = getattr(tok, "unk_token_id", None)
    broken = sum(i == unk or "�" in tok.decode([i]) for i in ids)
    words = max(1, len(text.split()))
    return {
        "tokens": len(ids),
        "tokens_per_word": len(ids) / words,
        "broken": broken,
        "ids": tuple(ids),
    }
