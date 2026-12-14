import ast
import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database" / "app.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
DATASET_YAML = BASE_DIR / "dataset" / "dataset.yaml"


def parse_class_names(yaml_path: Path) -> list[str]:
    if not yaml_path.exists():
        raise FileNotFoundError(f"Missing dataset file: {yaml_path}")

    text = yaml_path.read_text(encoding="utf-8", errors="ignore")

    # 1) Preferred: parse full YAML if available.
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text) or {}
        names = data.get("names")
        if isinstance(names, list) and names:
            return [str(name) for name in names]
        if isinstance(names, dict) and names:
            return [str(v) for _, v in sorted(names.items(), key=lambda item: int(item[0]))]
        if isinstance(data.get("nc"), int) and data["nc"] > 0:
            return [f"class_{idx}" for idx in range(data["nc"])]
    except Exception:
        pass

    # 2) Fallback: parse inline "names: [...]" even with extra spaces.
    inline_match = re.search(r"^\s*names\s*:\s*(\[.*\])\s*$", text, flags=re.MULTILINE)
    if inline_match:
        names = ast.literal_eval(inline_match.group(1))
        if isinstance(names, list) and names:
            return [str(name) for name in names]

    # 3) Fallback: parse block format:
    # names:
    #   0: class_a
    #   1: class_b
    block_match = re.search(r"^\s*names\s*:\s*$([\s\S]*)", text, flags=re.MULTILINE)
    if block_match:
        block_lines = block_match.group(1).splitlines()
        parsed = []
        for line in block_lines:
            if not line.strip():
                continue
            if re.match(r"^\s*[a-zA-Z_]+\s*:", line):
                break
            m = re.match(r"^\s*\d+\s*:\s*(.+?)\s*$", line)
            if m:
                parsed.append(m.group(1).strip("'\""))
        if parsed:
            return parsed

    raise ValueError(
        "Could not parse class names from dataset.yaml. "
        "Ensure it has either 'names: [..]' or a block 'names:' mapping."
    )


def ensure_workshop_table(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS workshops(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            owner_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT,
            address TEXT NOT NULL,
            city TEXT NOT NULL,
            state TEXT NOT NULL,
            pincode TEXT NOT NULL,
            latitude REAL,
            longitude REAL,
            rating REAL,
            experience_years INTEGER,
            markup REAL,
            image_url TEXT,
            car_types TEXT NOT NULL,
            pricing TEXT NOT NULL,
            base_price_version TEXT,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()


def build_workshops(class_names: list[str]) -> list[dict]:
    workshop_profiles = [
    ("SRI MURUGAN AUTO CARE", "Kumaran", "+91-9865404056", "autocare.prime@example.com",
     "Kadayampatti Pirivu", "Bhavani", "Tamil Nadu", "638312", 11.455, 77.683, 4.6, 12),

    ("SM CAR CARE THEVUR", "Sugumar", "+91-9876543202", "metro.dent@example.com",
     "GQC4+QW8, Thevur", "Thevur", "Tamil Nadu", "637104", 11.431, 77.692, 4.4, 9),

    ("ANBU AUTO WORKS", "Anbu", "+91-9944391962", "highway.motors@example.com",
     "Chithar, Erode, SH-20, Thoppur Mettur Dam Bhavani Erode Road", "Erode", "Tamil Nadu", "638311", 11.787, 77.800, 4.7, 15),

    ("Sri Vinayaga Auto Care", "Vinayagam", "+91-9788911815", "city.bodyworks@example.com",
     "Pallakkapalayam", "Komarapalayam", "Tamil Nadu", "637303", 11.447, 77.694, 4.5, 10),

    ("Sri Murugan Motors", "Sethupathi", "+91-9876543205", "rapid.repair@example.com",
     "Pallipalayam - Sankari Rd, next to Gowri Theatre", "Komarapalayam", "Tamil Nadu", "638183", 11.341, 77.727, 4.3, 8),
]
    # Baseline market-like prices for dataset.yaml damage labels (INR).
    base_prices = {
        "bumper_damage": 14000,
        "door_damage": 22000,
        "windshield_damage": 18000,
        "headlight_damage": 9000,
        "taillight_damage": 7000,
        "hood_damage": 26000,
        "fender_damage": 16000,
        "side_mirror_damage": 5500,
        "roof_damage": 28000,
    }
    workshop_markup = {
        "SRI MURUGAN AUTO CARE": 1.00,
        "SM CAR CARE THEVUR": 0.95,
        "ANBU AUTO WORKS": 1.05,
        "Sri Vinayaga Auto car Care": 0.98,
        "Sri Murugan Motors": 1.08,
    }

    car_types = ["Sedan", "SUV", "Hatchback", "Coupe", "Luxury", "Electric"]
    workshops = []
    for (name, owner, phone, email, address, city, state, pincode, lat, lon, rating, experience ) in workshop_profiles:
        pricing = {}
        markup = workshop_markup.get(name, 1.0)
        for cls_name in class_names:
            normalized = cls_name.strip().lower()
            base_price = base_prices.get(normalized, 15000)
            pricing[cls_name] = int(round(base_price * markup, -2))

        workshops.append(
            {
                "name": name,
                "owner_name": owner,
                "phone": phone,
                "email": email,
                "address": address,
                "city": city,
                "state": state,
                "pincode": pincode,
                "image_url": "",
                "car_types": car_types,
                "pricing": pricing,
                "latitude": lat,
                "longitude": lon,
                "rating": rating,
                "experience_years": experience,
                "markup": markup,
                "base_price_version": "v1_2026",
            }
        )
    return workshops


def seed_workshops():
    class_names = parse_class_names(DATASET_YAML)
    workshops = build_workshops(class_names)

    conn = sqlite3.connect(str(DB_PATH))
    ensure_workshop_table(conn)
    cur = conn.cursor()
    cur.execute("DELETE FROM workshops")

    now = datetime.now().isoformat()
    for ws in workshops:
        cur.execute(
            """
            INSERT INTO workshops (
                name, owner_name, phone, email, address, city, state, pincode,
                latitude, longitude, rating, experience_years, markup,
                image_url, car_types, pricing, base_price_version, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                 ws["name"],
                 ws["owner_name"],
                 ws["phone"],
                 ws["email"],
                 ws["address"],
                 ws["city"],
                 ws["state"],
                 ws["pincode"],
                 ws["latitude"],
                 ws["longitude"],
                 ws["rating"],
                 ws["experience_years"],
                 ws["markup"],
                 ws["image_url"],
                 json.dumps(ws["car_types"]),
                 json.dumps(ws["pricing"]),
                 ws["base_price_version"],
                 now,
            ),
        )

    conn.commit()
    conn.close()
    print(f"Inserted {len(workshops)} workshops with {len(class_names)} damage-class prices each.")


if __name__ == "__main__":
    seed_workshops()
