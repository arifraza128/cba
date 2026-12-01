"""From-scratch Decoder-Only Transformer language model in pure NumPy.

No external AI APIs, no LLM APIs, and no deep-learning frameworks required.
Every forward pass, attention score, analytical gradient, and AdamW weight
update is computed locally.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


@dataclass
class BrainConfig:
    vocab_size: int
    d_model: int = 64
    n_heads: int = 4
    n_layers: int = 2
    d_ff: int = 128
    max_seq_len: int = 64
    seed: int = 42


def _softmax(x: np.ndarray, axis: int = -1) -> np.ndarray:
    shifted = x - np.max(x, axis=axis, keepdims=True)
    exp_x = np.exp(shifted)
    return exp_x / np.sum(exp_x, axis=axis, keepdims=True)


def _linear(x: np.ndarray, w: np.ndarray, b: Optional[np.ndarray] = None) -> np.ndarray:
    """Fast 2D BLAS matmul for 3D tensor (B, T, Din) @ (Din, Dout)."""
    B, T, Din = x.shape
    out = x.reshape(B * T, Din) @ w
    if b is not None:
        out += b
    return out.reshape(B, T, w.shape[1])


def _layernorm_forward(
    x: np.ndarray, gamma: np.ndarray, beta: np.ndarray, eps: float = 1e-5
) -> Tuple[np.ndarray, Tuple[np.ndarray, np.ndarray, np.ndarray]]:
    mean = np.mean(x, axis=-1, keepdims=True)
    var = np.mean((x - mean) ** 2, axis=-1, keepdims=True)
    inv_std = 1.0 / np.sqrt(var + eps)
    x_hat = (x - mean) * inv_std
    out = x_hat * gamma + beta
    return out, (x_hat, inv_std, gamma)


def _layernorm_backward(
    dout: np.ndarray, cache: Tuple[np.ndarray, np.ndarray, np.ndarray]
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    x_hat, inv_std, gamma = cache
    d_model = dout.shape[-1]
    dgamma = np.sum(dout * x_hat, axis=(0, 1))
    dbeta = np.sum(dout, axis=(0, 1))
    dx_hat = dout * gamma
    dx = (inv_std / d_model) * (
        d_model * dx_hat
        - np.sum(dx_hat, axis=-1, keepdims=True)
        - x_hat * np.sum(dx_hat * x_hat, axis=-1, keepdims=True)
    )
    return dx, dgamma, dbeta


def _gelu_forward(x: np.ndarray) -> Tuple[np.ndarray, Tuple[np.ndarray, np.ndarray]]:
    c = math.sqrt(2.0 / math.pi)
    u = c * (x + 0.044715 * (x ** 3))
    t = np.tanh(u)
    out = 0.5 * x * (1.0 + t)
    return out, (x, t)


def _gelu_backward(dout: np.ndarray, cache: Tuple[np.ndarray, np.ndarray]) -> np.ndarray:
    x, t = cache
    c = math.sqrt(2.0 / math.pi)
    du_dx = c * (1.0 + 3.0 * 0.044715 * (x ** 2))
    dy_dx = 0.5 * (1.0 + t) + 0.5 * x * (1.0 - t ** 2) * du_dx
    return dout * dy_dx


class BasicLLMBrain:
    """Self-contained Pre-LN Decoder-Only Transformer built from scratch in NumPy."""

    def __init__(self, config: BrainConfig) -> None:
        if config.d_model % config.n_heads != 0:
            raise ValueError("d_model must be divisible by n_heads")

        self.config = config
        self.rng = np.random.default_rng(config.seed)
        self.params: Dict[str, np.ndarray] = {}
        self.grads: Dict[str, np.ndarray] = {}
        self._init_parameters()

    def _init_weight(self, shape: Tuple[int, ...], std: float) -> np.ndarray:
        return self.rng.normal(0.0, std, size=shape).astype(np.float64)

    def _init_parameters(self) -> None:
        cfg = self.config
        d = cfg.d_model
        proj_std = 0.02 / math.sqrt(2.0 * cfg.n_layers)

        self.params["wte"] = self._init_weight((cfg.vocab_size, d), 0.02)
        self.params["wpe"] = self._init_weight((cfg.max_seq_len, d), 0.02)

        for i in range(cfg.n_layers):
            self.params[f"b{i}_ln1_g"] = np.ones(d, dtype=np.float64)
            self.params[f"b{i}_ln1_b"] = np.zeros(d, dtype=np.float64)

            self.params[f"b{i}_wq"] = self._init_weight((d, d), 0.02)
            self.params[f"b{i}_bq"] = np.zeros(d, dtype=np.float64)
            self.params[f"b{i}_wk"] = self._init_weight((d, d), 0.02)
            self.params[f"b{i}_bk"] = np.zeros(d, dtype=np.float64)
            self.params[f"b{i}_wv"] = self._init_weight((d, d), 0.02)
            self.params[f"b{i}_bv"] = np.zeros(d, dtype=np.float64)
            self.params[f"b{i}_wo"] = self._init_weight((d, d), proj_std)
            self.params[f"b{i}_bo"] = np.zeros(d, dtype=np.float64)

            self.params[f"b{i}_ln2_g"] = np.ones(d, dtype=np.float64)
            self.params[f"b{i}_ln2_b"] = np.zeros(d, dtype=np.float64)

            self.params[f"b{i}_ff1_w"] = self._init_weight((d, cfg.d_ff), 0.02)
            self.params[f"b{i}_ff1_b"] = np.zeros(cfg.d_ff, dtype=np.float64)
            self.params[f"b{i}_ff2_w"] = self._init_weight((cfg.d_ff, d), proj_std)
            self.params[f"b{i}_ff2_b"] = np.zeros(d, dtype=np.float64)

        self.params["ln_f_g"] = np.ones(d, dtype=np.float64)
        self.params["ln_f_b"] = np.zeros(d, dtype=np.float64)
        self.params["lm_head_w"] = self._init_weight((d, cfg.vocab_size), 0.02)
        self.params["lm_head_b"] = np.zeros(cfg.vocab_size, dtype=np.float64)

        self.zero_grad()

    def zero_grad(self) -> None:
        self.grads = {k: np.zeros_like(v) for k, v in self.params.items()}

    def num_parameters(self) -> int:
        return int(sum(v.size for v in self.params.values()))

    def resize_vocab(self, new_vocab_size: int) -> None:
        """Expand embedding and LM head weights cleanly when learning new words."""
        old_size = self.config.vocab_size
        if new_vocab_size <= old_size:
            return
        added = new_vocab_size - old_size
        d = self.config.d_model

        new_wte = self._init_weight((added, d), 0.02)
        self.params["wte"] = np.concatenate([self.params["wte"], new_wte], axis=0)

        new_head_w = self._init_weight((d, added), 0.02)
        self.params["lm_head_w"] = np.concatenate([self.params["lm_head_w"], new_head_w], axis=1)

        new_head_b = np.zeros(added, dtype=np.float64)
        self.params["lm_head_b"] = np.concatenate([self.params["lm_head_b"], new_head_b], axis=0)

        self.config.vocab_size = new_vocab_size
        self.zero_grad()

    def forward(
        self, input_ids: np.ndarray, return_cache: bool = False
    ) -> Tuple[np.ndarray, Optional[Dict[str, Any]]]:
        """Run forward pass through embeddings, Transformer blocks, and LM head.

        Args:
            input_ids: integer array of shape (B, T)
            return_cache: if True, stores activations needed for exact backprop
        Returns:
            logits of shape (B, T, vocab_size), and optional cache dict
        """
        B, T = input_ids.shape
        cfg = self.config
        if T > cfg.max_seq_len:
            raise ValueError(f"Sequence length {T} exceeds max_seq_len {cfg.max_seq_len}")

        H = cfg.n_heads
        Dh = cfg.d_model // H
        scale = 1.0 / math.sqrt(Dh)

        # Causal mask: True where future tokens must be masked out
        causal_mask = np.triu(np.ones((T, T), dtype=bool), k=1)

        x = self.params["wte"][input_ids] + self.params["wpe"][:T][None, :, :]

        block_caches: List[Dict[str, Any]] = []
        for i in range(cfg.n_layers):
            # --- Multi-Head Causal Self-Attention (Pre-LN) ---
            ln1_out, ln1_cache = _layernorm_forward(
                x, self.params[f"b{i}_ln1_g"], self.params[f"b{i}_ln1_b"]
            )

            q = _linear(ln1_out, self.params[f"b{i}_wq"], self.params[f"b{i}_bq"])
            k = _linear(ln1_out, self.params[f"b{i}_wk"], self.params[f"b{i}_bk"])
            v = _linear(ln1_out, self.params[f"b{i}_wv"], self.params[f"b{i}_bv"])

            q_h = q.reshape(B, T, H, Dh).transpose(0, 2, 1, 3)  # (B, H, T, Dh)
            k_h = k.reshape(B, T, H, Dh).transpose(0, 2, 1, 3)
            v_h = v.reshape(B, T, H, Dh).transpose(0, 2, 1, 3)

            scores = np.matmul(q_h, k_h.transpose(0, 1, 3, 2)) * scale  # (B, H, T, T)
            scores = np.where(causal_mask[None, None, :, :], -1e9, scores)
            probs = _softmax(scores, axis=-1)

            ctx_h = np.matmul(probs, v_h)  # (B, H, T, Dh)
            ctx = ctx_h.transpose(0, 2, 1, 3).reshape(B, T, cfg.d_model)
            attn_out = _linear(ctx, self.params[f"b{i}_wo"], self.params[f"b{i}_bo"])

            x = x + attn_out  # residual 1

            # --- Feed-Forward Network (Pre-LN) ---
            ln2_out, ln2_cache = _layernorm_forward(
                x, self.params[f"b{i}_ln2_g"], self.params[f"b{i}_ln2_b"]
            )
            ff1_pre = _linear(ln2_out, self.params[f"b{i}_ff1_w"], self.params[f"b{i}_ff1_b"])
            ff1_act, gelu_cache = _gelu_forward(ff1_pre)
            ff2_out = _linear(ff1_act, self.params[f"b{i}_ff2_w"], self.params[f"b{i}_ff2_b"])

            x = x + ff2_out  # residual 2

            if return_cache:
                block_caches.append(
                    {
                        "ln1_out": ln1_out,
                        "ln1_cache": ln1_cache,
                        "q_h": q_h,
                        "k_h": k_h,
                        "v_h": v_h,
                        "probs": probs,
                        "ctx": ctx,
                        "ln2_out": ln2_out,
                        "ln2_cache": ln2_cache,
                        "ff1_act": ff1_act,
                        "gelu_cache": gelu_cache,
                    }
                )

        ln_f_out, ln_f_cache = _layernorm_forward(
            x, self.params["ln_f_g"], self.params["ln_f_b"]
        )
        logits = _linear(ln_f_out, self.params["lm_head_w"], self.params["lm_head_b"])

        if not return_cache:
            return logits, None

        cache = {
            "input_ids": input_ids,
            "causal_mask": causal_mask,
            "block_caches": block_caches,
            "ln_f_out": ln_f_out,
            "ln_f_cache": ln_f_cache,
        }
        return logits, cache

    def compute_loss_and_grad(
        self,
        input_ids: np.ndarray,
        targets: np.ndarray,
        loss_mask: Optional[np.ndarray] = None,
        pad_id: int = 0,
    ) -> float:
        """Compute cross-entropy loss and populate exact analytical gradients in self.grads."""
        logits, cache = self.forward(input_ids, return_cache=True)
        assert cache is not None

        B, T, V = logits.shape
        if loss_mask is None:
            mask = (targets != pad_id).astype(np.float64)
        else:
            mask = loss_mask.astype(np.float64)

        total_tokens = float(np.sum(mask))
        if total_tokens <= 0.0:
            self.zero_grad()
            return 0.0

        probs = _softmax(logits, axis=-1)
        b_idx = np.arange(B)[:, None]
        t_idx = np.arange(T)[None, :]
        target_probs = np.clip(probs[b_idx, t_idx, targets], 1e-12, 1.0)
        loss = -float(np.sum(np.log(target_probs) * mask) / total_tokens)

        # Gradient of cross-entropy w.r.t. logits
        dlogits = probs.copy()
        dlogits[b_idx, t_idx, targets] -= 1.0
        dlogits *= (mask / total_tokens)[:, :, None]

        self._backward(dlogits, cache)
        return loss

    def _backward(self, dlogits: np.ndarray, cache: Dict[str, Any]) -> None:
        self.zero_grad()
        cfg = self.config
        input_ids: np.ndarray = cache["input_ids"]
        causal_mask: np.ndarray = cache["causal_mask"]
        B, T = input_ids.shape
        C = cfg.d_model
        H = cfg.n_heads
        Dh = C // H
        scale = 1.0 / math.sqrt(Dh)

        # LM head backward
        ln_f_out = cache["ln_f_out"]  # (B, T, C)
        self.grads["lm_head_w"] = ln_f_out.reshape(-1, C).T @ dlogits.reshape(-1, cfg.vocab_size)
        self.grads["lm_head_b"] = np.sum(dlogits, axis=(0, 1))
        dln_f_out = _linear(dlogits, self.params["lm_head_w"].T)

        # Final LayerNorm backward
        dx, dln_f_g, dln_f_b = _layernorm_backward(dln_f_out, cache["ln_f_cache"])
        self.grads["ln_f_g"] = dln_f_g
        self.grads["ln_f_b"] = dln_f_b

        # Transformer blocks backward (reverse order)
        for i in range(cfg.n_layers - 1, -1, -1):
            bc = cache["block_caches"][i]

            # --- FFN residual branch ---
            dff2_out = dx  # (B, T, C)
            ff1_act = bc["ff1_act"]  # (B, T, d_ff)
            self.grads[f"b{i}_ff2_w"] = ff1_act.reshape(-1, cfg.d_ff).T @ dff2_out.reshape(-1, C)
            self.grads[f"b{i}_ff2_b"] = np.sum(dff2_out, axis=(0, 1))
            dff1_act = _linear(dff2_out, self.params[f"b{i}_ff2_w"].T)

            dff1_pre = _gelu_backward(dff1_act, bc["gelu_cache"])
            ln2_out = bc["ln2_out"]
            self.grads[f"b{i}_ff1_w"] = ln2_out.reshape(-1, C).T @ dff1_pre.reshape(-1, cfg.d_ff)
            self.grads[f"b{i}_ff1_b"] = np.sum(dff1_pre, axis=(0, 1))
            dln2_out = _linear(dff1_pre, self.params[f"b{i}_ff1_w"].T)

            dx_ln2, dln2_g, dln2_b = _layernorm_backward(dln2_out, bc["ln2_cache"])
            self.grads[f"b{i}_ln2_g"] = dln2_g
            self.grads[f"b{i}_ln2_b"] = dln2_b

            # Sum residual skip + FFN branch gradient
            dx = dx + dx_ln2

            # --- Attention residual branch ---
            dattn_out = dx
            ctx = bc["ctx"]
            self.grads[f"b{i}_wo"] = ctx.reshape(-1, C).T @ dattn_out.reshape(-1, C)
            self.grads[f"b{i}_bo"] = np.sum(dattn_out, axis=(0, 1))
            dctx = _linear(dattn_out, self.params[f"b{i}_wo"].T)

            dctx_h = dctx.reshape(B, T, H, Dh).transpose(0, 2, 1, 3)  # (B, H, T, Dh)
            probs = bc["probs"]
            q_h = bc["q_h"]
            k_h = bc["k_h"]
            v_h = bc["v_h"]

            dprobs = np.matmul(dctx_h, v_h.transpose(0, 1, 3, 2))  # (B, H, T, T)
            dv_h = np.matmul(probs.transpose(0, 1, 3, 2), dctx_h)  # (B, H, T, Dh)

            # Softmax backward
            dot = np.sum(dprobs * probs, axis=-1, keepdims=True)
            dscores = probs * (dprobs - dot)
            dscores = np.where(causal_mask[None, None, :, :], 0.0, dscores)

            dq_h = np.matmul(dscores, k_h) * scale
            dk_h = np.matmul(dscores.transpose(0, 1, 3, 2), q_h) * scale

            dq = dq_h.transpose(0, 2, 1, 3).reshape(B, T, C)
            dk = dk_h.transpose(0, 2, 1, 3).reshape(B, T, C)
            dv = dv_h.transpose(0, 2, 1, 3).reshape(B, T, C)

            ln1_out = bc["ln1_out"]
            ln1_2d = ln1_out.reshape(-1, C)

            self.grads[f"b{i}_wq"] = ln1_2d.T @ dq.reshape(-1, C)
            self.grads[f"b{i}_bq"] = np.sum(dq, axis=(0, 1))
            self.grads[f"b{i}_wk"] = ln1_2d.T @ dk.reshape(-1, C)
            self.grads[f"b{i}_bk"] = np.sum(dk, axis=(0, 1))
            self.grads[f"b{i}_wv"] = ln1_2d.T @ dv.reshape(-1, C)
            self.grads[f"b{i}_bv"] = np.sum(dv, axis=(0, 1))

            dln1_out = (
                _linear(dq, self.params[f"b{i}_wq"].T)
                + _linear(dk, self.params[f"b{i}_wk"].T)
                + _linear(dv, self.params[f"b{i}_wv"].T)
            )

            dx_ln1, dln1_g, dln1_b = _layernorm_backward(dln1_out, bc["ln1_cache"])
            self.grads[f"b{i}_ln1_g"] = dln1_g
            self.grads[f"b{i}_ln1_b"] = dln1_b

            # Sum residual skip + Attention branch gradient
            dx = dx + dx_ln1

        # Embedding gradients
        self.grads["wpe"][:T] += np.sum(dx, axis=0)
        np.add.at(self.grads["wte"], input_ids, dx)

    def generate(
        self,
        prompt_ids: List[int],
        max_new_tokens: int = 40,
        eos_id: Optional[int] = None,
        temperature: float = 0.0,
        top_k: int = 10,
        seed: Optional[int] = None,
    ) -> List[int]:
        """Autoregressively generate token IDs using only this model's weights."""
        rng = np.random.default_rng(seed) if seed is not None else self.rng
        generated = list(prompt_ids)
        new_tokens: List[int] = []

        for _ in range(max_new_tokens):
            context = generated[-self.config.max_seq_len :]
            x = np.array([context], dtype=np.int64)
            logits, _ = self.forward(x, return_cache=False)
            next_logits = logits[0, -1, :]

            if temperature <= 1e-6:
                next_id = int(np.argmax(next_logits))
            else:
                scaled = next_logits / float(temperature)
                if top_k > 0 and top_k < scaled.shape[0]:
                    top_idx = np.argpartition(scaled, -top_k)[-top_k:]
                    top_vals = scaled[top_idx]
                    probs = _softmax(top_vals, axis=-1)
                    next_id = int(rng.choice(top_idx, p=probs))
                else:
                    probs = _softmax(scaled, axis=-1)
                    next_id = int(rng.choice(len(probs), p=probs))

            if eos_id is not None and next_id == eos_id:
                break

            generated.append(next_id)
            new_tokens.append(next_id)

        return new_tokens

    def save(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        arrays: Dict[str, Any] = {k: v for k, v in self.params.items()}
        arrays["__config_json__"] = np.array(json.dumps(asdict(self.config)))
        np.savez_compressed(path, **arrays)

    @classmethod
    def load(cls, path: str | Path) -> "BasicLLMBrain":
        path = Path(path)
        with np.load(path, allow_pickle=False) as data:
            cfg_dict = json.loads(str(data["__config_json__"].item()))
            model = cls(BrainConfig(**cfg_dict))
            for k in list(model.params.keys()):
                model.params[k] = data[k].astype(np.float64)
        model.zero_grad()
        return model


class AdamW:
    """AdamW optimizer with decoupled weight decay and global gradient clipping."""

    def __init__(
        self,
        params: Dict[str, np.ndarray],
        lr: float = 3e-3,
        betas: Tuple[float, float] = (0.9, 0.999),
        eps: float = 1e-8,
        weight_decay: float = 1e-2,
        max_grad_norm: float = 1.0,
    ) -> None:
        self.lr = lr
        self.beta1, self.beta2 = betas
        self.eps = eps
        self.weight_decay = weight_decay
        self.max_grad_norm = max_grad_norm
        self.t = 0
        self.m: Dict[str, np.ndarray] = {k: np.zeros_like(v) for k, v in params.items()}
        self.v: Dict[str, np.ndarray] = {k: np.zeros_like(v) for k, v in params.items()}

    def sync_shapes(self, params: Dict[str, np.ndarray]) -> None:
        """Resize optimizer momentum buffers if vocab was expanded."""
        for k, p in params.items():
            if k not in self.m or self.m[k].shape != p.shape:
                self.m[k] = np.zeros_like(p)
                self.v[k] = np.zeros_like(p)

    def step(self, params: Dict[str, np.ndarray], grads: Dict[str, np.ndarray]) -> float:
        self.sync_shapes(params)
        self.t += 1

        # Global L2 norm gradient clipping
        total_sq = sum(float(np.sum(g * g)) for g in grads.values())
        grad_norm = math.sqrt(total_sq)
        clip_coef = 1.0
        if self.max_grad_norm > 0 and grad_norm > self.max_grad_norm:
            clip_coef = self.max_grad_norm / (grad_norm + 1e-6)

        bc1 = 1.0 - self.beta1 ** self.t
        bc2 = 1.0 - self.beta2 ** self.t

        for k, p in params.items():
            g = grads[k] * clip_coef
            self.m[k] = self.beta1 * self.m[k] + (1.0 - self.beta1) * g
            self.v[k] = self.beta2 * self.v[k] + (1.0 - self.beta2) * (g * g)

            m_hat = self.m[k] / bc1
            v_hat = self.v[k] / bc2

            # Decoupled weight decay on 2D weight matrices only
            if p.ndim >= 2 and self.weight_decay > 0.0:
                p -= self.lr * self.weight_decay * p

            p -= self.lr * m_hat / (np.sqrt(v_hat) + self.eps)

        return grad_norm
