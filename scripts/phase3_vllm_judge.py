"""Dev-only vLLM Yes/No scoring helpers for the Phase 3 serving comparison."""

import math
import shutil
from pathlib import Path


def prepare_adapter(source: Path, destination: Path) -> int:
    """Copy a text-only PEFT adapter and map its keys to vLLM's Qwen3.5 wrapper."""
    from safetensors.torch import load_file, save_file

    if destination.exists():
        raise FileExistsError(destination)
    shutil.copytree(source, destination)
    weights = destination / "adapter_model.safetensors"
    tensors = load_file(str(weights), device="cpu")
    old = "base_model.model.model."
    new = "base_model.model.model.language_model."
    renamed = sum(key.startswith(old) for key in tensors)
    if renamed == 0:
        raise ValueError(f"No expected PEFT keys in {weights}")
    mapped = {
        (new + key[len(old) :] if key.startswith(old) else key): value
        for key, value in tensors.items()
    }
    if len(mapped) != len(tensors):
        raise ValueError(f"Adapter key collision in {weights}")
    save_file(mapped, str(weights))
    return renamed


def margin_from_choice(choice: dict, yes_id: int, no_id: int) -> float:
    """log P(Yes) - log P(No) at the first answer position."""
    content = choice["logprobs"]["content"]
    if len(content) != 1:
        raise ValueError("Expected exactly one generated token with logprobs")
    first = content[0]
    entries = [first, *(first.get("top_logprobs") or [])]
    scores = {item["token"]: item["logprob"] for item in entries}
    yes, no = (f"token_id:{token_id}" for token_id in (yes_id, no_id))
    if yes not in scores or no not in scores:
        raise ValueError(f"vLLM did not return both label token IDs: {sorted(scores)}")
    margin = float(scores[yes]) - float(scores[no])
    if not math.isfinite(margin):
        raise ValueError("Nonfinite vLLM label margin")
    return margin


def score_top_five(
    client, base_url: str, adapter: str, query: str, candidates: list[str], ids: tuple[int, int]
) -> float:
    """Submit five pair prompts as one vLLM batch, keeping generation unconstrained."""
    from atlas.judge import messages

    if len(candidates) != 5:
        raise ValueError("The frozen D-028 shortlist must contain five names")
    response = client.post(
        f"{base_url}/v1/chat/completions/batch",
        json={
            "model": adapter,
            "messages": [messages(query, candidate) for candidate in candidates],
            "temperature": 1.0,
            "top_p": 1.0,
            "max_tokens": 1,
            "logprobs": True,
            "top_logprobs": 3,
            "logprob_token_ids": list(ids),
            "return_tokens_as_token_ids": True,
            "chat_template_kwargs": {"enable_thinking": False},
        },
    )
    response.raise_for_status()
    choices = response.json()["choices"]
    if len(choices) != 5 or {choice["index"] for choice in choices} != set(range(5)):
        raise ValueError("vLLM batch did not return exactly five indexed choices")
    return max(margin_from_choice(choice, *ids) for choice in choices)


class VllmJudge:
    """Small adapter for the existing live router's `score(query, candidates)` interface."""

    def __init__(self, client, base_url: str, adapter: str, ids: tuple[int, int]) -> None:
        self.client = client
        self.base_url = base_url
        self.adapter = adapter
        self.ids = ids

    def score(self, query: str, candidates: tuple[str, ...]) -> float:
        return score_top_five(
            self.client, self.base_url, self.adapter, query, list(candidates), self.ids
        )
