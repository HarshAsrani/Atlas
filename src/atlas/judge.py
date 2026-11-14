"""Judge baselines (2 and 3): an LLM reads (query, candidate listed name) and says Yes or No.

The judge works the encoder's shortlist, as the routed system will: the encoder retrieves the
k best listed strings per query, the judge scores each (query, candidate) pair, and the query's
score is its best pair score (D-019). The pair score is the log-odds of "same entity" read at
the answer token, logit(Yes) - logit(No) (D-015); no sampling, no verbalised confidence.
Local models need `pip install -e ".[encoder]"`; imported lazily.
"""

SYSTEM = (
    "You are a sanctions-screening analyst. You compare a name seen in a payment or onboarding "
    "record with a name on a sanctions list."
)
USER = (
    "Screened name: {query}\n"
    "Listed name: {listed}\n\n"
    "Could the screened name be the listed person or organization written differently "
    "(spelling variant, transliteration, typo, abbreviation, reordering, missing or extra "
    "words, a disguised or altered character)? If the two names clearly refer to different "
    "entities, answer No. Answer with one word: Yes or No."
)


def messages(query: str, listed: str) -> list[dict]:
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": USER.format(query=query, listed=listed)},
    ]


def top_candidates(query_vecs, list_vecs, k: int = 5, chunk: int = 1024):
    """For each query vector, [(list index, cosine)] for the k most similar list vectors."""
    out = []
    for i in range(0, len(query_vecs), chunk):
        vals, idx = (query_vecs[i : i + chunk] @ list_vecs.T).topk(k, dim=1)
        out += [
            list(zip(r.tolist(), v.tolist(), strict=True)) for r, v in zip(idx, vals, strict=True)
        ]
    return out


def best_per_query(pairs: list[tuple[str, float]]) -> dict[str, float]:
    """(query id, pair score) -> the highest pair score per query id."""
    best: dict[str, float] = {}
    for qid, s in pairs:
        if qid not in best or s > best[qid]:
            best[qid] = s
    return best


def load_local(
    path: str, device: str | None = None, adapter: str | None = None, revision: str | None = None
):
    """(tokenizer, causal LM, device); bfloat16 on GPU, float32 on CPU."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    from atlas.encoder import pick_device

    device = device or pick_device()
    tok = AutoTokenizer.from_pretrained(path, padding_side="left", revision=revision)
    dtype = torch.float32 if device == "cpu" else torch.bfloat16
    model = (
        AutoModelForCausalLM.from_pretrained(path, dtype=dtype, revision=revision).to(device).eval()
    )
    if adapter:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, adapter).to(device).eval()
    return tok, model, device


def yes_no_ids(tok) -> tuple[int, int]:
    ids = [tok.encode(w, add_special_tokens=False) for w in ("Yes", "No")]
    assert all(len(i) == 1 for i in ids), "Yes/No must be single tokens"
    return ids[0][0], ids[1][0]


def prompts(tok, pairs: list[tuple[str, str]]) -> list[str]:
    return [
        tok.apply_chat_template(
            messages(q, c), tokenize=False, add_generation_prompt=True, enable_thinking=False
        )
        for q, c in pairs
    ]


def local_scores(pairs: list[tuple[str, str]], tok, model, device: str, batch: int = 16):
    """logit(Yes) - logit(No) at the first answer token, for each (query, listed) pair.

    Pairs are sorted by prompt length so a batch pads little, and padded to a multiple of 16
    tokens so the GPU sees few distinct shapes (new shapes cost kernel tuning and allocation).
    """
    import torch

    yes, no = yes_no_ids(tok)
    texts = prompts(tok, pairs)
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    base = model.get_base_model() if hasattr(model, "get_base_model") else model
    out = [0.0] * len(texts)
    for i in range(0, len(order), batch):
        idx = order[i : i + batch]
        enc = tok(
            [texts[j] for j in idx], return_tensors="pt", padding=True, pad_to_multiple_of=16
        ).to(device)
        with torch.no_grad():
            h = base.model(**enc).last_hidden_state[:, -1].float()  # last token only
            w = base.lm_head.weight[[yes, no]].float()  # fp32 dot: bf16 logits sit on a 0.125 grid
            logits = h @ w.T
        for j, v in zip(idx, (logits[:, 0] - logits[:, 1]).tolist(), strict=True):
            out[j] = v
    return out
