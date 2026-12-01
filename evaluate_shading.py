
import json
import os

import numpy as np
import tensorflow as tf

keras = tf.keras
from sklearn.metrics import classification_report, confusion_matrix, f1_score

IMG_SIZE = (224, 224)       # same as training
BATCH_SIZE = 8
TRAIN_DIR = os.path.join("shading_dataset", "train")
VAL_DIR = os.path.join("shading_dataset", "val")

# Model + class names: use the backend copy (the one the app really uses)
BACKEND = os.path.join("backend", "backend")
MODEL_PATH = os.path.join(BACKEND, "shading_classifier.h5")
NAMES_PATH = os.path.join(BACKEND, "shading_class_names.json")
if not os.path.exists(MODEL_PATH):          # fallback: files in C:\ML itself
    MODEL_PATH, NAMES_PATH = "shading_classifier.h5", "shading_class_names.json"

with open(NAMES_PATH) as f:
    CLASS_NAMES = json.load(f)
print("Model :", MODEL_PATH)
print("Classes:", CLASS_NAMES)

# compile=False: we only need predictions, not the training setup
model = keras.models.load_model(MODEL_PATH, compile=False)


def load(folder):
    # shuffle=False keeps labels and predictions in the same order
    return keras.utils.image_dataset_from_directory(
        folder,
        labels="inferred",
        label_mode="int",
        class_names=CLASS_NAMES,
        image_size=IMG_SIZE,
        batch_size=BATCH_SIZE,
        shuffle=False,
    )


def predict(ds):
    y_true = np.concatenate([y.numpy() for _, y in ds])
    y_pred = np.argmax(model.predict(ds, verbose=0), axis=1)
    return y_true, y_pred


lines = []


def out(text=""):
    print(text)
    lines.append(text)


labels = list(range(len(CLASS_NAMES)))

# ---------- Validation ----------
y_true, y_pred = predict(load(VAL_DIR))
val_acc = (y_true == y_pred).mean()
macro_f1 = f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)

out("=== VALIDATION REPORT ===")
out(f"Total val photos : {len(y_true)}")
out(f"Accuracy         : {val_acc:.3f}  (misleading: not_a_roof dominates)")
out(f"Macro F1 (all)   : {macro_f1:.3f}")

# Macro F1 for the 3 roof-shading classes only (ignores not_a_roof)
roof_labels = [i for i, n in enumerate(CLASS_NAMES) if n != "not_a_roof"]
roof_f1 = f1_score(y_true, y_pred, labels=roof_labels, average="macro", zero_division=0)
out(f"Macro F1 (roof classes only) : {roof_f1:.3f}")
out()
out(classification_report(
    y_true, y_pred, labels=labels, target_names=CLASS_NAMES,
    digits=2, zero_division=0,
))
out("(support = number of val photos in that class; very small support = not reliable)")

cm = confusion_matrix(y_true, y_pred, labels=labels)
out()
out("Confusion matrix (rows = actual, columns = predicted):")
header = " " * 15 + "".join(f"{n[:12]:>14}" for n in CLASS_NAMES)
out(header)
for i, n in enumerate(CLASS_NAMES):
    out(f"{n:15s}" + "".join(f"{v:14d}" for v in cm[i]))

# ---------- Train vs Val (overfitting check) ----------
tr_true, tr_pred = predict(load(TRAIN_DIR))
train_acc = (tr_true == tr_pred).mean()
train_f1 = f1_score(tr_true, tr_pred, labels=labels, average="macro", zero_division=0)
out()
out("=== TRAIN vs VALIDATION (no augmentation) ===")
out(f"Train accuracy: {train_acc:.3f}   Train macro F1: {train_f1:.3f}")
out(f"Val   accuracy: {val_acc:.3f}   Val   macro F1: {macro_f1:.3f}")
out(f"Macro F1 gap (train - val): {train_f1 - macro_f1:+.3f}")
out("A large positive gap = model does much better on photos it has seen = overfitting.")
out("Note: val set was also used for early stopping / best-weights choice,")
out("so val numbers are slightly optimistic.")

with open("evaluation_report.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("\nSaved: evaluation_report.txt")

# ---------- Confusion matrix image (optional) ----------
try:
    import importlib

    matplotlib = importlib.import_module("matplotlib")
    matplotlib.use("Agg")
    plt = importlib.import_module("matplotlib.pyplot")

    fig, ax = plt.subplots(figsize=(6, 5))
    ax.imshow(cm, cmap="Blues")
    ax.set_xticks(labels)
    ax.set_yticks(labels)
    ax.set_xticklabels(CLASS_NAMES, rotation=30, ha="right")
    ax.set_yticklabels(CLASS_NAMES)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    ax.set_title("Shading CNN - validation confusion matrix")
    for i in labels:
        for j in labels:
            ax.text(j, i, cm[i, j], ha="center", va="center",
                    color="white" if cm[i, j] > cm.max() / 2 else "black")
    fig.tight_layout()
    fig.savefig("confusion_matrix.png", dpi=150)
    print("Saved: confusion_matrix.png")
except ImportError:
    print("matplotlib not installed - confusion_matrix.png skipped (table above is enough).")
