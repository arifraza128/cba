# Lung Disease Prediction — Chest X-ray Classification

A starter machine-learning project for **research and education** using labelled chest X-ray images. It trains an image classifier with transfer learning (ResNet-18), evaluates it on a held-out test set, predicts a class for an image, and optionally serves predictions through a FastAPI endpoint.

> **Medical safety notice:** This is an educational prototype, not a medical device. It is not validated for clinical use and must not be used to diagnose, rule out, triage, or treat any condition. Model outputs can be wrong and may be biased by the dataset, scanner, hospital, patient population, image quality, and label quality. A qualified healthcare professional must interpret medical images.

## 1. What it can predict

The model learns only the class names present in your dataset. For example, if your dataset contains `NORMAL` and `PNEUMONIA`, it learns those two labels. It does **not** automatically identify every lung disease. Do not use labels such as COVID-19, tuberculosis, lung cancer, or edema unless you have a suitably sourced, labelled, ethically usable dataset and a carefully designed validation protocol for each class.

## 2. Project structure

```text
lung-disease-prediction/
├── data/
│   └── chest_xray/
│       ├── train/<CLASS_NAME>/*.(jpg|jpeg|png)
│       ├── val/<CLASS_NAME>/*.(jpg|jpeg|png)
│       └── test/<CLASS_NAME>/*.(jpg|jpeg|png)
├── models/                  # saved model checkpoints
├── outputs/                 # metrics and plots
├── scripts/
│   └── split_dataset.py     # split an unsplit class-folder dataset
├── src/lung_disease/
│   ├── data.py
│   ├── model.py
│   ├── train.py
│   ├── evaluate.py
│   ├── predict.py
│   └── api.py
├── tests/
├── requirements.txt
└── pyproject.toml
```

## 3. Setup (Windows PowerShell)

Python 3.10 or 3.11 is recommended. A GPU is optional; CPU training works but may be slow.

```powershell
# Move into the project folder
cd lung-disease-prediction

# Create and activate a virtual environment
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
```

For Linux/macOS, activate with `source .venv/bin/activate`.

### PyTorch installation

The requirements file uses the standard PyTorch packages. For a machine-specific CUDA build, use the command recommended by the official PyTorch installation selector. For CPU-only environments, the standard installation is sufficient.

## 4. Add your dataset

The project expects a folder-per-class image dataset split into `train`, `val`, and `test`. Every split must have the same class folders.

Example for a two-class dataset:

```text
data/chest_xray/
├── train/
│   ├── NORMAL/
│   └── PNEUMONIA/
├── val/
│   ├── NORMAL/
│   └── PNEUMONIA/
└── test/
    ├── NORMAL/
    └── PNEUMONIA/
```

Supported formats: `.jpg`, `.jpeg`, `.png`, `.bmp`, and `.webp`. Images are converted to RGB automatically.

**Important dataset guidance:**
- Use a dataset you are permitted to use, and follow its licence, consent, and privacy conditions.
- Keep images from the same patient in only one split. A random image-level split can cause patient leakage and overly optimistic metrics.
- Prefer a patient-level split and, where possible, an external test set from a different site or time period.
- Inspect labels and remove corrupted or duplicate files. Do not include patient names, dates of birth, or other identifiers in filenames or metadata.
- Keep class definitions clinically meaningful and mutually clear. Document how labels were assigned.

If you have one unsplit dataset arranged as `raw/<CLASS_NAME>/*.jpg`, you can create a basic stratified split with:

```powershell
python scripts/split_dataset.py --input-dir data/raw --output-dir data/chest_xray --train 0.70 --val 0.15 --test 0.15
```

This script splits images, **not patients**. Use it only when there is no patient grouping/leakage risk. For medical datasets, patient-level splitting is strongly preferred.

## 5. Train

```powershell
python -m lung_disease.train --data-dir data/chest_xray --epochs 10 --batch-size 16
```

Useful options:

```powershell
python -m lung_disease.train --help
```

- `--epochs`: training epochs (default 10)
- `--batch-size`: batch size (default 16)
- `--lr`: learning rate (default 0.0001)
- `--output-dir`: checkpoint and reports directory (default `models`)
- `--no-pretrained`: do not download/use pretrained ImageNet weights; useful offline, but usually requires more data and training
- `--num-workers`: data-loader workers (default 0 for Windows compatibility)

The best checkpoint is saved to `models/best_model.pt`. The training run also writes a JSON metrics file and confusion matrix plot to the output directory. The test metrics are produced after loading the best validation checkpoint.

## 6. Predict one image

After training:

```powershell
python -m lung_disease.predict --image path\to\chest_xray.jpg --checkpoint models\best_model.pt
```

The command prints class probabilities. These are model scores, **not calibrated clinical probabilities** and not a diagnosis.

## 7. Evaluate a checkpoint

```powershell
python -m lung_disease.evaluate --data-dir data/chest_xray --checkpoint models\best_model.pt --split test
```

Review macro precision, macro recall, macro F1, per-class metrics, confusion matrix, class counts, and the dataset composition. Accuracy alone is not sufficient, especially when classes are imbalanced. Consider sensitivity/specificity at a pre-defined threshold, confidence intervals, calibration, subgroup evaluation, and external validation before making any research claims.

## 8. Run the prediction API

Start the API after training:

```powershell
$env:LUNG_MODEL_PATH = "models/best_model.pt"
uvicorn lung_disease.api:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs` to try `POST /predict` with an image file. `GET /health` reports whether a checkpoint is loaded. Keep this API local; do not expose it publicly or upload identifiable medical images without appropriate authorisation and security controls.

## 9. Run tests

```powershell
pytest
```

## 10. Limitations and responsible use

- A high score on one dataset does not demonstrate real-world clinical performance.
- Performance can change across hospitals, machines, acquisition protocols, age groups, and patient populations.
- The model may learn shortcuts such as text markers, portable-device artefacts, image borders, or site-specific patterns.
- A softmax score is not the probability that a patient has a disease.
- This project does not provide explanations, clinical workflow integration, regulatory approval, or prospective validation.

For a credible research project, document dataset provenance and licences, use patient-level splits, establish a baseline, report per-class metrics and uncertainty, perform external validation, assess subgroup performance, and have qualified domain experts review the protocol and findings.
