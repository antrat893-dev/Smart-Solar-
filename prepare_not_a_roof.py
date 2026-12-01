"""
Fills shading_dataset\\train\\not_a_roof and shading_dataset\\val\\not_a_roof
with non-roof photos (objects, animals, furniture, etc.).

Run from C:\\ML (venv312 active):
    pip install tensorflow-datasets
    python prepare_not_a_roof.py

Source: Caltech-101 (public object dataset, ~130 MB download, one time).
Building/roof-like categories are skipped. Output size: 260 train + 65 val.

Your own non-roof photos (tree, window, sky, room, road, screenshot, diagram)
can simply be copied into the same two folders afterwards -- the more
variety, the better.
"""
import os
import random

import numpy as np
import tensorflow_datasets as tfds
from PIL import Image

OUT = "shading_dataset"
N_TRAIN, N_VAL = 260, 65
SKIP = {  # anything that could contain a roof / terrace
    "pagoda", "minaret", "gazebo", "buddha", "ferry", "Faces", "Faces_easy",
    "BACKGROUND_Google", "windsor_chair",
}

random.seed(42)
ds, info = tfds.load("caltech101", split="train+test", with_info=True, as_supervised=True)
names = info.features["label"].names

# pick evenly across categories so no single object dominates
by_class = {}
for img, label in tfds.as_numpy(ds):
    n = names[int(label)]
    if n in SKIP:
        continue
    by_class.setdefault(n, []).append(img)

per_class = max(1, (N_TRAIN + N_VAL) // len(by_class) + 1)
pool = []
for n, imgs in by_class.items():
    random.shuffle(imgs)
    pool += [(n, im) for im in imgs[:per_class]]
random.shuffle(pool)
pool = pool[: N_TRAIN + N_VAL]

for split, items in (("train", pool[:N_TRAIN]), ("val", pool[N_TRAIN:])):
    folder = os.path.join(OUT, split, "not_a_roof")
    os.makedirs(folder, exist_ok=True)
    for i, (n, im) in enumerate(items):
        Image.fromarray(np.asarray(im)).convert("RGB").save(os.path.join(folder, f"caltech_{n}_{i}.jpg"), quality=92)
    print(f"{split}: {len(items)} photos -> {folder}")
print("Done.")
