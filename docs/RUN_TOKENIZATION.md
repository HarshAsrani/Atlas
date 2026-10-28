# Run the tokenization study on your Mac (Week 4)

What it does and why: the encoder and the Qwen judge read names as tokens. This script counts tokens, split characters and `[UNK]` per script, measures how much the character-level attacks (homoglyph, zero-width, unicode-norm) inflate the token count, checks whether `normalize` restores the original tokens, and compares token inflation per attack with each system's recall drop on dev. It downloads two tokenizer files (a few MB each); no model weights, no GPU, no API key, no test data. About a minute.

**1. Update and install** (the `encoder` extra is the version-pinned one: transformers 5.20.2, torch 2.14 or newer)
```
git pull origin claude/serene-wright-hj8g4y && git lfs pull        # the OFAC XML is Git LFS
pip install -e ".[dev,encoder]"
```
If you only want this study, `pip install -e . "transformers==5.20.2"` is enough (no torch needed for tokenizers).

**2. Run it**
```
python scripts/tokenization_study.py
```
It prints how many names it took per script, then the token inflation for each attack and tokenizer. The tokenizers used: `Qwen/Qwen3.5-2B` (the judge) and `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (the encoder's base). Options: `--n-per-script 62`, `--judge-tokenizer`, `--encoder-tokenizer`, `--out`.

**3. Push the result**
```
git add data/results/tokenization.json
git commit -m "Tokenization study: dev results" && git push origin claude/serene-wright-hj8g4y
```

**What to check:** the printed script counts (up to 8 scripts, 62 names each; a script with fewer than 30 dev names is skipped); `env` in the JSON records the transformers version and tokenizers used. If a download fails, run `huggingface-cli login` or retry on another network. The script was tested end to end only with stand-in tokenizers, so send me the error if the first real run fails.
