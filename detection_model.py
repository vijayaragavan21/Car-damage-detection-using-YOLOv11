from pathlib import Path
from ultralytics import YOLO


DEFAULT_MODEL_PATH = Path("models/yolo11_car_damage.pt")


def create_dataset_structure(base_dir: str = "dataset"):
    """Create a YOLO dataset folder scaffold for manual dataset copy."""
    base = Path(base_dir)
    folders = [
        base / "train" / "images",
        base / "train" / "labels",
        base / "val" / "images",
        base / "val" / "labels",
        base / "test" / "images",
        base / "test" / "labels",
    ]
    for folder in folders:
        folder.mkdir(parents=True, exist_ok=True)


class CarDamageDetector:
    def __init__(self, model_path: str | Path = DEFAULT_MODEL_PATH):
        self.model_path = Path(model_path)
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Model not found at '{self.model_path}'. "
                "Copy your trained YOLOv11 weights file to this path."
            )
        try:
            self.model = YOLO(str(self.model_path))
        except Exception as exc:
            if "C3k2" in str(exc):
                raise RuntimeError(
                    "Your model requires a newer ultralytics version. "
                    "Run: python -m pip install -U ultralytics"
                ) from exc
            raise

    def detect(self, image_path: str | Path, conf: float = 0.25):
        results = self.model.predict(source=str(image_path), conf=conf, verbose=False)
        if not results:
            return []
        names = results[0].names
        classes = results[0].boxes.cls.tolist() if results[0].boxes is not None else []
        return [names[int(cls_id)] for cls_id in classes]

    def train(self, data: str, epochs: int = 100, imgsz: int = 640):
        return self.model.train(data=data, epochs=epochs, imgsz=imgsz, project="runs/detect")