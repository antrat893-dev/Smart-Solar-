

import sys
import json
import numpy as np
from tensorflow import keras

MODEL_PATH = "shading_classifier.h5"
CLASS_NAMES_PATH = "shading_class_names.json"
IMG_SIZE = (224, 224)


def predict_shading(image_path):
    model = keras.models.load_model(MODEL_PATH)
    with open(CLASS_NAMES_PATH) as f:
        class_names = json.load(f)

    img = keras.utils.load_img(image_path, target_size=IMG_SIZE)
    img_array = keras.utils.img_to_array(img)
    img_array = np.expand_dims(img_array, axis=0) 

    probs = model.predict(img_array, verbose=0)[0]  

    predicted_idx = int(np.argmax(probs))
    predicted_class = class_names[predicted_idx]
    confidence = float(probs[predicted_idx])

    
    breakdown = {cls: float(p) for cls, p in zip(class_names, probs)}

    return {
        "predicted_class": predicted_class,
        "confidence": confidence,
        "breakdown": breakdown,
        "low_confidence": confidence < 0.6,  
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python predict_shading.py path/to/photo.jpg")
        sys.exit(1)

    result = predict_shading(sys.argv[1])
    print(f"\nPredicted shading: {result['predicted_class']}  "
          f"(confidence: {result['confidence']:.1%})")
    print("Full breakdown:")
    for cls, p in result["breakdown"].items():
        print(f"  {cls:16s} {p:.1%}")
    if result["low_confidence"]:
        print("\n⚠️  Low confidence — consider asking the user to confirm "
              "or upload a clearer photo.")
