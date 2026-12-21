
import json
from pathlib import Path
from collections import Counter

DATA_DIR = Path(__file__).parent.parent / "data" / "twiggy_genie_v1"


def inspect_file(filename):
    path = DATA_DIR / filename

    print(f"\n{'=' * 55}")
    print(f"FILE: {filename}")
    print("=" * 55)

    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)

    print("Root type:", type(data).__name__)

    if isinstance(data, list):
        print("Total records:", len(data))

        if data:
            print("Fields:", list(data[0].keys()))
            print("First record:")
            print(json.dumps(data[0], indent=2, ensure_ascii=False))

    elif isinstance(data, dict):
        print("Top-level keys:", list(data.keys()))

        for key, value in data.items():
            if isinstance(value, list):
                print(f"\n{key}: {len(value)} records")
                if value:
                    print("Fields:", list(value[0].keys()))
                    print("First record:")
                    print(json.dumps(value[0], indent=2, ensure_ascii=False))
            else:
                print(f"{key}: {type(value).__name__}")


def main():
    inspect_file("restaurants.json")
    inspect_file("dishes.json")
    inspect_file("intents.json")

    with open(DATA_DIR / "restaurants.json", encoding="utf-8") as f:
        restaurants = json.load(f)

    if isinstance(restaurants, dict):
        restaurants = next(
            (v for v in restaurants.values() if isinstance(v, list)),
            []
        )

    if restaurants:
        print("\nRESTAURANT CITY COUNTS")
        print(Counter(r["city"] for r in restaurants))


if __name__ == "__main__":
    main()
