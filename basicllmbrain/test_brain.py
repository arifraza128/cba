"""Verification suite for BasicLLMBrain: gradient checks, persistence, and live learning."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np

from brain.model import AdamW, BasicLLMBrain, BrainConfig
from brain.tokenizer import SimpleTokenizer
from brain.train import prepare_batch, teach_brain, train_brain


def test_numerical_gradients() -> None:
    """Verify exact analytical backprop matches central finite differences on all params."""
    cfg = BrainConfig(vocab_size=12, d_model=8, n_heads=2, n_layers=2, d_ff=16, max_seq_len=8, seed=7)
    model = BasicLLMBrain(cfg)
    # Use larger random weights in the grad check so gradients are O(1e-2..1e-1)
    # rather than O(1e-6) near float64 finite-difference noise floor.
    rng = np.random.default_rng(123)
    for k, p in model.params.items():
        if p.ndim >= 2:
            model.params[k] = rng.normal(0.0, 0.25, size=p.shape)

    x = rng.integers(1, cfg.vocab_size, size=(2, 5), dtype=np.int64)
    y = rng.integers(1, cfg.vocab_size, size=(2, 5), dtype=np.int64)
    mask = np.array([[0.0, 0.0, 1.0, 1.0, 1.0], [0.0, 1.0, 1.0, 1.0, 0.0]], dtype=np.float64)

    model.compute_loss_and_grad(x, y, loss_mask=mask)
    analytic_grads = {k: v.copy() for k, v in model.grads.items()}

    eps = 1e-6
    max_rel_err = 0.0
    for name, param in model.params.items():
        # Sample up to 6 entries per parameter tensor for thorough yet fast checks
        flat_size = param.size
        indices = rng.choice(flat_size, size=min(6, flat_size), replace=False)
        for flat_idx in indices:
            idx = np.unravel_index(int(flat_idx), param.shape)
            orig = float(param[idx])

            param[idx] = orig + eps
            loss_plus = model.compute_loss_and_grad(x, y, loss_mask=mask)
            param[idx] = orig - eps
            loss_minus = model.compute_loss_and_grad(x, y, loss_mask=mask)
            param[idx] = orig

            num_grad = (loss_plus - loss_minus) / (2.0 * eps)
            ana_grad = float(analytic_grads[name][idx])
            abs_err = abs(num_grad - ana_grad)
            rel_err = abs_err / max(1e-7, abs(num_grad) + abs(ana_grad))
            if abs_err > 1e-8:
                max_rel_err = max(max_rel_err, rel_err)
            assert np.isclose(ana_grad, num_grad, rtol=1e-5, atol=1e-8), (
                f"Gradient mismatch in {name}{idx}: analytic={ana_grad:.8f}, "
                f"numeric={num_grad:.8f}, abs_err={abs_err:.2e}, rel_err={rel_err:.2e}"
            )

    print(f"[PASS] Numerical gradient check across all {len(model.params)} tensors (max rel err: {max_rel_err:.2e})")


def test_save_load_and_vocab_resize() -> None:
    """Verify saved weights reload identically and vocab resizing preserves existing logits."""
    cfg = BrainConfig(vocab_size=15, d_model=16, n_heads=2, n_layers=1, d_ff=32, max_seq_len=16, seed=99)
    model = BasicLLMBrain(cfg)
    x = np.array([[1, 2, 3, 4]], dtype=np.int64)
    logits_before, _ = model.forward(x)

    with tempfile.TemporaryDirectory() as tmp:
        wpath = Path(tmp) / "test_weights.npz"
        model.save(wpath)
        reloaded = BasicLLMBrain.load(wpath)
        logits_after, _ = reloaded.forward(x)
        assert np.allclose(logits_before, logits_after, atol=1e-12), "Reloaded logits diverged!"

        reloaded.resize_vocab(20)
        assert reloaded.config.vocab_size == 20
        logits_resized, _ = reloaded.forward(x)
        assert logits_resized.shape == (1, 4, 20)
        assert np.allclose(logits_before, logits_resized[:, :, :15], atol=1e-12), (
            "Vocab resize altered existing token logits!"
        )

    print("[PASS] Weight persistence and dynamic vocabulary expansion verified")


def test_training_and_live_teach() -> None:
    """Verify training drives loss near zero and live /teach learns brand-new words."""
    sample_corpus = [
        {"prompt": "hi", "response": "hello local brain"},
        {"prompt": "who are you", "response": "i am a tiny local transformer"},
        {"prompt": "what is 2 + 2", "response": "2 + 2 is 4"},
    ]
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        cpath = tmp_dir / "corpus.json"
        wpath = tmp_dir / "weights.npz"
        vpath = tmp_dir / "vocab.json"
        cpath.write_text(json.dumps(sample_corpus), encoding="utf-8")

        model, tok, history = train_brain(
            corpus_path=cpath,
            weights_path=wpath,
            vocab_path=vpath,
            epochs=120,
            batch_size=3,
            lr=8e-3,
            d_model=32,
            n_heads=2,
            n_layers=1,
            d_ff=64,
            max_seq_len=32,
            seed=42,
            verbose=False,
        )
        assert history[-1] < history[0] * 0.1, f"Loss did not converge enough: {history[0]:.3f} -> {history[-1]:.3f}"

        out = tok.decode(
            model.generate(tok.encode_prompt("who are you"), max_new_tokens=16, eos_id=tok.eos_id, temperature=0.0)
        )
        assert "tiny local transformer" in out.lower(), f"Unexpected trained output: {out!r}"

        # Now teach a brand-new fact with completely unseen vocabulary words!
        teach_brain(
            model,
            tok,
            prompt="what is my favorite planet",
            response="your favorite planet is saturn",
            corpus_path=cpath,
            weights_path=wpath,
            vocab_path=vpath,
            steps=70,
            lr=8e-3,
        )
        taught_out = tok.decode(
            model.generate(
                tok.encode_prompt("what is my favorite planet"),
                max_new_tokens=16,
                eos_id=tok.eos_id,
                temperature=0.0,
            )
        )
        assert "saturn" in taught_out.lower(), f"Live teach failed to recall new fact: {taught_out!r}"

        # Confirm replay preserved earlier knowledge
        old_out = tok.decode(
            model.generate(tok.encode_prompt("hi"), max_new_tokens=16, eos_id=tok.eos_id, temperature=0.0)
        )
        assert "local brain" in old_out.lower(), f"Catastrophic forgetting occurred: {old_out!r}"

    print("[PASS] End-to-end training + live /teach with unseen vocabulary verified")


if __name__ == "__main__":
    test_numerical_gradients()
    test_save_load_and_vocab_resize()
    test_training_and_live_teach()
    print("\nAll BasicLLMBrain tests passed successfully!")
