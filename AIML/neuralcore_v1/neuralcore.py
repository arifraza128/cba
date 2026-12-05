"""
NeuralCore v1 — a tiny next-number prediction neural network.
Requires: Python 3.10+ and NumPy
Install: python -m pip install numpy
Run:     python neuralcore.py
"""

import numpy as np

MODEL_FILE = "neuralcore_weights.npz"
RNG = np.random.default_rng(42)


def make_data(count=1200):
    # Training examples: [start, start+1, start+2] -> start+3
    starts = RNG.integers(0, 500, size=count).astype(np.float32)
    x = np.stack([starts, starts + 1, starts + 2], axis=1)
    y = (starts + 3).reshape(-1, 1)
    # Scale values to a stable range for training.
    return x / 500.0, (y - x[:, 2:]) / 10.0


class NeuralCore:
    def __init__(self, input_size=3, hidden_size=24, output_size=1):
        self.params = {
            "W1": RNG.normal(0, 0.15, (input_size, hidden_size)).astype(np.float32),
            "b1": np.zeros((1, hidden_size), dtype=np.float32),
            "W2": RNG.normal(0, 0.15, (hidden_size, output_size)).astype(np.float32),
            "b2": np.zeros((1, output_size), dtype=np.float32),
        }
        self.m = {k: np.zeros_like(v) for k, v in self.params.items()}
        self.v = {k: np.zeros_like(v) for k, v in self.params.items()}
        self.step = 0

    def forward(self, x):
        z1 = x @ self.params["W1"] + self.params["b1"]
        a1 = np.tanh(z1)
        yhat = a1 @ self.params["W2"] + self.params["b2"]
        return yhat, (x, a1)

    def train_batch(self, x, y, learning_rate=0.01):
        yhat, (x, a1) = self.forward(x)
        error = yhat - y
        loss = np.mean(error ** 2)

        # Backpropagation: gradients of mean squared error.
        n = x.shape[0]
        dz2 = (2.0 / n) * error
        dW2 = a1.T @ dz2
        db2 = np.sum(dz2, axis=0, keepdims=True)

        da1 = dz2 @ self.params["W2"].T
        dz1 = da1 * (1.0 - a1 ** 2)  # derivative of tanh
        dW1 = x.T @ dz1
        db1 = np.sum(dz1, axis=0, keepdims=True)

        grads = {"W1": dW1, "b1": db1, "W2": dW2, "b2": db2}
        self.step += 1

        # Adam optimizer
        beta1, beta2, eps = 0.9, 0.999, 1e-8
        for key, grad in grads.items():
            self.m[key] = beta1 * self.m[key] + (1 - beta1) * grad
            self.v[key] = beta2 * self.v[key] + (1 - beta2) * (grad ** 2)
            m_hat = self.m[key] / (1 - beta1 ** self.step)
            v_hat = self.v[key] / (1 - beta2 ** self.step)
            self.params[key] -= learning_rate * m_hat / (np.sqrt(v_hat) + eps)

        return float(loss)

    def predict(self, values):
        values = np.asarray(values, dtype=np.float32).reshape(1, 3)
        normalized = values / 500.0
        prediction, _ = self.forward(normalized)
        return float(prediction[0, 0] * 10.0 + values[0, 2])

    def save(self, filename=MODEL_FILE):
        np.savez(filename, **self.params)
        print(f"Saved learned weights to {filename}")

    def load(self, filename=MODEL_FILE):
        data = np.load(filename)
        for key in self.params:
            self.params[key] = data[key].astype(np.float32)
        print(f"Loaded learned weights from {filename}")


def train(model, epochs=2500, batch_size=64):
    x, y = make_data()
    print("Training NeuralCore...")
    for epoch in range(1, epochs + 1):
        order = RNG.permutation(len(x))
        x_shuffled, y_shuffled = x[order], y[order]
        losses = []
        for start in range(0, len(x), batch_size):
            xb = x_shuffled[start:start + batch_size]
            yb = y_shuffled[start:start + batch_size]
            losses.append(model.train_batch(xb, yb))
        if epoch == 1 or epoch % 250 == 0:
            print(f"Epoch {epoch:4d}/{epochs} | loss: {np.mean(losses):.8f}")


def main():
    model = NeuralCore()

    try:
        model.load()
        answer = input("Use saved model? [Y/n]: ").strip().lower()
        if answer == "n":
            train(model)
            model.save()
    except (FileNotFoundError, ValueError):
        train(model)
        model.save()

    print("\n--- NeuralCore Prediction ---")
    print("Enter three consecutive numbers, e.g. 10 11 12")
    print("Type 'q' to quit.")
    while True:
        raw = input("\nYour sequence: ").strip()
        if raw.lower() in {"q", "quit", "exit"}:
            break
        try:
            values = [float(part) for part in raw.replace(",", " ").split()]
            if len(values) != 3:
                print("Please enter exactly 3 numbers.")
                continue
            predicted = model.predict(values)
            print(f"Model prediction: {predicted:.3f}")
            print(f"Expected for +1 sequence: {values[-1] + 1:.3f}")
        except ValueError:
            print("Please enter valid numbers.")

    print("NeuralCore stopped.")


if __name__ == "__main__":
    main()
