# YOLOv11 Project Structure

Use this structure, then manually copy your dataset and trained model:

## Folders

- `dataset/train/images` -> training images
- `dataset/train/labels` -> training labels (`.txt`, YOLO format)
- `dataset/val/images` -> validation images
- `dataset/val/labels` -> validation labels
- `dataset/test/images` -> test images (optional)
- `dataset/test/labels` -> test labels (optional)
- `models/` -> trained model weights (`.pt`)

## Required Files

- `dataset/dataset.yaml` (already created)
- `models/yolo11_car_damage.pt` (you will add this manually)

## Run Training

```bash
python train_model.py
```

After training, copy the trained weight file to:

`models/yolo11_car_damage.pt`

## Run Streamlit App

```bash
python -m streamlit run streamlit_app.py
```

In the **Damage Detection** page, keep the weights path as:

`models/yolo11_car_damage.pt`

or change it to any other `.pt` path you use.