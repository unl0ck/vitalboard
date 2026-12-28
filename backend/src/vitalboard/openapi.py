"""Gibt das API-Schema aus. Daraus entstehen die TypeScript-Typen des Frontends."""

import json

from vitalboard.app import create_app


def main() -> None:
    print(json.dumps(create_app().openapi(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
