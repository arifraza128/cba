"""Word-and-punctuation tokenizer for BasicLLMBrain (no external dependencies)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, Iterable, List


SPECIAL_TOKENS = ["<PAD>", "<UNK>", "<BOS>", "<EOS>", "<USER>", "<BOT>"]
# Matches special tokens like <USER>, words with optional internal apostrophes,
# numbers, or single punctuation characters.
TOKEN_PATTERN = re.compile(r"<[A-Z]+>|[a-z0-9]+(?:'[a-z0-9]+)?|[.,!?;:()\-+*/=]")


class SimpleTokenizer:
    """Lightweight deterministic word/punctuation tokenizer."""

    def __init__(self) -> None:
        self.token_to_id: Dict[str, int] = {}
        self.id_to_token: Dict[int, str] = {}
        for tok in SPECIAL_TOKENS:
            self._add_token(tok)

    def _add_token(self, token: str) -> int:
        if token not in self.token_to_id:
            idx = len(self.token_to_id)
            self.token_to_id[token] = idx
            self.id_to_token[idx] = token
        return self.token_to_id[token]

    @property
    def pad_id(self) -> int:
        return self.token_to_id["<PAD>"]

    @property
    def unk_id(self) -> int:
        return self.token_to_id["<UNK>"]

    @property
    def bos_id(self) -> int:
        return self.token_to_id["<BOS>"]

    @property
    def eos_id(self) -> int:
        return self.token_to_id["<EOS>"]

    @property
    def user_id(self) -> int:
        return self.token_to_id["<USER>"]

    @property
    def bot_id(self) -> int:
        return self.token_to_id["<BOT>"]

    @property
    def vocab_size(self) -> int:
        return len(self.token_to_id)

    def tokenize(self, text: str) -> List[str]:
        """Split text into lowercase word/punctuation tokens while preserving special tags."""
        # Lowercase everything except <SPECIAL> tokens
        parts = re.split(r"(<[A-Z]+>)", text)
        normalized = "".join(p if re.fullmatch(r"<[A-Z]+>", p) else p.lower() for p in parts)
        return TOKEN_PATTERN.findall(normalized)

    def fit(self, texts: Iterable[str]) -> "SimpleTokenizer":
        """Build vocabulary from an iterable of strings."""
        for text in texts:
            for tok in self.tokenize(text):
                self._add_token(tok)
        return self

    def add_text_to_vocab(self, text: str) -> int:
        """Add any unseen tokens from text to the vocabulary. Returns count added."""
        before = self.vocab_size
        for tok in self.tokenize(text):
            self._add_token(tok)
        return self.vocab_size - before

    def encode(self, text: str) -> List[int]:
        """Convert text into token IDs."""
        return [self.token_to_id.get(tok, self.unk_id) for tok in self.tokenize(text)]

    def encode_pair(self, prompt: str, response: str) -> List[int]:
        """Encode a (user, bot) training example: <BOS> <USER> ... <BOT> ... <EOS>."""
        return (
            [self.bos_id, self.user_id]
            + self.encode(prompt)
            + [self.bot_id]
            + self.encode(response)
            + [self.eos_id]
        )

    def encode_prompt(self, prompt: str) -> List[int]:
        """Encode a prompt for generation: <BOS> <USER> ... <BOT>."""
        return [self.bos_id, self.user_id] + self.encode(prompt) + [self.bot_id]

    def decode(self, ids: Iterable[int], skip_special: bool = True) -> str:
        """Convert token IDs back into clean human-readable text."""
        tokens: List[str] = []
        special_set = set(SPECIAL_TOKENS)
        for idx in ids:
            tok = self.id_to_token.get(int(idx), "<UNK>")
            if skip_special and tok in special_set:
                continue
            tokens.append(tok)

        if not tokens:
            return ""

        out: List[str] = []
        no_space_before = {".", ",", "!", "?", ";", ":", ")"}
        no_space_after = {"("}
        for tok in tokens:
            if not out:
                out.append(tok)
            elif tok in no_space_before or out[-1] in no_space_after:
                out[-1] = out[-1] + tok
            else:
                out.append(tok)

        text = " ".join(out)
        # Capitalize first character and character after sentence-ending punctuation
        text = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), text)
        # Capitalize standalone "i"
        text = re.sub(r"\bi\b", "I", text)
        return text

    def save(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"token_to_id": self.token_to_id}
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "SimpleTokenizer":
        path = Path(path)
        payload = json.loads(path.read_text(encoding="utf-8"))
        tok = cls()
        tok.token_to_id = {k: int(v) for k, v in payload["token_to_id"].items()}
        tok.id_to_token = {int(v): k for k, v in tok.token_to_id.items()}
        return tok
