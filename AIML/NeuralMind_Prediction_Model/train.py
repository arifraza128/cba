import torch
import torch.nn as nn
import torch.nn.functional as F

# -------- Configuration --------
torch.manual_seed(42)
DEVICE = "cpu"
SEQ_LEN = 40
BATCH_SIZE = 32
EMBED_SIZE = 64
HIDDEN_SIZE = 128
EPOCHS = 300
LEARNING_RATE = 0.003

# -------- Load training text --------
with open("corpus.txt", "r", encoding="utf-8") as file:
    text = file.read()

if len(text) < SEQ_LEN + 2:
    raise ValueError("Please add more text to corpus.txt (at least 100 characters).")

# Character-level tokenizer
chars = sorted(set(text))
vocab_size = len(chars)
stoi = {ch: i for i, ch in enumerate(chars)}
itos = {i: ch for i, ch in enumerate(chars)}

def encode(s):
    return [stoi[ch] for ch in s if ch in stoi]

def decode(ids):
    return "".join(itos[int(i)] for i in ids)

encoded = torch.tensor(encode(text), dtype=torch.long)

# Split data into training and validation sets
split = int(0.9 * len(encoded))
train_data = encoded[:split]
val_data = encoded[split:]

def get_batch(source):
    # Ensure source has enough characters for a full sequence
    if len(source) <= SEQ_LEN:
        source = train_data
    starts = torch.randint(0, len(source) - SEQ_LEN - 1, (BATCH_SIZE,))
    x = torch.stack([source[i:i + SEQ_LEN] for i in starts])
    y = torch.stack([source[i + 1:i + SEQ_LEN + 1] for i in starts])
    return x.to(DEVICE), y.to(DEVICE)

# -------- Prediction model --------
class PredictionBrain(nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, EMBED_SIZE)
        self.rnn = nn.GRU(
            input_size=EMBED_SIZE,
            hidden_size=HIDDEN_SIZE,
            batch_first=True
        )
        self.output = nn.Linear(HIDDEN_SIZE, vocab_size)

    def forward(self, x, targets=None):
        embedded = self.embedding(x)
        hidden, _ = self.rnn(embedded)
        logits = self.output(hidden)

        loss = None
        if targets is not None:
            loss = F.cross_entropy(
                logits.reshape(-1, vocab_size),
                targets.reshape(-1)
            )
        return logits, loss

    @torch.no_grad()
    def generate(self, prompt, new_chars=300, temperature=0.8):
        self.eval()
        prompt_ids = encode(prompt)
        if not prompt_ids:
            prompt_ids = [0]

        idx = torch.tensor([prompt_ids], dtype=torch.long, device=DEVICE)

        for _ in range(new_chars):
            context = idx[:, -SEQ_LEN:]
            logits, _ = self(context)
            next_logits = logits[:, -1, :] / max(temperature, 0.05)
            probabilities = F.softmax(next_logits, dim=-1)
            next_id = torch.multinomial(probabilities, num_samples=1)
            idx = torch.cat([idx, next_id], dim=1)

        return decode(idx[0].tolist())

# -------- Train --------
model = PredictionBrain().to(DEVICE)
optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE)

for epoch in range(1, EPOCHS + 1):
    model.train()
    x, y = get_batch(train_data)
    _, loss = model(x, y)

    optimizer.zero_grad()
    loss.backward()
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    optimizer.step()

    if epoch % 25 == 0:
        print(f"Epoch {epoch:3d}/{EPOCHS} | training loss: {loss.item():.4f}")

# Save model weights and tokenizer vocabulary
torch.save(
    {
        "model_state": model.state_dict(),
        "chars": chars,
        "config": {
            "seq_len": SEQ_LEN,
            "embed_size": EMBED_SIZE,
            "hidden_size": HIDDEN_SIZE
        }
    },
    "prediction_brain.pth"
)

print("\nModel saved to prediction_brain.pth")
print("\nGenerated sample:\n")
print(model.generate("The ", new_chars=250))
