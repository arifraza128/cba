# NeuralCore v1

A small next-number prediction neural network implemented from scratch with NumPy.

## Requirements
- Python 3.10+
- NumPy

## Run on Windows PowerShell

```powershell
cd neuralcore_v1
py -m pip install numpy
py neuralcore.py
```

If `py` is unavailable, use `python` instead.

## What it does
- Trains on sequences `[n, n+1, n+2]` with target `n+3`
- Uses a 3-input, 24-hidden-unit, 1-output neural network
- Implements forward propagation, mean squared error, backpropagation, and Adam
- Saves trained weights to `neuralcore_weights.npz`
- Loads saved weights on later runs

Try entering `10 11 12`, `25 26 27`, or `100 101 102`.

## Important
This is a learning demo, not a general reasoning model or an LLM. It learns one simple numerical pattern and should be tested mainly within the training range (roughly 0–500).
