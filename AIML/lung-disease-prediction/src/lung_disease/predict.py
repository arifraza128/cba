import argparse
import json
from pathlib import Path

import torch
from PIL import Image, UnidentifiedImageError
from torchvision import transforms

from .data import IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD
from .model import load_checkpoint


def predict_image(image_path: str | Path, checkpoint_path: str | Path, device=None):
    device = device or torch.device("cuda" if torch.cuda.is_available() else "cpu")
    image_path = Path(image_path)
    if not image_path.is_file():
        raise FileNotFoundError(f"Image not found: {image_path}")
    transform = transforms.Compose([
        transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])
    try:
        with Image.open(image_path) as image:
            tensor = transform(image.convert("RGB")).unsqueeze(0).to(device)
    except (OSError, UnidentifiedImageError) as exc:
        raise ValueError(f"Could not read image: {image_path}") from exc

    model, class_names, _ = load_checkpoint(checkpoint_path, device)
    with torch.inference_mode():
        scores = torch.softmax(model(tensor), dim=1)[0].cpu().tolist()
    results = sorted(
        ({"class": name, "score": float(score)} for name, score in zip(class_names, scores)),
        key=lambda item: item["score"],
        reverse=True,
    )
    return {
        "predictions": results,
        "notice": "Educational model output only; not a diagnosis or calibrated clinical probability.",
    }


def main():
    parser = argparse.ArgumentParser(description="Predict a dataset class for one chest X-ray image.")
    parser.add_argument("--image", required=True)
    parser.add_argument("--checkpoint", default="models/best_model.pt")
    args = parser.parse_args()
    print(json.dumps(predict_image(args.image, args.checkpoint), indent=2))


if __name__ == "__main__":
    main()
