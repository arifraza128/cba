import argparse
from pathlib import Path

import torch
from torch.utils.data import DataLoader
from torchvision import datasets, transforms

from .data import IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD
from .metrics import calculate_metrics, save_confusion_matrix, save_metrics
from .model import load_checkpoint


def main():
    parser = argparse.ArgumentParser(description="Evaluate a trained checkpoint on a held-out split.")
    parser.add_argument("--data-dir", default="data/chest_xray")
    parser.add_argument("--checkpoint", default="models/best_model.pt")
    parser.add_argument("--split", choices=("train", "val", "test"), default="test")
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--output-dir", default="outputs/evaluation")
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, class_names, _ = load_checkpoint(args.checkpoint, device)
    transform = transforms.Compose([
        transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])
    dataset = datasets.ImageFolder(Path(args.data_dir) / args.split, transform=transform)
    if dataset.classes != class_names:
        raise ValueError(f"Split class folders {dataset.classes} do not match checkpoint classes {class_names}.")
    loader = DataLoader(dataset, batch_size=args.batch_size, shuffle=False, num_workers=0)
    y_true, y_pred, total_loss = [], [], 0.0
    criterion = torch.nn.CrossEntropyLoss(reduction="sum")
    model.eval()
    with torch.inference_mode():
        for images, labels in loader:
            images, labels = images.to(device), labels.to(device)
            logits = model(images)
            total_loss += criterion(logits, labels).item()
            y_true.extend(labels.cpu().tolist())
            y_pred.extend(logits.argmax(dim=1).cpu().tolist())
    metrics = calculate_metrics(y_true, y_pred, class_names)
    metrics["loss"] = total_loss / max(len(dataset), 1)
    metrics["split"] = args.split
    metrics["warning"] = "Research/educational evaluation only; not evidence of clinical validity."
    out = Path(args.output_dir)
    save_metrics(metrics, out / f"{args.split}_metrics.json")
    save_confusion_matrix(y_true, y_pred, class_names, out / f"{args.split}_confusion_matrix.png")
    print(f"{args.split} accuracy: {metrics['accuracy']:.4f}")
    print(f"{args.split} macro F1: {metrics['macro_f1']:.4f}")
    print(f"Reports saved to: {out}")


if __name__ == "__main__":
    main()
