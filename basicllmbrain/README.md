# BasicLLMBrain

A self-contained, from-scratch neural language model (**Decoder-Only Transformer**) built in **pure Python + NumPy**.

- **Zero external AI APIs or LLM APIs** (no OpenAI, Gemini, Anthropic, HuggingFace, or internet calls).
- **100% local AI brain**: every embedding lookup, causal multi-head self-attention score, LayerNorm, GELU activation, analytical backpropagation gradient, AdamW optimizer step, and autoregressive token generation runs right on your CPU.
- **Live learning (`/teach`)**: teach the brain brand-new Q&A pairs (even with unseen words!) and fine-tune its neural weights on the spot.

## Project Structure

```text
basicllmbrain/
├── brain/
│   ├── __init__.py      # Package exports
│   ├── tokenizer.py     # Word & punctuation tokenizer with special conversation tokens
│   ├── model.py         # Pure-NumPy Decoder-Only Transformer + exact backprop + AdamW
│   └── train.py         # Local training pipeline & live replay fine-tuning
├── data/
│   └── corpus.json      # Offline conversational & AI knowledge training dataset
├── weights/             # Saved local model weights (.npz) & vocabulary (.json)
├── chat.py              # Interactive local CLI chat & one-shot prompt runner
├── test_brain.py        # Numerical gradient check & end-to-end verification tests
└── README.md
```

## Architecture

- **Pre-LN Decoder-Only Transformer** (`BasicLLMBrain`):
  - Learned Token Embeddings (`wte`) + Positional Embeddings (`wpe`)
  - 2 Transformer blocks, each with:
    - LayerNorm -> 4-head Causal Self-Attention -> Residual connection
    - LayerNorm -> Feed-Forward Network (`Linear -> GELU -> Linear`) -> Residual connection
  - Final LayerNorm -> Linear Language Model Head -> Softmax over vocabulary
- **Optimizer**: From-scratch `AdamW` with decoupled weight decay, cosine learning rate decay, and global L2 gradient clipping.

## Quick Start

Run commands from inside the `basicllmbrain` folder:

```powershell
cd basicllmbrain
```

### 1. Train the Brain Locally

```powershell
python -m brain.train
```

### 2. Chat with the Brain

```powershell
python chat.py
```

Or run a single prompt directly:

```powershell
python chat.py --prompt "who are you"
```

Inside interactive chat:
- `/teach <prompt> => <response>` — teach the brain new facts and fine-tune its weights live
- `/stats` — inspect architecture, parameter count, and vocabulary size
- `/temp <value>` — adjust sampling temperature (`0.0` = deterministic greedy, `0.4` = creative)
- `/quit` — exit

### 3. Verify the Math & Model

```powershell
python test_brain.py
```
