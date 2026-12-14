# Car Damage Detection Application

A Streamlit web application for AI-based car damage detection, workshop registration, and repair cost estimation using a local YOLO model.

## Features

1. **Homepage** - Overview of the detection workflow
2. **User Authentication** - Login and registration
3. **Damage Detection** - Upload a car image and detect damaged parts locally
4. **Workshop Quotes** - Compare repair estimates from registered workshops
5. **Workshop Registration** - Workshops can register with part-wise pricing

## Installation

1. **Clone or open the project**
```bash
cd car-damage-detection
```

2. **Create virtual environment (recommended)**
```bash
python -m venv venv
# On Windows
venv\Scripts\activate
# On Linux/Mac
source venv/bin/activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Add the trained model**
Place your trained weights at:

`models/yolo11_car_damage.pt`

## Running the Application

```bash
python -m streamlit run streamlit_app.py
```

Open the URL shown in the terminal (usually `http://localhost:8501`).

## Training the Model

1. Prepare your dataset in YOLO format under `dataset/`
2. Update `dataset/dataset.yaml`
3. Train:
```bash
python train_model.py
```
4. Copy the best weights to `models/yolo11_car_damage.pt`

## Project Structure

```
car-damage-detection/
├── streamlit_app.py       # Main Streamlit application
├── detection_model.py     # Local YOLO detection wrapper
├── seed_workshops.py      # Default workshop seed data
├── train_model.py         # Training script
├── requirements.txt       # Python dependencies
├── database/
│   └── app.db             # SQLite database
├── dataset/
│   └── dataset.yaml       # Dataset classes and repair cost estimates
└── models/
    └── yolo11_car_damage.pt
```

## Usage

1. Register or login
2. Open **Damage Detection**
3. Upload a car image and analyze damage
4. View workshop-wise repair quotes
5. Register workshops from **Workshop Registration**

## Technologies Used

- **Frontend/App**: Streamlit
- **AI Model**: YOLO (Ultralytics)
- **Database**: SQLite

## License

This project is provided as-is for educational and development purposes.
