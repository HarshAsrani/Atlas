"""Baseline 1 helpers: a bi-encoder (BERT-style) that embeds names; a query's score is its best
cosine similarity to any listed string. Needs `pip install -e ".[encoder]"` (torch, transformers);
imported lazily so the rest of the package does not.

Mean pooling over tokens, L2-normalized, the same as the sentence-transformers model it starts
from (paraphrase-multilingual-MiniLM-L12-v2), so the base model needs no changes to be fine-tuned.
"""

DEFAULT_BASE = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def pick_device() -> str:
    import torch

    if torch.backends.mps.is_available():
        return "mps"
    return "cuda" if torch.cuda.is_available() else "cpu"


def load(path: str, device: str | None = None):
    """(tokenizer, model, device) from a local directory or a Hugging Face model id."""
    from transformers import AutoModel, AutoTokenizer

    device = device or pick_device()
    tok = AutoTokenizer.from_pretrained(path)
    model = (
        AutoModel.from_pretrained(path).float().to(device).eval()
    )  # .float(): weights may be fp16
    return tok, model, device


def mean_pool(hidden, mask):
    """Average the token vectors, ignoring padding."""
    m = mask.unsqueeze(-1).to(hidden.dtype)
    return (hidden * m).sum(1) / m.sum(1).clamp(min=1e-9)


def embed_batch(tok, model, texts: list[str], device: str, max_len: int = 48):
    """L2-normalized embeddings for one batch (with gradients if the model is in train mode)."""
    import torch.nn.functional as F

    enc = tok(texts, padding=True, truncation=True, max_length=max_len, return_tensors="pt")
    enc = {k: v.to(device) for k, v in enc.items()}
    out = model(
        **{k: v for k, v in enc.items() if k in ("input_ids", "attention_mask", "token_type_ids")}
    )
    return F.normalize(mean_pool(out.last_hidden_state, enc["attention_mask"]), dim=-1)


def encode(tok, model, texts: list[str], device: str, batch: int = 256, max_len: int = 48):
    """Embeddings for many texts as a CPU float32 tensor, in the order given."""
    import torch

    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))  # similar lengths pad less
    out = torch.empty(len(texts), model.config.hidden_size)
    with torch.no_grad():
        for i in range(0, len(order), batch):
            idx = order[i : i + batch]
            out[idx] = (
                embed_batch(tok, model, [texts[j] for j in idx], device, max_len).float().cpu()
            )
    return out


def best_cosine(query_vecs, list_vecs, chunk: int = 1024) -> list[float]:
    """For each query vector, the highest cosine similarity to any list vector."""
    out: list[float] = []
    for i in range(0, len(query_vecs), chunk):
        out += (query_vecs[i : i + chunk] @ list_vecs.T).max(dim=1).values.tolist()
    return out


def encoder_scores(
    queries: list[str], list_texts: list[str], tok, model, device: str, list_vecs=None
):
    """Best-cosine score of each query against `list_texts`; pass `list_vecs` to reuse them."""
    if list_vecs is None:
        list_vecs = encode(tok, model, list_texts, device)
    return best_cosine(encode(tok, model, queries, device), list_vecs)


def train(
    rows,
    tok,
    model,
    device,
    epochs=2,
    batch=128,
    lr=2e-5,
    seed=0,
    max_len=48,
    scale=20.0,
    log=print,
):
    """Fine-tune with a contrastive loss. `rows` are dicts with anchor, positive, negative.

    Each anchor must rank its own positive above every other positive and every hard negative in
    the batch (cross-entropy over `scale * cosine`). A candidate whose text equals the anchor's
    positive (another row of the same entity, or a negative that is the same name) is masked out:
    it would be a false negative. Returns the loss per step. A trailing partial batch is dropped.
    """
    import random

    import torch
    import torch.nn.functional as F
    from transformers import get_linear_schedule_with_warmup

    torch.manual_seed(seed)
    rng = random.Random(seed)
    model.train()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    per_epoch = len(rows) // batch
    total = epochs * per_epoch
    sched = get_linear_schedule_with_warmup(opt, int(0.1 * total), total)
    losses = []
    for epoch in range(epochs):
        order = list(range(len(rows)))
        rng.shuffle(order)
        for b in range(per_epoch):
            chunk = [rows[i] for i in order[b * batch : (b + 1) * batch]]
            pos = [r["positive"] for r in chunk]
            texts = pos + [r["negative"] for r in chunk]
            a = embed_batch(tok, model, [r["anchor"] for r in chunk], device, max_len)
            c = embed_batch(tok, model, texts, device, max_len)
            logits = scale * (a @ c.T)  # batch x 2*batch: the positives, then the hard negatives
            clash = torch.tensor(
                [[texts[k] == pos[i] and k != i for k in range(len(texts))] for i in range(batch)],
                device=device,
            )
            loss = F.cross_entropy(
                logits.masked_fill(clash, -1e4), torch.arange(batch, device=device)
            )
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            opt.zero_grad()
            losses.append(loss.item())
            if len(losses) % 50 == 0 or len(losses) == total:
                recent = sum(losses[-50:]) / len(losses[-50:])
                log(f"epoch {epoch + 1}/{epochs} step {len(losses)}/{total} loss {recent:.4f}")
    model.eval()
    return losses
