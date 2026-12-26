import os
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import torch
from fastapi import FastAPI, File, HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError
from torchvision import transforms

from .data import IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD
from .model import load_checkpoint

app = FastAPI(
    title="Lung X-ray Classifier API",
    description=(
        "Educational research prototype only. Outputs are not a diagnosis, "
        "not clinically validated, and must not be used for medical decisions."
    ),
    version="0.1.0",
)


def _model_path() -> Path:
    return Path(os.getenv("LUNG_MODEL_PATH", "models/best_model.pt"))


@lru_cache(maxsize=1)
def _load_model():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    return load_checkpoint(_model_path(), device)


@app.get("/health")
def health():
    path = _model_path()
    return {"status": "ready" if path.is_file() else "model_missing", "checkpoint": str(path)}


@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    if file.content_type not in {"image/jpeg", "image/png", "image/webp", "image/bmp"}:
        raise HTTPException(status_code=415, detail="Upload a JPEG, PNG, WEBP, or BMP image.")
    content = await file.read()
    if not content or len(content) > 12 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image must be non-empty and at most 12 MB.")
    try:
        image = Image.open(BytesIO(content)).convert("RGB")
    except (OSError, UnidentifiedImageError) as exc:
        raise HTTPException(status_code=400, detail="Could not decode the uploaded image.") from exc

    try:
        model, class_names, _ = _load_model()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="Model checkpoint is not available. Train the model first.") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not load model: {exc}") from exc

    transform = transforms.Compose([
        transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])
    device = next(model.parameters()).device
    tensor = transform(image).unsqueeze(0).to(device)
    with torch.inference_mode():
        scores = torch.softmax(model(tensor), dim=1)[0].cpu().tolist()
    predictions = sorted(
        ({"class": name, "score": float(score)} for name, score in zip(class_names, scores)),
        key=lambda item: item["score"],
        reverse=True,
    )
    return {
        "predictions": predictions,
        "notice": "Educational model output only; not a diagnosis or calibrated clinical probability.",
    }
