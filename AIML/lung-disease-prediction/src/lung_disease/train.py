import argparse
import json
from pathlib import Path

import torch
from torch import nn
from torch.optim import AdamW

from .data import build_dataloaders
from .metrics import calculate_metrics, save_confusion_matrix, save_metrics
from .model import create_model, save_checkpoint


def parse_args():
    parser = argparse.ArgumentParser(description="Train a chest X-ray image classifier (research prototype).")
    parser.add_argument("--data-dir", default="data/chest_xray", help="Folder containing train/, val/, and test/.")
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--output-dir", default="models")
    parser.add_argument("--num-workers", type=int, default=0)
    parser.add_argument("--no-pretrained", action="store_true", help="Train from random initialisation (no weight download).")
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


def run_epoch(model, loader, criterion, device, optimizer=None):
    training = optimizer is not None
    model.train(training)
    total_loss, total = 0.0, 0
    all_true, all_pred = [], []
    for images, labels in loader:
        images, labels = images.to(device), labels.to(device)
        if training:
            optimizer.zero_grad(set_to_none=True)
        with torch.set_grad_enabled(training):
            logits = model(images)
            loss = criterion(logits, labels)
            if training:
                loss.backward()
                optimizer.step()
        predictions = logits.argmax(dim=1)
        batch_n = labels.size(0)
        total_loss += loss.item() * batch_n
        total += batch_n
        all_true.extend(labels.detach().cpu().tolist())
        all_pred.extend(predictions.detach().cpu().tolist())
    return total_loss / max(total, 1), all_true, all_pred


def main():
    args = parse_args()
    if args.epochs < 1 or args.batch_size < 1 or args.lr <= 0:
        raise SystemExit("epochs, batch-size, and lr must be positive.")
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}")

    loaders, class_names = build_dataloaders(args.data_dir, args.batch_size, args.num_workers)
    print(f"Classes: {class_names}")
    print("Samples:", {name: len(loader.dataset) for name, loader in loaders.items()})

    model = create_model(len(class_names), pretrained=not args.no_pretrained).to(device)
    train_targets = [label for _, label in loaders["train"].dataset.samples]
    class_counts = torch.bincount(torch.tensor(train_targets), minlength=len(class_names)).float()
    if torch.any(class_counts == 0):
        raise ValueError("Every class must contain at least one training image.")
    class_weights = (class_counts.sum() / (len(class_names) * class_counts)).to(device)
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    print("Training class counts:", {name: int(class_counts[i]) for i, name in enumerate(class_names)})
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    best_val_accuracy = -1.0
    history = []

    for epoch in range(1, args.epochs + 1):
        train_loss, y_train, p_train = run_epoch(model, loaders["train"], criterion, device, optimizer)
        val_loss, y_val, p_val = run_epoch(model, loaders["val"], criterion, device)
        val_metrics = calculate_metrics(y_val, p_val, class_names)
        row = {
            "epoch": epoch,
            "train_loss": train_loss,
            "train_accuracy": sum(a == b for a, b in zip(y_train, p_train)) / max(len(y_train), 1),
            "val_loss": val_loss,
            "val_accuracy": val_metrics["accuracy"],
            "val_macro_f1": val_metrics["macro_f1"],
        }
        history.append(row)
        print(
            f"Epoch {epoch:02d}/{args.epochs} | "
            f"train_loss={train_loss:.4f} | val_loss={val_loss:.4f} | "
            f"val_accuracy={val_metrics['accuracy']:.4f} | val_macro_f1={val_metrics['macro_f1']:.4f}"
        )
        if val_metrics["accuracy"] > best_val_accuracy:
            best_val_accuracy = val_metrics["accuracy"]
            save_checkpoint(
                output_dir / "best_model.pt",
                model,
                class_names,
                metadata={"best_epoch": epoch, "best_val_accuracy": best_val_accuracy},
            )

    (output_dir / "training_history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    print(f"Best validation accuracy: {best_val_accuracy:.4f}")

    # Final test evaluation uses only the checkpoint selected on validation data.
    from .model import load_checkpoint
    best_model, saved_classes, _ = load_checkpoint(output_dir / "best_model.pt", device)
    test_loss, y_test, p_test = run_epoch(best_model, loaders["test"], criterion, device)
    test_metrics = calculate_metrics(y_test, p_test, saved_classes)
    test_metrics["loss"] = test_loss
    test_metrics["warning"] = "Research/educational evaluation only; not evidence of clinical validity."
    save_metrics(test_metrics, output_dir / "test_metrics.json")
    save_confusion_matrix(y_test, p_test, saved_classes, output_dir / "test_confusion_matrix.png")
    print(f"Test accuracy: {test_metrics['accuracy']:.4f} | Test macro F1: {test_metrics['macro_f1']:.4f}")
    print(f"Saved checkpoint: {output_dir / 'best_model.pt'}")


if __name__ == "__main__":
    main()
