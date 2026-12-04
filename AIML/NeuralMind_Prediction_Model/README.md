# NeuralMind — Local Prediction Model

A small character-level text prediction model built from scratch using PyTorch.
It trains locally on CPU and does not use pretrained models or external AI APIs.

## Requirements
- Python 3.10+
- PyTorch
- A text corpus in `corpus.txt`

## Install
```bash
pip install torch
```

## Train
```bash
python train.py
```

The trained model is saved as `prediction_brain.pth`.

## Customize
Replace `corpus.txt` with your own text. Include a larger, clean corpus for better learning.
This is a learning prototype, not a general-purpose ChatGPT replacement.
