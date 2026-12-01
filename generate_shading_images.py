

import os
import random
from PIL import Image, ImageDraw, ImageFilter

random.seed(42)

CLASSES = ["full_sun", "partial_shade", "heavy_shade"]

SHADOW_COVERAGE = {"full_sun": (0.0, 0.05), "partial_shade": (0.25, 0.45), "heavy_shade": (0.55, 0.80)}

IMG_SIZE = 224
BASE_DIR = "shading_dataset"
SPLITS = {"train": 40, "val": 10} 


def make_roof_image(shadow_frac_range):
    """Draw a fake rooftop: base color + random shadow patches covering
    roughly `shadow_frac_range` of the area, plus a little texture noise."""
   
    base = tuple(random.randint(140, 190) + random.randint(-10, 10) for _ in range(3))
    img = Image.new("RGB", (IMG_SIZE, IMG_SIZE), base)
    draw = ImageDraw.Draw(img)

    target_frac = random.uniform(*shadow_frac_range)
    covered = 0.0
    total_area = IMG_SIZE * IMG_SIZE

    while covered / total_area < target_frac:
        w = random.randint(30, 100)
        h = random.randint(30, 100)
        x = random.randint(0, IMG_SIZE - w)
        y = random.randint(0, IMG_SIZE - h)
        darkness = random.randint(30, 90)  
        shadow_color = tuple(max(0, c - darkness) for c in base)
        draw.ellipse([x, y, x + w, y + h], fill=shadow_color)
        covered += (w * h) * 0.6 

    
    img = img.filter(ImageFilter.GaussianBlur(radius=2))
    return img


def main():
    for split, count in SPLITS.items():
        for cls in CLASSES:
            out_dir = os.path.join(BASE_DIR, split, cls)
            os.makedirs(out_dir, exist_ok=True)
            for i in range(count):
                img = make_roof_image(SHADOW_COVERAGE[cls])
                img.save(os.path.join(out_dir, f"{cls}_{i:03d}.jpg"), quality=90)
            print(f"{split}/{cls}: {count} images -> {out_dir}")

    print("\nDone. This is SYNTHETIC placeholder data for pipeline testing only.")
    print("Replace 'shading_dataset/' with real rooftop photos before real use.")


if __name__ == "__main__":
    main()
