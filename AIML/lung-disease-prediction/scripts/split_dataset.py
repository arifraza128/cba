"""Create train/val/test folders from input_dir/<class_name>/* images.

This performs an image-level split, not a patient-level split. Do not use it
when multiple images can belong to the same patient; split by patient instead.
"""
import argparse
import random
import shutil
from pathlib import Path

VALID_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def main():
    parser = argparse.ArgumentParser(description="Split an unsplit class-folder image dataset.")
    parser.add_argument("--input-dir", required=True, help="Input folder: input/<class_name>/*")
    parser.add_argument("--output-dir", required=True, help="Output folder for train/val/test")
    parser.add_argument("--train", type=float, default=0.70)
    parser.add_argument("--val", type=float, default=0.15)
    parser.add_argument("--test", type=float, default=0.15)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--copy", action="store_true", help="Copy files instead of moving them")
    args = parser.parse_args()

    ratios = [args.train, args.val, args.test]
    if any(value <= 0 for value in ratios) or abs(sum(ratios) - 1.0) > 1e-6:
        raise SystemExit("Train/val/test ratios must all be positive and sum to 1.0.")

    source = Path(args.input_dir)
    output = Path(args.output_dir)
    if not source.is_dir():
        raise SystemExit(f"Input folder not found: {source}")
    classes = sorted(p for p in source.iterdir() if p.is_dir())
    if len(classes) < 2:
        raise SystemExit("Input folder must contain at least two class folders.")

    randomizer = random.Random(args.seed)
    transfer = shutil.copy2 if args.copy else shutil.move
    for class_dir in classes:
        images = sorted(p for p in class_dir.rglob("*") if p.is_file() and p.suffix.lower() in VALID_EXTENSIONS)
        if len(images) < 3:
            raise SystemExit(f"Class '{class_dir.name}' needs at least 3 images; found {len(images)}.")
        randomizer.shuffle(images)
        n = len(images)
        n_train = max(1, int(n * args.train))
        n_val = max(1, int(n * args.val))
        if n_train + n_val >= n:
            n_train, n_val = n - 2, 1
        partitions = {
            "train": images[:n_train],
            "val": images[n_train:n_train + n_val],
            "test": images[n_train + n_val:],
        }
        for split, split_images in partitions.items():
            target = output / split / class_dir.name
            target.mkdir(parents=True, exist_ok=True)
            for image_path in split_images:
                transfer(str(image_path), str(target / image_path.name))
        print(f"{class_dir.name}: " + ", ".join(f"{k}={len(v)}" for k, v in partitions.items()))

    print(f"Dataset split written to: {output.resolve()}")
    if not args.copy:
        print("Note: source images were moved. Use --copy to keep the original files.")
    print("Reminder: this is image-level splitting; patient-level separation is safer for medical images.")


if __name__ == "__main__":
    main()
