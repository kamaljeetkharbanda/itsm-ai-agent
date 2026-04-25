"""
Fleet Guardian - Device Seed Data Generator

Generates 1000 realistic devices with embedded narrative scenarios:
- Risk distribution: healthy/warning/diagnostic/replacement/critical bands
- 3 repeat replacement offenders (users with multiple past replacements)
- 2 known bad batches (Dell thermal + MacBook keyboard)
- 20 stolen devices across 4 states (pending/active/recovered/written_off)
- Geographic thermal clusters (London 8 devices, Singapore 6)
- 40+ warranty-expiring + high-risk devices

Deterministic: same random seed produces same dataset.
Idempotent: put_item overwrites by serial_number, safe to re-run.

Usage:
    python3 seed_devices.py                   # Write to default DynamoDB table
    python3 seed_devices.py --dry-run         # Generate but don't write
    python3 seed_devices.py --output data.json # Also save full dataset to JSON
    python3 seed_devices.py --table custom    # Use custom table name
"""
import argparse
import json
import random
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import boto3
from faker import Faker

RANDOM_SEED = 42
random.seed(RANDOM_SEED)
fake = Faker()
Faker.seed(RANDOM_SEED)

NUM_DEVICES = 1000
DEFAULT_TABLE = "fleet-guardian-devices"
NOW = datetime.now(timezone.utc)

RISK_BANDS = {
    "healthy":           {"count": 400, "risk_range": (0, 30)},
    "warning":           {"count": 240, "risk_range": (31, 60)},
    "diagnostic":        {"count": 120, "risk_range": (61, 75)},
    "replacement":       {"count": 140, "risk_range": (76, 89)},
    "critical":          {"count": 60,  "risk_range": (90, 100)},
    "stolen":            {"count": 20,  "risk_range": (0, 100)},
    "recently_replaced": {"count": 20,  "risk_range": (0, 40)},
}

DEVICE_MODELS = [
    ("MacBook Pro 14 M3", 250),
    ("MacBook Pro 16 M3", 150),
    ("MacBook Air M2", 200),
    ("MacBook Pro 13 M1", 100),
    ("Dell XPS 15", 100),
    ("ThinkPad X1 Carbon", 100),
    ("HP EliteBook 840", 50),
    ("Surface Laptop 5", 50),
]

OFFICES = [
    ("NYC", 200), ("SF", 180), ("Austin", 150), ("Remote-US", 150),
    ("London", 120), ("Singapore", 100), ("Tokyo", 80), ("Remote-EMEA", 20),
]

DEPARTMENTS = [
    ("Engineering", 350), ("Sales", 200), ("Marketing", 100), ("Finance", 100),
    ("Support", 100), ("Operations", 80), ("HR", 50), ("Exec", 20),
]

BAD_BATCHES = [
    {"id": "BATCH-2024-Q3-DELL", "model": "Dell XPS 15", "size": 25, "defect": "thermal_runaway"},
    {"id": "BATCH-2024-Q1-MACBOOK", "model": "MacBook Pro 13 M1", "size": 20, "defect": "keyboard_failure"},
]

REPEAT_OFFENDERS = [
    {"email": "jordan.lee@corp.example", "replacements": 3},
    {"email": "alex.chen@corp.example", "replacements": 4},
    {"email": "sam.patel@corp.example", "replacements": 3},
]

STOLEN_STATES = [
    ("reported_pending", 3),
    ("reported_active", 8),
    ("recovered", 5),
    ("written_off", 4),
]

GEO_THERMAL_CLUSTERS = [
    {"office": "London", "device_count": 8},
    {"office": "Singapore", "device_count": 6},
]

WARRANTY_EXPIRING_HIGH_RISK_COUNT = 40


def weighted_choice(items):
    values, weights = zip(*items)
    return random.choices(values, weights=weights, k=1)[0]


def iso(dt):
    return dt.strftime("%Y-%m-%d")


def iso_full(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def format_serial(n):
    return f"SN-{n:05d}"


def generate_user_email():
    return f"{fake.first_name().lower()}.{fake.last_name().lower()}@corp.example"


def base_device(serial_num, risk_score):
    model = weighted_choice(DEVICE_MODELS)
    office = weighted_choice(OFFICES)
    department = weighted_choice(DEPARTMENTS)

    purchase_days_ago = random.randint(90, 1460)
    purchase_date = NOW - timedelta(days=purchase_days_ago)
    warranty_expires = purchase_date + timedelta(days=3 * 365)
    age_factor = min(purchase_days_ago / 1460, 1.0)

    battery_health = max(20, 100 - int(risk_score * 0.7) - int(age_factor * 15) + random.randint(-5, 5))
    disk_usage = min(99, 30 + int(risk_score * 0.3) + random.randint(-10, 20))
    disk_errors = max(0, int((risk_score - 40) / 10) + random.randint(-1, 3)) if risk_score > 40 else 0
    kernel_panics = max(0, int((risk_score - 50) / 15) + random.randint(-1, 2)) if risk_score > 50 else 0
    cpu_temp = min(95, 50 + int(risk_score * 0.3) + random.randint(-5, 8))

    if risk_score > 80:
        ram_pressure = random.choice(["normal", "high", "high"])
    elif risk_score > 50:
        ram_pressure = random.choice(["low", "normal", "high"])
    else:
        ram_pressure = random.choice(["low", "low", "normal"])

    compliance_roll = random.random()
    if compliance_roll < 0.85:
        compliance = "compliant"
    elif compliance_roll < 0.95:
        compliance = "pending_update"
    else:
        compliance = "out_of_compliance"

    days_to_warranty_end = (warranty_expires - NOW).days
    if days_to_warranty_end < 0:
        warranty_status = "expired"
    elif days_to_warranty_end < 60:
        warranty_status = "expiring_soon"
    else:
        warranty_status = "active"

    if "MacBook" in model:
        os_version = random.choice(["macOS 14.4", "macOS 14.5", "macOS 15.0", "macOS 15.1"])
    elif "Surface" in model:
        os_version = random.choice(["Windows 11 23H2", "Windows 11 24H2"])
    else:
        os_version = random.choice(["Windows 11 23H2", "Windows 11 24H2", "Ubuntu 22.04 LTS"])

    last_seen = NOW - timedelta(minutes=random.randint(5, 240))

    return {
        "serial_number": format_serial(serial_num),
        "device_model": model,
        "purchase_date": iso(purchase_date),
        "assigned_to": generate_user_email(),
        "assigned_department": department,
        "assigned_office": office,
        "risk_score": risk_score,
        "stolen": False,
        "battery_health_pct": battery_health,
        "disk_usage_pct": disk_usage,
        "disk_errors_24h": disk_errors,
        "kernel_panics_7d": kernel_panics,
        "cpu_temp_avg_c": cpu_temp,
        "ram_pressure": ram_pressure,
        "os_version": os_version,
        "last_seen": iso_full(last_seen),
        "replacement_history": [],
        "compliance_status": compliance,
        "warranty_status": warranty_status,
        "warranty_expires": iso(warranty_expires),
        "last_health_check": iso_full(NOW - timedelta(minutes=random.randint(0, 60))),
    }


def generate_devices():
    devices = []
    serial_counter = 1
    for band_name, band_config in RISK_BANDS.items():
        for _ in range(band_config["count"]):
            risk = random.randint(*band_config["risk_range"])
            dev = base_device(serial_counter, risk)
            dev["_band"] = band_name
            devices.append(dev)
            serial_counter += 1
    return devices


def apply_stolen_scenarios(devices):
    stolen_devices = [d for d in devices if d["_band"] == "stolen"]
    state_specs = []
    for state, count in STOLEN_STATES:
        state_specs.extend([state] * count)
    random.shuffle(state_specs)
    for dev, state in zip(stolen_devices, state_specs):
        dev["stolen"] = True
        dev["stolen_status"] = state
        if state == "reported_pending":
            days_ago = random.randint(1, 7)
        elif state == "reported_active":
            days_ago = random.randint(8, 45)
        elif state == "recovered":
            days_ago = random.randint(30, 180)
        else:
            days_ago = random.randint(90, 365)
        dev["stolen_reported_date"] = iso(NOW - timedelta(days=days_ago))


def apply_bad_batch_scenarios(devices):
    for batch in BAD_BATCHES:
        candidates = [
            d for d in devices
            if d["device_model"] == batch["model"]
            and d["_band"] in ("warning", "diagnostic", "replacement")
            and "known_bad_batch_id" not in d
            and not d["stolen"]
        ]
        random.shuffle(candidates)
        for dev in candidates[:batch["size"]]:
            dev["known_bad_batch_id"] = batch["id"]
            if batch["defect"] == "thermal_runaway":
                dev["cpu_temp_avg_c"] = min(95, dev["cpu_temp_avg_c"] + random.randint(10, 20))
                dev["risk_score"] = min(95, dev["risk_score"] + random.randint(10, 20))
            elif batch["defect"] == "keyboard_failure":
                dev["risk_score"] = min(92, dev["risk_score"] + random.randint(8, 15))


def apply_repeat_offenders(devices):
    available = [d for d in devices if not d["stolen"] and "known_bad_batch_id" not in d]
    random.shuffle(available)
    used = set()
    for offender in REPEAT_OFFENDERS:
        current = next(
            (d for d in available
             if d["_band"] in ("warning", "diagnostic")
             and d["serial_number"] not in used),
            None
        )
        if not current:
            continue
        current["assigned_to"] = offender["email"]
        used.add(current["serial_number"])
        history = []
        for i in range(offender["replacements"]):
            months_ago = (offender["replacements"] - i) * random.randint(3, 5)
            replacement_date = NOW - timedelta(days=months_ago * 30)
            history.append({
                "old_serial": f"SN-RETIRED-{offender['email'][:3].upper()}{i:02d}",
                "replaced_date": iso(replacement_date),
                "reason": random.choice([
                    "liquid_damage", "screen_cracked", "battery_swelling",
                    "drop_damage", "keyboard_failure"
                ]),
            })
        current["replacement_history"] = history


def apply_recently_replaced(devices):
    recently = [d for d in devices if d["_band"] == "recently_replaced"]
    for dev in recently:
        days_ago = random.randint(5, 30)
        dev["replacement_history"] = [{
            "old_serial": f"SN-RETIRED-{random.randint(10000, 99999)}",
            "replaced_date": iso(NOW - timedelta(days=days_ago)),
            "reason": random.choice(["hardware_failure", "battery_degradation", "screen_failure"]),
        }]
    anomalies = random.sample(recently, min(2, len(recently)))
    for dev in anomalies:
        dev["risk_score"] = random.randint(78, 88)


def apply_geographic_clusters(devices):
    for cluster in GEO_THERMAL_CLUSTERS:
        candidates = [
            d for d in devices
            if d["assigned_office"] == cluster["office"]
            and d["_band"] in ("healthy", "warning")
            and not d["stolen"]
        ]
        random.shuffle(candidates)
        for dev in candidates[:cluster["device_count"]]:
            dev["cpu_temp_avg_c"] = min(95, dev["cpu_temp_avg_c"] + random.randint(15, 25))
            dev["risk_score"] = min(72, dev["risk_score"] + random.randint(15, 25))


def apply_warranty_expiring_high_risk(devices):
    candidates = [
        d for d in devices
        if d["risk_score"] >= 70
        and d["warranty_status"] == "active"
        and not d["stolen"]
    ]
    random.shuffle(candidates)
    for dev in candidates[:WARRANTY_EXPIRING_HIGH_RISK_COUNT]:
        expire_date = NOW + timedelta(days=random.randint(5, 30))
        dev["warranty_expires"] = iso(expire_date)
        dev["warranty_status"] = "expiring_soon"


def cleanup(devices):
    for d in devices:
        d.pop("_band", None)


def print_summary(devices):
    print(f"\n{'='*60}\nDATASET SUMMARY\n{'='*60}\n")
    print(f"Total devices: {len(devices)}")
    bands = {"0-30": 0, "31-60": 0, "61-75": 0, "76-89": 0, "90-100": 0}
    for d in devices:
        r = d["risk_score"]
        if r <= 30:
            bands["0-30"] += 1
        elif r <= 60:
            bands["31-60"] += 1
        elif r <= 75:
            bands["61-75"] += 1
        elif r <= 89:
            bands["76-89"] += 1
        else:
            bands["90-100"] += 1
    print(f"\nRisk bands: {bands}")
    print(f"Stolen: {sum(1 for d in devices if d['stolen'])}")
    print(f"Bad batch members: {sum(1 for d in devices if 'known_bad_batch_id' in d)}")
    print(f"With replacement history: {sum(1 for d in devices if d['replacement_history'])}")
    print(f"Warranty expiring soon: {sum(1 for d in devices if d['warranty_status'] == 'expiring_soon')}")


def convert_to_dynamodb_types(item):
    """Convert Python types to DynamoDB-compatible types (floats -> Decimal)."""
    converted = {}
    for k, v in item.items():
        if isinstance(v, float):
            converted[k] = Decimal(str(v))
        elif isinstance(v, list):
            converted[k] = [
                {kk: Decimal(str(vv)) if isinstance(vv, float) else vv for kk, vv in i.items()}
                if isinstance(i, dict) else i
                for i in v
            ]
        else:
            converted[k] = v
    return converted


def write_to_dynamodb(devices, table_name):
    dynamodb = boto3.resource("dynamodb")
    table = dynamodb.Table(table_name)

    print(f"\nWriting {len(devices)} devices to {table_name}...")

    with table.batch_writer() as batch:
        for i, dev in enumerate(devices, 1):
            batch.put_item(Item=convert_to_dynamodb_types(dev))
            if i % 100 == 0:
                print(f"  {i}/{len(devices)} written")

    print(f"Write complete: {len(devices)} devices")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--table", default=DEFAULT_TABLE, help="DynamoDB table name")
    parser.add_argument("--dry-run", action="store_true", help="Generate but don't write")
    parser.add_argument("--output", help="Also write full dataset to this JSON file")
    args = parser.parse_args()

    print(f"Generating {NUM_DEVICES} devices (seed={RANDOM_SEED})...")
    devices = generate_devices()
    apply_stolen_scenarios(devices)
    apply_bad_batch_scenarios(devices)
    apply_repeat_offenders(devices)
    apply_recently_replaced(devices)
    apply_geographic_clusters(devices)
    apply_warranty_expiring_high_risk(devices)
    cleanup(devices)

    print_summary(devices)

    if args.output:
        with open(args.output, "w") as f:
            json.dump(devices, f, indent=2, default=str)
        print(f"\nFull dataset written to {args.output}")

    if args.dry_run:
        print("\n[dry-run] skipping DynamoDB write")
        return

    write_to_dynamodb(devices, args.table)
    print("\nDone.")


if __name__ == "__main__":
    main()
