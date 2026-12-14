# Quick Start Guide

## Setup Instructions

1. **Install Dependencies**
```bash
pip install -r requirements.txt
```

2. **Run the Application**
```bash
python -m streamlit run streamlit_app.py
```

3. **Access the Application**
- Open the Streamlit URL shown in the terminal (usually `http://localhost:8501`)
- Register a new account
- Login and start using the features

## Features Overview

### 1. Homepage
- Overview of the platform
- Upload -> Detect -> Quote workflow

### 2. User Authentication
- Register new account
- Login/Logout functionality

### 3. Damage Detection
- Upload a car image
- Local AI-powered damage detection
- View detected damaged parts
- Get repair quotes from workshops

### 4. Workshop Registration
- Register workshop details
- Add pricing for supported damage parts

## Training the Model

1. **Prepare Dataset**
- Structure: `dataset/train/images/`, `dataset/train/labels/`
- Format: YOLO format (class_id x_center y_center width height)

2. **Train Model**
```bash
python train_model.py
```

3. **Use Trained Model**
- Copy the best weights to `models/yolo11_car_damage.pt`
- The app will use it automatically for detection

## Notes

- The app requires a trained model at `models/yolo11_car_damage.pt`
- Workshop pricing is stored in SQLite and can be seeded with `python seed_workshops.py`
- Default workshops are auto-seeded on first run if the database is empty
