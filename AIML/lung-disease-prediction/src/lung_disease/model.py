from pathlib import Path
from typing import Any

import torch
from torch import nn
from torchvision import models

from .data import IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD


def create_model(num_classes: int, pretrained: bool = True) -> nn.Module:
    """Create an ImageNet-initialised ResNet-18 classifier."""
    if num_classes < 2:
        raise ValueError("num_classes must be at least 2")
    weights = models.ResNet18_Weights.DEFAULT if pretrained else None
    model = models.resnet18(weights=weights)
    model.fc = nn.Linear(model.fc.in_features, num_classes)
    return model


def save_checkpoint(
    path: str | Path,
    model: nn.Module,
    class_names: list[str],
    metadata: dict[str, Any] | None = None,
) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    checkpoint = {
        "architecture": "resnet18",
        "state_dict": model.state_dict(),
        "class_names": class_names,
        "image_size": IMAGE_SIZE,
        "mean": list(IMAGENET_MEAN),
        "std": list(IMAGENET_STD),
        "metadata": metadata or {},
    }
    torch.save(checkpoint, output)


def load_checkpoint(path: str | Path, device: torch.device | str = "cpu"):
    """Load a project checkpoint; return (model, class_names, checkpoint)."""
    checkpoint_path = Path(path)
    if not checkpoint_path.is_file():
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint_path}")
    try:
        checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
    except TypeError:  # compatibility with older PyTorch versions
        checkpoint = torch.load(checkpoint_path, map_location=device)
    required = {"architecture", "state_dict", "class_names"}
    if not isinstance(checkpoint, dict) or not required.issubset(checkpoint):
        raise ValueError("Invalid checkpoint format. Train the model with this project first.")
    if checkpoint["architecture"] != "resnet18":
        raise ValueError(f"Unsupported architecture: {checkpoint['architecture']}")
    class_names = checkpoint["class_names"]
    if not isinstance(class_names, list) or len(class_names) < 2:
        raise ValueError("Checkpoint contains invalid class names.")
    model = create_model(num_classes=len(class_names), pretrained=False)
    model.load_state_dict(checkpoint["state_dict"])
    model.to(device)
    model.eval()
    return model, class_names, checkpoint
