from pathlib import Path
from typing import Dict, Tuple

from PIL import Image, UnidentifiedImageError
from torch.utils.data import DataLoader
from torchvision import datasets, transforms

IMAGE_SIZE = 224
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)
VALID_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def validate_dataset_layout(data_dir: str | Path) -> Dict[str, list[str]]:
    """Validate train/val/test class folders and return class names by split."""
    root = Path(data_dir)
    if not root.exists():
        raise FileNotFoundError(f"Dataset directory not found: {root}")

    # Check all split directories first so a missing split is reported clearly.
    for split in ("train", "val", "test"):
        split_dir = root / split
        if not split_dir.is_dir():
            raise FileNotFoundError(
                f"Missing split folder: {split_dir}. Expected train/, val/, and test/."
            )

    class_map: Dict[str, list[str]] = {}
    for split in ("train", "val", "test"):
        split_dir = root / split
        classes = sorted(p.name for p in split_dir.iterdir() if p.is_dir())
        if len(classes) < 2:
            raise ValueError(f"{split_dir} must contain at least two class folders.")
        class_map[split] = classes

    expected = class_map["train"]
    for split in ("val", "test"):
        if class_map[split] != expected:
            raise ValueError(
                f"Class folders differ: train={expected}, {split}={class_map[split]}. "
                "Every split must contain the same class folders."
            )
    return class_map


def _check_images(dataset: datasets.ImageFolder, split: str) -> None:
    if not dataset.samples:
        raise ValueError(f"No supported images found in the {split} split.")
    # ImageFolder filters by known extensions. Verify files can be opened now,
    # so training does not fail halfway through due to a corrupt image.
    bad_files = []
    for path, _ in dataset.samples:
        try:
            with Image.open(path) as img:
                img.verify()
        except (OSError, UnidentifiedImageError, ValueError):
            bad_files.append(path)
            if len(bad_files) >= 10:
                break
    if bad_files:
        preview = "\n".join(bad_files)
        raise ValueError(f"Unreadable image(s) in {split} split (showing up to 10):\n{preview}")


def build_dataloaders(
    data_dir: str | Path,
    batch_size: int = 16,
    num_workers: int = 0,
) -> Tuple[Dict[str, DataLoader], list[str]]:
    """Create loaders from data_dir/{train,val,test}/{class_name}/image files."""
    validate_dataset_layout(data_dir)

    train_transform = transforms.Compose([
        transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
        # Mild rotation only; no horizontal flip because laterality can matter.
        transforms.RandomRotation(degrees=5),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])
    eval_transform = transforms.Compose([
        transforms.Resize((IMAGE_SIZE, IMAGE_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])

    datasets_by_split = {
        "train": datasets.ImageFolder(Path(data_dir) / "train", transform=train_transform),
        "val": datasets.ImageFolder(Path(data_dir) / "val", transform=eval_transform),
        "test": datasets.ImageFolder(Path(data_dir) / "test", transform=eval_transform),
    }
    class_names = datasets_by_split["train"].classes
    for split, dataset in datasets_by_split.items():
        if dataset.classes != class_names:
            raise ValueError(f"Class-to-index mapping mismatch in {split} split.")
        _check_images(dataset, split)

    loaders = {
        split: DataLoader(
            dataset,
            batch_size=batch_size,
            shuffle=(split == "train"),
            num_workers=num_workers,
            pin_memory=False,
        )
        for split, dataset in datasets_by_split.items()
    }
    return loaders, class_names
