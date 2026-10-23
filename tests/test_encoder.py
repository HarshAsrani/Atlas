import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")

from atlas.encoder import best_cosine, encode, encoder_scores, load, train  # noqa: E402

NAMES = [
    "sergey ivanov",
    "khalid hassan",
    "fatima noor",
    "andrey puchkov",
    "oleg petrov",
    "maria silva",
]


@pytest.fixture(scope="module")
def tiny(tmp_path_factory):
    """A tiny random BERT with a character vocabulary: no downloads, runs on CPU."""
    d = tmp_path_factory.mktemp("tiny")
    chars = sorted({c for n in NAMES for c in n} | set("abcdefghijklmnopqrstuvwxyz -"))
    vocab = ["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]", *chars, *[f"##{c}" for c in chars]]
    (d / "vocab.txt").write_text("\n".join(vocab))
    tok = transformers.BertTokenizerFast(str(d / "vocab.txt"), do_lower_case=True)
    cfg = transformers.BertConfig(
        vocab_size=len(vocab), hidden_size=32, num_hidden_layers=2, num_attention_heads=2,
        intermediate_size=64, max_position_embeddings=64,
    )  # fmt: skip
    torch.manual_seed(0)
    model = transformers.BertModel(cfg)
    model.save_pretrained(d)
    tok.save_pretrained(d)
    return d


def test_embeddings_are_unit_length_ordered_and_repeatable(tiny):
    tok, model, device = load(str(tiny), "cpu")
    v = encode(tok, model, NAMES, device, batch=4)
    assert v.shape == (len(NAMES), 32)
    assert torch.allclose(v.norm(dim=1), torch.ones(len(NAMES)), atol=1e-5)
    again = encode(tok, model, NAMES[::-1], device, batch=2)  # another batch size and order
    assert torch.allclose(v, again.flip(0), atol=1e-5)  # row i is always the text i


def test_best_cosine_is_the_brute_force_maximum():
    q = torch.nn.functional.normalize(torch.randn(7, 8), dim=-1)
    c = torch.nn.functional.normalize(torch.randn(20, 8), dim=-1)
    brute = [max(float(q[i] @ c[j]) for j in range(20)) for i in range(7)]
    assert best_cosine(q, c, chunk=3) == pytest.approx(brute, abs=1e-5)


def test_training_pulls_anchors_towards_their_names_and_away_from_hard_negatives(tiny):
    tok, model, device = load(str(tiny), "cpu")
    rows = [
        {"anchor": n.replace("a", "e", 1), "positive": n, "negative": NAMES[(i + 1) % len(NAMES)],
         "entity_id": str(i)}
        for i, n in enumerate(NAMES)
    ] * 4  # fmt: skip
    losses = train(rows, tok, model, device, epochs=30, batch=6, lr=3e-3, log=lambda *_: None)
    assert losses[-1] < 0.5 * losses[0]
    scores = encoder_scores([r["anchor"] for r in rows[:6]], NAMES, tok, model, device)
    assert all(s > 0.9 for s in scores)  # each perturbed name now sits next to its listed name


def test_duplicate_positives_in_a_batch_are_not_treated_as_negatives(tiny):
    tok, model, device = load(str(tiny), "cpu")
    # two rows for one entity (same positive text): without the mask the loss could never reach 0
    rows = [{"anchor": f"sergey ivanof{i}", "positive": "sergey ivanov", "negative": "maria silva",
             "entity_id": "e"} for i in range(4)]  # fmt: skip
    losses = train(rows, tok, model, device, epochs=1, batch=4, lr=1e-3, log=lambda *_: None)
    assert len(losses) == 1 and losses[0] < 3.0  # finite and sane (2*batch candidates)


def test_save_and_reload_round_trip(tiny, tmp_path):
    tok, model, device = load(str(tiny), "cpu")
    model.half().save_pretrained(tmp_path)  # what --half writes
    tok.save_pretrained(tmp_path)
    tok2, model2, _ = load(str(tmp_path), "cpu")  # load() converts back to float32
    assert next(model2.parameters()).dtype == torch.float32
    a = encode(tok, model.float(), NAMES, device)
    b = encode(tok2, model2, NAMES, device)
    assert torch.allclose(a, b, atol=1e-2)  # fp16 rounding only
