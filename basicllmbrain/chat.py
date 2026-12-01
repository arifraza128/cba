"""Interactive local chat interface for BasicLLMBrain (zero external AI/LLM APIs)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from brain.model import BasicLLMBrain
from brain.tokenizer import SimpleTokenizer
from brain.train import (
    DEFAULT_CORPUS_PATH,
    DEFAULT_VOCAB_PATH,
    DEFAULT_WEIGHTS_PATH,
    load_corpus,
    teach_brain,
    train_brain,
)


def load_or_train(
    weights_path: Path = DEFAULT_WEIGHTS_PATH,
    vocab_path: Path = DEFAULT_VOCAB_PATH,
    corpus_path: Path = DEFAULT_CORPUS_PATH,
) -> tuple[BasicLLMBrain, SimpleTokenizer]:
    if weights_path.exists() and vocab_path.exists():
        return BasicLLMBrain.load(weights_path), SimpleTokenizer.load(vocab_path)

    print("No trained brain weights found yet. Training BasicLLMBrain locally now...")
    model, tokenizer, _ = train_brain(
        corpus_path=corpus_path,
        weights_path=weights_path,
        vocab_path=vocab_path,
        verbose=True,
    )
    return model, tokenizer


def reply(
    model: BasicLLMBrain,
    tokenizer: SimpleTokenizer,
    prompt: str,
    temperature: float = 0.0,
    max_tokens: int = 40,
) -> str:
    prompt_ids = tokenizer.encode_prompt(prompt)
    output_ids = model.generate(
        prompt_ids=prompt_ids,
        max_new_tokens=max_tokens,
        eos_id=tokenizer.eos_id,
        temperature=temperature,
        top_k=8,
    )
    text = tokenizer.decode(output_ids, skip_special=True).strip()
    return text if text else "(I am still learning that topic — try /teach to train me!)"


def print_stats(model: BasicLLMBrain, tokenizer: SimpleTokenizer, corpus_path: Path) -> None:
    cfg = model.config
    num_examples = len(load_corpus(corpus_path))
    print("\n--- BasicLLMBrain Stats ---")
    print(f"Architecture : Decoder-Only Transformer (pure NumPy, 100% offline)")
    print(f"Parameters   : {model.num_parameters():,}")
    print(f"Layers       : {cfg.n_layers} | Heads: {cfg.n_heads} | d_model: {cfg.d_model} | d_ff: {cfg.d_ff}")
    print(f"Max Seq Len  : {cfg.max_seq_len}")
    print(f"Vocab Size   : {tokenizer.vocab_size}")
    print(f"Memory Pairs : {num_examples}")
    print("---------------------------\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Chat with BasicLLMBrain locally (no APIs).")
    parser.add_argument("--prompt", type=str, default=None, help="Run a single prompt and exit")
    parser.add_argument("--temp", type=float, default=0.0, help="Sampling temperature (0.0 = greedy)")
    parser.add_argument("--max-tokens", type=int, default=40, help="Maximum generated tokens")
    args = parser.parse_args()

    model, tokenizer = load_or_train()

    if args.prompt is not None:
        print(reply(model, tokenizer, args.prompt, temperature=args.temp, max_tokens=args.max_tokens))
        return

    temperature = args.temp
    print("=" * 60)
    print("BasicLLMBrain — Local Self-Contained Neural AI (No APIs)")
    print(f"Loaded {model.num_parameters():,} parameters | Vocab: {tokenizer.vocab_size} tokens")
    print("Commands: /teach <prompt> => <answer> | /stats | /temp <val> | /quit")
    print("=" * 60)

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue

        lower = user_input.lower()
        if lower in {"/quit", "/exit"}:
            print("Brain: Goodbye! My local weights remain saved on disk.")
            break

        if lower == "/stats":
            print_stats(model, tokenizer, DEFAULT_CORPUS_PATH)
            continue

        if lower == "/help":
            print("Commands:")
            print("  /teach <question> => <answer>  Teach a new response and update neural weights live")
            print("  /temp <0.0 - 1.5>              Set generation temperature (0.0 = deterministic)")
            print("  /stats                         Inspect architecture and parameter count")
            print("  /quit                          Exit chat")
            continue

        if lower.startswith("/temp"):
            parts = user_input.split()
            if len(parts) == 2:
                try:
                    temperature = max(0.0, float(parts[1]))
                    print(f"Temperature set to {temperature:.2f}")
                except ValueError:
                    print("Usage: /temp 0.0  (or 0.5 for more creative sampling)")
            else:
                print(f"Current temperature: {temperature:.2f} (usage: /temp 0.3)")
            continue

        if lower.startswith("/teach"):
            body = user_input[len("/teach") :].strip()
            if "=>" not in body:
                print("Usage: /teach <prompt> => <response>")
                continue
            new_prompt, new_response = [p.strip() for p in body.split("=>", 1)]
            if not new_prompt or not new_response:
                print("Both prompt and response must be non-empty.")
                continue
            print("Fine-tuning local neural weights...")
            loss = teach_brain(model, tokenizer, new_prompt, new_response)
            print(f"Learned! Updated weights saved (replay loss: {loss:.4f}).")
            continue

        answer = reply(model, tokenizer, user_input, temperature=temperature, max_tokens=args.max_tokens)
        print(f"Brain: {answer}")


if __name__ == "__main__":
    sys.exit(main())
