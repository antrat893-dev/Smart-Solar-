

import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers

IMG_SIZE = (224, 224)   
BATCH_SIZE = 8          
EPOCHS = 15
CLASS_NAMES = ["full_sun", "partial_shade", "heavy_shade"]

# Optional 4th class: if shading_dataset/train/not_a_roof has photos
# (selfie, table, room, food, road, wall ...), it is trained as well and the
# backend then rejects non-roof uploads. Without that folder, nothing changes.
import os as _os
_NOT_ROOF_DIR = _os.path.join("shading_dataset", "train", "not_a_roof")
if _os.path.isdir(_NOT_ROOF_DIR) and any(_os.scandir(_NOT_ROOF_DIR)):
    CLASS_NAMES.append("not_a_roof")
print("Training classes:", CLASS_NAMES)

TRAIN_DIR = "shading_dataset/train"
VAL_DIR = "shading_dataset/val"

# Class weights: not_a_roof usually has far more photos than the roof classes.
# Without weights the model would just lean towards the biggest class.
_IMG_EXT = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
_counts = {}
for _name in CLASS_NAMES:
    _d = _os.path.join(TRAIN_DIR, _name)
    _counts[_name] = sum(1 for f in _os.listdir(_d) if f.lower().endswith(_IMG_EXT)) if _os.path.isdir(_d) else 0
print("Train photos per class:", _counts)
_total = sum(_counts.values())
CLASS_WEIGHT = {i: _total / (len(CLASS_NAMES) * max(_counts[n], 1)) for i, n in enumerate(CLASS_NAMES)}
print("Class weights:", CLASS_WEIGHT)


train_ds = keras.utils.image_dataset_from_directory(
    TRAIN_DIR,
    labels="inferred",
    label_mode="categorical",
    class_names=CLASS_NAMES,
    image_size=IMG_SIZE,
    batch_size=BATCH_SIZE,
    shuffle=True,
    seed=42,
)

val_ds = keras.utils.image_dataset_from_directory(
    VAL_DIR,
    labels="inferred",
    label_mode="categorical",
    class_names=CLASS_NAMES,
    image_size=IMG_SIZE,
    batch_size=BATCH_SIZE,
    shuffle=False,
)


data_augmentation = keras.Sequential([
    layers.RandomFlip("horizontal"),
    layers.RandomRotation(0.1),          
    layers.RandomBrightness(0.2),        
    layers.RandomZoom(0.1),
], name="data_augmentation")

train_ds = train_ds.map(
    lambda x, y: (data_augmentation(x, training=True), y),
    num_parallel_calls=tf.data.AUTOTUNE,
)


AUTOTUNE = tf.data.AUTOTUNE
train_ds = train_ds.prefetch(buffer_size=AUTOTUNE)
val_ds = val_ds.cache().prefetch(buffer_size=AUTOTUNE)


base_model = keras.applications.MobileNetV2(
    input_shape=IMG_SIZE + (3,),
    include_top=False,          
    weights="imagenet",
)
base_model.trainable = False    

inputs = keras.Input(shape=IMG_SIZE + (3,))
x = layers.Rescaling(scale=1.0 / 127.5, offset=-1.0, name="rescale_to_mobilenet_range")(inputs)
x = base_model(x, training=False)
x = layers.GlobalAveragePooling2D()(x)
x = layers.Dropout(0.3)(x)
x = layers.Dense(64, activation="relu")(x)
x = layers.Dropout(0.2)(x)
outputs = layers.Dense(len(CLASS_NAMES), activation="softmax")(x)

model = keras.Model(inputs, outputs)

model.compile(
    optimizer=keras.optimizers.Adam(learning_rate=1e-3),
    loss="categorical_crossentropy",
    metrics=["accuracy"],
)

model.summary()

early_stop = keras.callbacks.EarlyStopping(
    monitor="val_accuracy", patience=5, restore_best_weights=True
)

history = model.fit(
    train_ds,
    validation_data=val_ds,
    epochs=EPOCHS,
    callbacks=[early_stop],
    class_weight=CLASS_WEIGHT,
)

val_loss, val_acc = model.evaluate(val_ds)
print(f"\nValidation accuracy after initial training: {val_acc:.4f}")


FINE_TUNE_AT = 100  

base_model.trainable = True
for layer in base_model.layers[:FINE_TUNE_AT]:
    layer.trainable = False  

model.compile(
    optimizer=keras.optimizers.Adam(learning_rate=1e-5),  
    loss="categorical_crossentropy",
    metrics=["accuracy"],
)

fine_tune_epochs = 10
history_fine = model.fit(
    train_ds,
    validation_data=val_ds,
    epochs=fine_tune_epochs,
    callbacks=[early_stop],
    class_weight=CLASS_WEIGHT,
)

val_loss, val_acc = model.evaluate(val_ds)
print(f"\nFinal validation accuracy after fine-tuning: {val_acc:.4f}")

# Per-class accuracy on the validation set (shows which class is weak)
import numpy as _np
_y_true = _np.concatenate([_np.argmax(y.numpy(), axis=1) for _, y in val_ds])
_y_pred = _np.argmax(model.predict(val_ds, verbose=0), axis=1)
print("\nPer-class validation accuracy:")
for _i, _n in enumerate(CLASS_NAMES):
    _m = _y_true == _i
    if _m.sum():
        print(f"  {_n:15s} {(_y_pred[_m] == _i).mean():.2f}  ({int(_m.sum())} photos)")

model.save("shading_classifier.h5")
print("Saved: shading_classifier.h5")


import json
with open("shading_class_names.json", "w") as f:
    json.dump(CLASS_NAMES, f)
print("Saved: shading_class_names.json")
