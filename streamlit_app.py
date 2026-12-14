import json
import sqlite3
import tempfile
import ast
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus

import streamlit as st
from detection_model import CarDamageDetector, DEFAULT_MODEL_PATH
from seed_workshops import seed_workshops


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database" / "app.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
LEGACY_DB_PATH = BASE_DIR / "database.db"
DATASET_YAML_PATH = BASE_DIR / "dataset" / "dataset.yaml"

def get_conn():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            email TEXT UNIQUE,
            phone TEXT,
            created_at TEXT  
        )
        """
    )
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
    # Ensure older databases created with minimal user schema still work.
    _ensure_users_schema(conn)
    conn.close()


def _ensure_users_schema(conn: sqlite3.Connection):
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(users)")
    columns = {row["name"] for row in cur.fetchall()}

    if "email" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN email TEXT")
    if "phone" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN phone TEXT")
    if "created_at" not in columns:
        cur.execute("ALTER TABLE users ADD COLUMN created_at TEXT")
    conn.commit()


def register_user(username: str, password: str, email: str = ""):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE username = ?", (username,))
    if cur.fetchone():
        conn.close()
        return False, "Username already exists"

    cur.execute("PRAGMA table_info(users)")
    table_info = cur.fetchall()
    columns = [row["name"] for row in table_info]
    email_required = any(row["name"] == "email" and row["notnull"] == 1 for row in table_info)
    email_value = (email or "").strip()
    if not email_value:
        base_email = f"{username}@local.user"
        email_value = base_email
        suffix = 1
        while True:
            cur.execute("SELECT id FROM users WHERE email = ?", (email_value,))
            if not cur.fetchone():
                break
            email_value = f"{username}+{suffix}@local.user"
            suffix += 1
    else:
        cur.execute("SELECT id FROM users WHERE email = ?", (email_value,))
        if cur.fetchone():
            conn.close()
            return False, "Email already exists"

    if "email" in columns:
        if email_required and not email_value:
            conn.close()
            return False, "Email is required for registration"
        try:
            cur.execute(
                "INSERT INTO users (username, password, email) VALUES (?, ?, ?)",
                (username, password, email_value),
            )
        except sqlite3.IntegrityError:
            conn.close()
            return False, "Registration failed: username or email already exists"
    else:
        try:
            cur.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
        except sqlite3.IntegrityError:
            conn.close()
            return False, "Registration failed: username already exists"

    conn.commit()
    conn.close()
    return True, "Registration successful"


def login_user(username: str, password: str):
    conn = get_conn()
    cur = conn.cursor()
    identifier = (username or "").strip()
    cur.execute(
        "SELECT id, username FROM users WHERE (username = ? OR email = ?) AND password = ?",
        (identifier, identifier, password),
    )
    user = cur.fetchone()
    conn.close()
    if user:
        return dict(user)
    return None


@st.cache_resource
def load_detector(model_path: str):
    return CarDamageDetector(model_path=model_path)


def detect_damage_locally(image_bytes: bytes):
    detector = load_detector(str(DEFAULT_MODEL_PATH))
    with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as temp_file:
        temp_file.write(image_bytes)
        temp_image_path = temp_file.name
    try:
        return detector.detect(temp_image_path)
    finally:
        Path(temp_image_path).unlink(missing_ok=True)


def create_workshop(form_data):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO workshops (
            name, owner_name, phone, email, address, city, state, pincode, image_url,
            car_types, pricing, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            form_data["name"],
            form_data["owner_name"],
            form_data["phone"],
            form_data["email"],
            form_data["address"],
            form_data["city"],
            form_data["state"],
            form_data["pincode"],
            form_data["image_url"],
            json.dumps(form_data["car_types"]),
            json.dumps(form_data["pricing"]),
            datetime.now().isoformat(),
        ),
    )
    conn.commit()
    conn.close()


def get_workshops():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM workshops ORDER BY id DESC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    for row in rows:
        row["car_types"] = json.loads(row["car_types"])
        row["pricing"] = json.loads(row["pricing"])
    return rows


def format_workshop_location(workshop: dict) -> str:
    return f"{workshop['address']}, {workshop['city']}, {workshop['state']} - {workshop['pincode']}"


def build_maps_link(workshop: dict) -> str:
    address = format_workshop_location(workshop)
    return f"https://www.google.com/maps/search/?api=1&query={quote_plus(address)}"


def build_call_link(phone: str) -> str:
    safe_number = re.sub(r"[^0-9+]", "", phone or "")
    return f"tel:{safe_number}" if safe_number else ""


def build_email_link(email: str) -> str:
    safe_email = (email or "").strip()
    return f"mailto:{safe_email}" if safe_email else ""


def normalize_workshop_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def apply_workshop_contact_overrides():
    # User-provided canonical locations for known workshops.
    overrides = {
        "srimuruganmotors": {
            "address": "Pallipalayam - Sankari Rd, next to Gowri Theatre",
            "city": "Komarapalayam",
            "state": "Tamil Nadu",
            "pincode": "638183",
            "image_url": "https://images.unsplash.com/photo-1580274455191-1c62238fa333?auto=format&fit=crop&w=1200&q=80",
        },
        "srivinayagaautocare": {
            "address": "Pallakkapalayam",
            "city": "Komarapalayam",
            "state": "Tamil Nadu",
            "pincode": "637303",
            "image_url": "https://images.unsplash.com/photo-1541443131876-44b03de101c5?auto=format&fit=crop&w=1200&q=80",
        },
        "anbuautoworks": {
            "address": "Chithar, SH-20, Thoppur Mettur Dam Bhavani Erode Road",
            "city": "Erode",
            "state": "Tamil Nadu",
            "pincode": "638311",
            "image_url": "https://images.unsplash.com/photo-1619642751034-765dfdf7c58e?auto=format&fit=crop&w=1200&q=80",
        },
        "smcarcarethevur": {
            "address": "GQC4+QW8, Thevur",
            "city": "Thevur",
            "state": "Tamil Nadu",
            "pincode": "637104",
            "image_url": "https://images.unsplash.com/photo-1530046339160-ce3e530c7d2f?auto=format&fit=crop&w=1200&q=80",
        },
        "srimuruganautocare": {
            "address": "Kadayampatti Pirivu",
            "city": "Bhavani",
            "state": "Tamil Nadu",
            "pincode": "638312",
            "image_url": "https://images.unsplash.com/photo-1487754180451-c456f719a1fc?auto=format&fit=crop&w=1200&q=80",
        },
    }

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, name, image_url FROM workshops")
    rows = [dict(r) for r in cur.fetchall()]
    updated = 0
    for row in rows:
        key = normalize_workshop_name(row.get("name", ""))
        override = overrides.get(key)
        if not override:
            continue
        image_url = (row.get("image_url") or "").strip() or override["image_url"]
        cur.execute(
            """
            UPDATE workshops
            SET address = ?, city = ?, state = ?, pincode = ?, image_url = ?
            WHERE id = ?
            """,
            (
                override["address"],
                override["city"],
                override["state"],
                override["pincode"],
                image_url,
                row["id"],
            ),
        )
        updated += 1
    conn.commit()
    conn.close()
    return updated


def get_damage_classes():
    if not DATASET_YAML_PATH.exists():
        return []
    text = DATASET_YAML_PATH.read_text(encoding="utf-8", errors="ignore")

    # 1) Try YAML parser first (supports list/dict style names).
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text) or {}
        names = data.get("names")
        if isinstance(names, list) and names:
            return [str(name) for name in names]
        if isinstance(names, dict) and names:
            return [str(v) for _, v in sorted(names.items(), key=lambda item: int(item[0]))]
    except Exception:
        pass

    # 2) Inline names: names: ['a', 'b']
    inline_match = re.search(r"^\s*names\s*:\s*(\[.*\])\s*$", text, flags=re.MULTILINE)
    if inline_match:
        try:
            names = ast.literal_eval(inline_match.group(1))
            if isinstance(names, list):
                return [str(n) for n in names]
        except Exception:
            pass

    # 3) Block style names:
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

    return []


def parse_cost_value(raw_value) -> float | None:
    """Parse workshop/dataset cost values into a numeric INR amount."""
    if raw_value is None:
        return None
    if isinstance(raw_value, (int, float)):
        value = float(raw_value)
        return value if value > 0 else None

    text = str(raw_value).strip()
    if not text:
        return None

    # Supports formats like "3500-9000", "3500 to 9000", or "4500".
    matches = re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))
    if not matches:
        return None
    numbers = [float(m) for m in matches]
    if len(numbers) >= 2:
        return (numbers[0] + numbers[1]) / 2.0
    return numbers[0] if numbers[0] > 0 else None


def get_dataset_repair_cost_estimates() -> dict[str, float]:
    """Read fallback INR estimates from dataset/dataset.yaml."""
    if not DATASET_YAML_PATH.exists():
        return {}

    text = DATASET_YAML_PATH.read_text(encoding="utf-8", errors="ignore")

    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text) or {}
        raw_costs = data.get("workshop_repair_cost_estimate_inr")
        if isinstance(raw_costs, dict):
            parsed: dict[str, float] = {}
            for part, value in raw_costs.items():
                numeric = parse_cost_value(value)
                if numeric is not None:
                    parsed[str(part)] = numeric
            if parsed:
                return parsed
    except Exception:
        pass

    # Fallback parser for partially malformed YAML:
    # reads lines inside workshop_repair_cost_estimate_inr block.
    block_match = re.search(
        r"^\s*workshop_repair_cost_estimate_inr\s*:\s*$([\s\S]*)",
        text,
        flags=re.MULTILINE,
    )
    if not block_match:
        return {}

    parsed: dict[str, float] = {}
    for line in block_match.group(1).splitlines():
        if not line.strip():
            continue
        # End when a new top-level YAML key begins.
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*\s*:\s*$", line):
            break
        m = re.match(r"^\s{2}([^:#]+)\s*:\s*(.+?)\s*$", line)
        if not m:
            continue
        part = m.group(1).strip()
        value = m.group(2).strip().strip("'\"")
        numeric = parse_cost_value(value)
        if numeric is not None:
            parsed[part] = numeric
    return parsed


def normalize_label(label: str) -> str:
    return "".join(ch.lower() for ch in label if ch.isalnum())


def is_quotable_part(part: str) -> bool:
    """Exclude model 'undefined' predictions from automatic workshop quotes."""
    return normalize_label(part) != "undefined"


def tokenize_label(label: str) -> set[str]:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", " ", label.lower()).strip()
    if not cleaned:
        return set()
    tokens = {t for t in cleaned.split() if len(t) > 1}
    # Normalize common synonyms used by different models/datasets.
    synonym_map = {
        "window": "windscreen",
        "glass": "windscreen",
        "windshield": "windscreen",
        "mirror": "sidemirror",
        "side": "sidemirror",
        "tail": "taillight",
        "rearlight": "taillight",
        "headlamp": "headlight",
        "lamp": "light",
        "quarterpanel": "quaterpanel",
    }
    normalized_tokens = set()
    for token in tokens:
        normalized_tokens.add(synonym_map.get(token, token))
    return normalized_tokens


def map_prediction_to_dataset_class(predicted_label: str, dataset_classes: list[str]) -> str | None:
    if not dataset_classes:
        return None

    pred_norm = normalize_label(predicted_label)
    class_norm_map = {normalize_label(c): c for c in dataset_classes}
    if pred_norm in class_norm_map:
        return class_norm_map[pred_norm]

    pred_tokens = tokenize_label(predicted_label)
    if not pred_tokens:
        return None

    best_match = None
    best_score = 0.0
    for cls in dataset_classes:
        cls_tokens = tokenize_label(cls)
        if not cls_tokens:
            continue
        overlap = pred_tokens.intersection(cls_tokens)
        # Jaccard-like score favors stronger semantic overlap.
        score = len(overlap) / len(pred_tokens.union(cls_tokens))
        if score > best_score:
            best_score = score
            best_match = cls

    # Keep threshold modest to allow window_glass_broken -> Front-Windscreen-Damage.
    if best_score >= 0.2:
        return best_match
    return None


def ensure_default_workshops():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM workshops")
    count = cur.fetchone()[0]
    conn.close()
    if count == 0:
        try:
            seed_workshops()
        except Exception as exc:
            st.warning(f"Workshop auto-seed skipped: {exc}")


def migrate_legacy_users_if_needed():
    if not LEGACY_DB_PATH.exists():
        return

    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM users")
    new_count = cur.fetchone()[0]
    conn.close()
    if new_count > 0:
        return

    old_conn = sqlite3.connect(str(LEGACY_DB_PATH))
    old_conn.row_factory = sqlite3.Row
    old_cur = old_conn.cursor()
    old_cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
    if not old_cur.fetchone():
        old_conn.close()
        return

    old_cur.execute("PRAGMA table_info(users)")
    old_columns = [row["name"] for row in old_cur.fetchall()]
    select_cols = [c for c in ["username", "password", "email"] if c in old_columns]
    if "username" not in select_cols or "password" not in select_cols:
        old_conn.close()
        return

    old_cur.execute(f"SELECT {', '.join(select_cols)} FROM users")
    old_users = old_cur.fetchall()
    old_conn.close()
    if not old_users:
        return

    conn = get_conn()
    cur = conn.cursor()
    inserted = 0
    for row in old_users:
        username = row["username"]
        password = row["password"]
        email = row["email"] if "email" in select_cols else ""
        email = (email or "").strip() or f"{username}@local.user"

        suffix = 1
        candidate_email = email
        while True:
            cur.execute("SELECT id FROM users WHERE email = ?", (candidate_email,))
            if not cur.fetchone():
                break
            candidate_email = f"{username}+{suffix}@local.user"
            suffix += 1
        try:
            cur.execute(
                "INSERT INTO users (username, password, email) VALUES (?, ?, ?)",
                (username, password, candidate_email),
            )
            inserted += 1
        except sqlite3.IntegrityError:
            continue
    conn.commit()
    conn.close()
    if inserted > 0:
        st.info(f"Migrated {inserted} user(s) from legacy database.")


def render_home():
    st.title("Car Damage Detection Platform")
    st.write(
        "Upload vehicle images for AI-based damage detection and compare workshop estimates."
    )
    st.image(
        "https://images.unsplash.com/photo-1492144534655-ae79c964c9d7?auto=format&fit=crop&w=1400&q=80",
        caption="AI-powered vehicle inspection and damage analysis",
        use_container_width=True,
    )
    c1, c2 = st.columns(2)
    c1.metric("Detection", "AI Powered")
    c2.metric("Workflow", "Upload -> Detect -> Quote")


def render_auth():
    st.subheader("User Authentication")
    tab1, tab2 = st.tabs(["Login", "Register"])

    with tab1:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submit = st.form_submit_button("Login")
        if submit:
            user = login_user(username, password)
            if user:
                st.session_state["user"] = user
                st.success(f"Logged in as {user['username']}")
                st.rerun()
            else:
                st.error("Invalid username or password")

    with tab2:
        with st.form("register_form"):
            username = st.text_input("New Username")
            email = st.text_input("Email")
            password = st.text_input("New Password", type="password")
            submit = st.form_submit_button("Create Account")
        if submit:
            ok, message = register_user(username, password, email)
            if ok:
                st.success(message)
            else:
                st.error(message)


def render_detection():
    st.subheader("Damage Detection")
    uploaded = st.file_uploader("Upload a car image", type=["png", "jpg", "jpeg"], key="detect_upload")
    if uploaded is not None:
        image_bytes = uploaded.getvalue()
        st.image(image_bytes, caption="Uploaded image", use_container_width=True)
        if st.button("Analyze Damage"):
            with st.spinner("Analyzing image with AI..."):
                try:
                    parts = detect_damage_locally(image_bytes)
                except Exception as exc:
                    st.error(f"Detection failed: {exc}")
                    return
            if not parts:
                st.success("No visible damage detected")
                return

            st.write("### Damaged Parts")
            dataset_classes = get_damage_classes()
            unique_parts = []
            unmapped_parts = []
            for part in list(dict.fromkeys(parts)):
                mapped = map_prediction_to_dataset_class(part, dataset_classes)
                if mapped:
                    if mapped not in unique_parts:
                        unique_parts.append(mapped)
                else:
                    unmapped_parts.append(part)

            if not unique_parts:
                st.info("Detected labels are not in dataset.yaml classes, so no quotation can be generated.")
                return

            quotable_parts = [part for part in unique_parts if is_quotable_part(part)]
            undefined_parts = [part for part in unique_parts if not is_quotable_part(part)]

            for part in quotable_parts:
                st.write(f"- {part}")
            if undefined_parts:
                st.warning(
                    "Undefined damage detected. Manual inspection is required, so no quotation "
                    f"will be generated for: {', '.join(undefined_parts)}"
                )
            if unmapped_parts:
                st.caption(f"Unmapped detected labels ignored: {', '.join(unmapped_parts)}")

            if not quotable_parts:
                st.info("No quotable damaged parts found. Workshop quotes cannot be generated.")
                return

            workshops = get_workshops()
            if not workshops:
                st.info("No workshops registered yet.")
                return

            st.write("### Workshop Quotes")
            dataset_costs = get_dataset_repair_cost_estimates()
            normalized_dataset_costs = {normalize_label(k): v for k, v in dataset_costs.items()}
            for ws in workshops:
                pricing = ws["pricing"]
                normalized_pricing = {
                    normalize_label(k): parse_cost_value(v)
                    for k, v in pricing.items()
                }
                matched_parts = {}
                total = 0.0
                for part in quotable_parts:
                    part_key = normalize_label(part)
                    workshop_price = normalized_pricing.get(part_key)
                    if workshop_price is not None:
                        matched_parts[part] = workshop_price
                        total += workshop_price
                        continue

                    # Fallback to dataset.yaml baseline when workshop pricing keys
                    # were saved with older label names.
                    dataset_price = normalized_dataset_costs.get(part_key)
                    if dataset_price is not None:
                        markup = parse_cost_value(ws.get("markup")) or 1.0
                        fallback_price = dataset_price * markup
                        matched_parts[part] = fallback_price
                        total += fallback_price
                with st.expander(f"{ws['name']} ({ws['city']}) - Total: INR {total:,.0f}"):
                    st.write(f"Owner: {ws['owner_name']}")
                    st.write(f"Phone: {ws['phone']}")
                    st.write(f"Email: {ws.get('email') or 'Not provided'}")
                    st.write(f"Address: {format_workshop_location(ws)}")
                    st.write(f"Location: {ws['city']}, {ws['state']}")
                    maps_link = build_maps_link(ws)
                    call_link = build_call_link(ws["phone"])
                    email_link = build_email_link(ws.get("email", ""))
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.markdown(f"[Open Location in Maps]({maps_link})")
                    with col2:
                        if call_link:
                            st.markdown(f"[Call Workshop]({call_link})")
                        else:
                            st.caption("Phone number unavailable")
                    with col3:
                        if email_link:
                            st.markdown(f"[Send Email]({email_link})")
                        else:
                            st.caption("Email unavailable")
                    if matched_parts:
                        for p_name, p_cost in matched_parts.items():
                            st.write(f"- {p_name}: INR {p_cost:,.0f}")
                    else:
                        st.write("No direct part-price match for detected labels.")


def render_workshop_registration():
    st.subheader("Workshop Registration")
    damage_classes = get_damage_classes()
    if not damage_classes:
        st.warning("Could not read classes from dataset/dataset.yaml. Using default repair parts.")
        damage_classes = [
            "Front-Windscreen-Damage",
            "Headlight-Damage",
            "Taillight-Damage",
            "front-bumper-dent",
            "rear-bumper-dent",
            "doorouter-dent",
            "doorouter-scratch",
            "fender-dent",
            "bonnet-dent",
            "roof-dent",
        ]

    with st.form("workshop_form"):
        st.markdown("### Workshop Details")
        name = st.text_input("Workshop Name *")

        st.markdown("### Owner Details")
        owner_name = st.text_input("Owner Name *")
        phone = st.text_input("Owner / Contact Phone Number *")
        email = st.text_input("Owner Email")

        st.markdown("### Workshop Address")
        address = st.text_input("Street Address *")
        c1, c2, c3 = st.columns(3)
        city = c1.text_input("City *")
        state = c2.text_input("State *")
        pincode = c3.text_input("PIN Code *")

        address_for_map = ", ".join(part for part in [address, city, state, pincode] if part)
        if address_for_map:
            st.markdown(
                f"[Preview workshop location on map](https://www.google.com/maps/search/?api=1&query={quote_plus(address_for_map)})"
            )
        car_types = st.multiselect(
            "Car Types You Repair *",
            ["Sedan", "SUV", "Hatchback", "Coupe", "Convertible", "Pickup Truck", "Luxury", "Electric"],
        )

        st.markdown("### Repairable Car Parts / Defect Types")
        repaired_parts = st.multiselect(
            "Which defect parts do you repair? *",
            damage_classes,
            help="Choose defect labels that your workshop can repair.",
        )

        st.write("Quotation for Selected Defect Parts (INR)")
        pricing = {}
        cols = st.columns(3)
        for idx, part in enumerate(repaired_parts):
            val = cols[idx % 3].number_input(f"{part}", min_value=0.0, step=500.0, key=f"price_{part}")
            if val > 0:
                pricing[part] = val

        submit = st.form_submit_button("Register Workshop")

    if submit:
        required_ok = all([name, owner_name, phone, address, city, state, pincode])
        if not required_ok:
            st.error("Please fill all required fields.")
            return
        if not car_types:
            st.error("Please select at least one car type.")
            return
        if not repaired_parts:
            st.error("Please select at least one repairable defect part.")
            return
        if not pricing:
            st.error("Please add pricing for at least one part.")
            return

        # Keep only quotation entries that exist in dataset.yaml classes.
        allowed_labels = set(damage_classes)
        cleaned_pricing = {k: v for k, v in pricing.items() if k in allowed_labels}
        if not cleaned_pricing:
            st.error("No valid quotation labels found from dataset.yaml classes.")
            return

        create_workshop(
            {
                "name": name,
                "owner_name": owner_name,
                "phone": phone,
                "email": email,
                "address": address,
                "city": city,
                "state": state,
                "pincode": pincode,
                "image_url": "",
                "car_types": car_types,
                "pricing": cleaned_pricing,
            }
        )
        st.success("Workshop registered successfully.")


def main():
    st.set_page_config(page_title="Car Damage Detection", layout="wide")
    init_db()
    migrate_legacy_users_if_needed()
    ensure_default_workshops()
    apply_workshop_contact_overrides()

    if "user" not in st.session_state:
        st.session_state["user"] = None

    st.sidebar.title("Navigation")
    if st.session_state["user"]:
        st.sidebar.success(f"Logged in: {st.session_state['user']['username']}")
        if st.sidebar.button("Logout"):
            st.session_state["user"] = None
            st.rerun()
    else:
        st.sidebar.info("Not logged in")

    page = st.sidebar.radio(
        "Go to",
        ["Home", "Login/Register", "Damage Detection", "Workshop Registration"],
    )

    if page == "Home":
        render_home()
    elif page == "Login/Register":
        render_auth()
    elif page == "Damage Detection":
        if st.session_state["user"] is None:
            st.warning("Please login first.")
            render_auth()
        else:
            render_detection()
    elif page == "Workshop Registration":
        render_workshop_registration()


if __name__ == "__main__":
    main()
