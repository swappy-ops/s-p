#!/usr/bin/env python3
"""Securely provision or rotate an active staff PIN (input is not echoed)."""

import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api.db import init_db
from api.repositories.staff import StaffRepository


def main():
    init_db()
    staff_id = input("Staff ID: ").strip()
    pin = getpass.getpass("New PIN (minimum 6 characters): ")
    confirmation = getpass.getpass("Confirm PIN: ")
    if len(pin) < 6 or pin != confirmation:
        raise SystemExit("PINs must match and be at least 6 characters")
    if not StaffRepository.set_pin(staff_id, pin):
        raise SystemExit("Active staff ID not found")
    print("PIN updated. No PIN value was printed or stored in source files.")


if __name__ == "__main__":
    main()
