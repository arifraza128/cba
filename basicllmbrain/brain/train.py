"""Offline training and live fine-tuning pipeline for BasicLLMBrain."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

from .model import AdamW, BasicLLMBrain, BrainConfig
from .tokenizer import SimpleTokenizer


ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CORPUS_PATH = ROOT_DIR / "data" / "corpus.json"
DEFAULT_WEIGHTS_DIR = ROOT_DIR / "weights"
DEFAULT_WEIGHTS_PATH = DEFAULT_WEIGHTS_DIR / "brain_weights.npz"
DEFAULT_VOCAB_PATH = DEFAULT_WEIGHTS_DIR / "vocab.json"


def load_corpus(corpus_path: Path = DEFAULT_CORPUS_PATH) -> List[Dict[str, str]]:
    data = json.loads(corpus_path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError(f"Corpus at {corpus_path} must be a non-empty JSON list.")
    return data


def save_corpus(pairs: List[Dict[str, str]], corpus_path: Path = DEFAULT_CORPUS_PATH) -> None:
    corpus_path.parent.mkdir(parents=True, exist_ok=True)
    corpus_path.write_text(json.dumps(pairs, indent=2), encoding="utf-8")


def prepare_batch(
    pairs: List[Dict[str, str]],
    tokenizer: SimpleTokenizer,
    max_seq_len: int,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Encode (prompt, response) pairs into padded (inputs, targets, response_loss_mask)."""
    encoded: List[List[int]] = []
    for item in pairs:
        seq = tokenizer.encode_pair(item["prompt"], item["response"])
        if len(seq) > max_seq_len + 1:
            seq = seq[: max_seq_len] + [tokenizer.eos_id]
        encoded.append(seq)

    max_len = max(len(s) for s in encoded) - 1
    max_len = max(1, min(max_len, max_seq_len))
    batch_size = len(encoded)

    x = np.full((batch_size, max_len), tokenizer.pad_id, dtype=np.int64)
    y = np.full((batch_size, max_len), tokenizer.pad_id, dtype=np.int64)
    mask = np.zeros((batch_size, max_len), dtype=np.float64)

    bot_id = tokenizer.bot_id
    for idx, seq in enumerate(encoded):
        inp = seq[:-1][:max_len]
        tgt = seq[1:][:max_len]
        length = len(inp)
        x[idx, :length] = inp
        y[idx, :length] = tgt

        # Compute loss on tokens predicted from <BOT> onward (the assistant response + <EOS>)
        if bot_id in inp:
            bot_pos = inp.index(bot_id)
            mask[idx, bot_pos:length] = 1.0
        else:
            mask[idx, :length] = 1.0

    return x, y, mask


def train_brain(
    corpus_path: Path = DEFAULT_CORPUS_PATH,
    weights_path: Path = DEFAULT_WEIGHTS_PATH,
    vocab_path: Path = DEFAULT_VOCAB_PATH,
    epochs: int = 120,
    batch_size: int = 32,
    lr: float = 8e-3,
    d_model: int = 64,
    n_heads: int = 4,
    n_layers: int = 2,
    d_ff: int = 128,
    max_seq_len: int = 64,
    seed: int = 42,
    verbose: bool = True,
) -> Tuple[BasicLLMBrain, SimpleTokenizer, List[float]]:
    """Train BasicLLMBrain completely from scratch on local CPU."""
    pairs = load_corpus(corpus_path)

    tokenizer = SimpleTokenizer()
    tokenizer.fit(item["prompt"] + " " + item["response"] for item in pairs)

    config = BrainConfig(
        vocab_size=tokenizer.vocab_size,
        d_model=d_model,
        n_heads=n_heads,
        n_layers=n_layers,
        d_ff=d_ff,
        max_seq_len=max_seq_len,
        seed=seed,
    )
    model = BasicLLMBrain(config)
    optimizer = AdamW(model.params, lr=lr, weight_decay=1e-2, max_grad_norm=1.0)
    rng = np.random.default_rng(seed)

    if verbose:
        print("=" * 60)
        print("Training BasicLLMBrain from scratch (100% local, zero APIs)")
        print(
            f"Examples: {len(pairs)} | Vocab: {tokenizer.vocab_size} | "
            f"Params: {model.num_parameters():,} | Layers: {n_layers} | Heads: {n_heads}"
        )
        print("=" * 60)

    start_time = time.perf_counter()
    loss_history: List[float] = []

    for epoch in range(1, epochs + 1):
        # Cosine learning rate decay down to 10% of initial lr
        progress = (epoch - 1) / max(1, epochs - 1)
        optimizer.lr = lr * (0.1 + 0.9 * 0.5 * (1.0 + np.cos(np.pi * progress)))

        indices = rng.permutation(len(pairs))
        epoch_losses: List[float] = []

        for start in range(0, len(pairs), batch_size):
            batch_pairs = [pairs[i] for i in indices[start : start + batch_size]]
            x, y, mask = prepare_batch(batch_pairs, tokenizer, config.max_seq_len)
            loss = model.compute_loss_and_grad(x, y, loss_mask=mask, pad_id=tokenizer.pad_id)
            optimizer.step(model.params, model.grads)
            epoch_losses.append(loss)

        mean_loss = float(np.mean(epoch_losses))
        loss_history.append(mean_loss)

        if verbose and (epoch == 1 or epoch % 20 == 0 or epoch == epochs):
            elapsed = time.perf_counter() - start_time
            print(
                f"Epoch {epoch:3d}/{epochs} | loss: {mean_loss:.4f} | lr: {optimizer.lr:.5f} | {elapsed:.1f}s",
                flush=True,
            )

    model.save(weights_path)
    tokenizer.save(vocab_path)

    if verbose:
        total_time = time.perf_counter() - start_time
        print("-" * 60)
        print(f"Saved weights -> {weights_path}")
        print(f"Saved vocab   -> {vocab_path}")
        print(f"Training completed in {total_time:.2f}s (final loss: {loss_history[-1]:.4f})")

    return model, tokenizer, loss_history


def teach_brain(
    model: BasicLLMBrain,
    tokenizer: SimpleTokenizer,
    prompt: str,
    response: str,
    corpus_path: Path = DEFAULT_CORPUS_PATH,
    weights_path: Path = DEFAULT_WEIGHTS_PATH,
    vocab_path: Path = DEFAULT_VOCAB_PATH,
    steps: int = 45,
    lr: float = 3e-3,
) -> float:
    """Teach the brain a new (prompt, response) pair live with replay to prevent forgetting."""
    pairs = load_corpus(corpus_path)

    # Update existing matching prompt or append a new pair
    normalized = prompt.strip().lower()
    updated = False
    for item in pairs:
        if item["prompt"].strip().lower() == normalized:
            item["response"] = response.strip()
            updated = True
            break
    if not updated:
        pairs.append({"prompt": prompt.strip(), "response": response.strip()})
    save_corpus(pairs, corpus_path)

    # Expand vocabulary & model matrices if unseen words appear
    added = tokenizer.add_text_to_vocab(prompt + " " + response)
    if added > 0:
        model.resize_vocab(tokenizer.vocab_size)

    optimizer = AdamW(model.params, lr=lr, weight_decay=5e-3, max_grad_norm=1.0)
    rng = np.random.default_rng()
    new_pair = {"prompt": prompt.strip(), "response": response.strip()}

    final_loss = 0.0
    for step in range(1, steps + 1):
        # Mix the new example (repeated twice for emphasis) with replay samples from memory
        replay_k = min(10, len(pairs))
        replay_idx = rng.choice(len(pairs), size=replay_k, replace=False)
        batch = [new_pair, new_pair] + [pairs[int(i)] for i in replay_idx]
        x, y, mask = prepare_batch(batch, tokenizer, model.config.max_seq_len)
        final_loss = model.compute_loss_and_grad(x, y, loss_mask=mask, pad_id=tokenizer.pad_id)
        optimizer.step(model.params, model.grads)

    model.save(weights_path)
    tokenizer.save(vocab_path)
    return final_loss


def main() -> None:
    parser = argparse.ArgumentParser(description="Train BasicLLMBrain locally from scratch.")
    parser.add_argument("--epochs", type=int, default=120, help="Number of training epochs")
    parser.add_argument("--batch-size", type=int, default=32, help="Mini-batch size")
    parser.add_argument("--lr", type=float, default=8e-3, help="Initial learning rate")
    parser.add_argument("--d-model", type=int, default=64, help="Embedding/hidden dimension")
    parser.add_argument("--n-heads", type=int, default=4, help="Number of attention heads")
    parser.add_argument("--n-layers", type=int, default=2, help="Number of Transformer layers")
    parser.add_argument("--d-ff", type=int, default=128, help="Feed-forward inner dimension")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    args = parser.parse_args()

    model, tokenizer, _ = train_brain(
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        d_model=args.d_model,
        n_heads=args.n_heads,
        n_layers=args.n_layers,
        d_ff=args.d_ff,
        seed=args.seed,
        verbose=True,
    )

    print("\nSample offline generations from trained weights:")
    for sample_prompt in ["hello", "who are you", "do you use an api", "what is self attention"]:
        ids = tokenizer.encode_prompt(sample_prompt)
        out_ids = model.generate(ids, max_new_tokens=32, eos_id=tokenizer.eos_id, temperature=0.0)
        print(f"  User:  {sample_prompt}")
        print(f"  Brain: {tokenizer.decode(out_ids)}")


if __name__ == "__main__":
    main()
