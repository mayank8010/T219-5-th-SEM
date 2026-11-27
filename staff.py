import hashlib
import hmac
import os
from typing import Optional
import mysql.connector
from getpass import getpass

from database import connect_db
from concurrency import resource_mutex, parallel_hospital_snapshot


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations, salt_hex, hash_hex = stored_hash.split("$")

        if algorithm != "pbkdf2_sha256":
            return False

        calculated_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode(),
            bytes.fromhex(salt_hex),
            int(iterations),
        )

        return hmac.compare_digest(calculated_hash, bytes.fromhex(hash_hex))

    except (ValueError, AttributeError, TypeError):
        return False


# =====================================================================
# 1. SHARED BACKEND SERVICE LAYER (Called by both Web API & CLI)
# =====================================================================

def authenticate_staff_service(
    connection,
    login_id: str,
    password: str,
    hospital_id: Optional[int] = None,
) -> Optional[dict]:
    cursor = connection.cursor(dictionary=True)
    try:
        if hospital_id is not None:
            cursor.execute(
                """
                SELECT s.staff_id, s.hospital_id, s.full_name, s.login_id, s.password_hash,
                       h.name AS hospital_name, h.city
                FROM hospital_staff s
                JOIN hospitals h ON s.hospital_id = h.hospital_id
                WHERE s.login_id = %s AND s.hospital_id = %s
                """,
                (login_id.strip(), hospital_id),
            )
        else:
            cursor.execute(
                """
                SELECT s.staff_id, s.hospital_id, s.full_name, s.login_id, s.password_hash,
                       h.name AS hospital_name, h.city
                FROM hospital_staff s
                JOIN hospitals h ON s.hospital_id = h.hospital_id
                WHERE s.login_id = %s
                """,
                (login_id.strip(),),
            )

        staff = cursor.fetchone()
        if not staff or not verify_password(password, staff["password_hash"]):
            return None

        del staff["password_hash"]
        return staff
    finally:
        cursor.close()


def get_staff_workspace_service(hospital_id: int) -> dict:
    """
    Uses OS multithreading (parallel_hospital_snapshot in concurrency.py)
    to fetch live inventory and Priority + FCFS scheduled queues concurrently.
    """
    return parallel_hospital_snapshot(hospital_id)


def update_resource_inventory_service(
    connection,
    hospital_id: int,
    resource_name: str,
    available_quantity: int,
    total_quantity: Optional[int] = None,
) -> dict:
    if available_quantity < 0:
        raise ValueError("Available quantity cannot be negative.")

    with resource_mutex:
        cursor = connection.cursor(dictionary=True)
        try:
            connection.autocommit = False
            cursor.execute(
                """
                SELECT resource_id, total_quantity
                FROM resources
                WHERE hospital_id = %s AND resource_name = %s
                FOR UPDATE
                """,
                (hospital_id, resource_name),
            )
            row = cursor.fetchone()
            if not row:
                connection.rollback()
                raise ValueError("Resource not found.")

            new_total = (
                total_quantity
                if total_quantity is not None
                else max(row["total_quantity"], available_quantity)
            )

            cursor.execute(
                """
                UPDATE resources
                SET available_quantity = %s, total_quantity = %s
                WHERE resource_id = %s
                """,
                (available_quantity, new_total, row["resource_id"]),
            )
            connection.commit()
            return {
                "message": "Resource updated in MySQL.",
                "available_quantity": available_quantity,
                "total_quantity": new_total,
            }
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.autocommit = True


def set_appointment_status_staff_service(
    connection,
    appointment_id: int,
    status: str,
    hospital_id: Optional[int] = None,
) -> bool:
    cursor = connection.cursor()
    try:
        if hospital_id is not None:
            cursor.execute(
                """
                UPDATE appointments
                SET status = %s
                WHERE appointment_id = %s AND hospital_id = %s
                """,
                (status, appointment_id, hospital_id),
            )
        else:
            cursor.execute(
                "UPDATE appointments SET status = %s WHERE appointment_id = %s",
                (status, appointment_id),
            )

        updated = cursor.rowcount > 0
        connection.commit()
        return updated
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()


# =====================================================================
# 2. CLI TERMINAL INTERFACE (For main.py compatibility)
# =====================================================================

def staff_login():
    print("\n========== HOSPITAL STAFF LOGIN ==========")

    login_id = input("Enter Staff Login ID: ").strip()
    password = getpass("Enter Staff Password: ")

    connection = None

    try:
        connection = connect_db()
        staff = authenticate_staff_service(connection, login_id, password)

        if not staff:
            print("\nInvalid login ID or password.")
            return

        print("\nLogin successful!")
        print("Welcome:", staff["full_name"])
        print("Hospital:", staff["hospital_name"])

        staff_dashboard(connection, staff)

    except mysql.connector.Error as error:
        print("Login failed:", error)

    finally:
        if connection and connection.is_connected():
            connection.close()


def view_hospital_appointments(connection, hospital_id):
    workspace = get_staff_workspace_service(hospital_id)
    appointments = workspace["appointments"]

    if not appointments:
        print("\nNo appointments found for this hospital.")
        return

    print("\n========== HOSPITAL APPOINTMENTS (PRIORITY + FCFS QUEUE) ==========")

    for a in appointments:
        print("\nAppointment ID :", a["appointment_id"])
        print("Priority       :", f"P{a['priority_level']} ({a['request_type']})")
        print("Patient        :", a["patient_name"], f"({a.get('patient_phone', 'N/A')})")
        print("Govt ID        :", a.get("govt_id_no") or "N/A")
        print("Doctor         :", a["doctor_name"] or "Not assigned")
        print("Concern        :", a["concern"])
        print("Payment        :", a.get("payment_mode") or "PAY_ON_DESK")
        print("Requested Time :", a["requested_at"])
        print("Status         :", a["status"])
        print("-" * 50)


def update_appointment_status(connection, hospital_id, new_status):
    print("\n========== UPDATE APPOINTMENT ==========")

    appointment_input = input("Enter Appointment ID: ").strip()

    if not appointment_input.isdigit():
        print("Invalid Appointment ID.")
        return

    appointment_id = int(appointment_input)

    try:
        ok = set_appointment_status_staff_service(
            connection=connection,
            appointment_id=appointment_id,
            status=new_status,
            hospital_id=hospital_id,
        )

        if not ok:
            print("No appointment found with that ID for your hospital.")
            return

        print("\nAppointment updated successfully!")
        print("Appointment ID:", appointment_id)
        print("New Status:", new_status)

    except mysql.connector.Error as error:
        print("Unable to update appointment:", error)


def view_hospital_resources(connection, hospital_id):
    workspace = get_staff_workspace_service(hospital_id)
    resources = workspace["resources"]

    print("\n========== HOSPITAL RESOURCES ==========")

    if not resources:
        print("No resources found.")
        return

    for r in resources:
        print("\nResource  :", r["resource_name"])
        print("Total     :", r["total_quantity"])
        print("Available :", r["available_quantity"])
        print("-" * 35)


def staff_dashboard(connection, staff):
    hospital_id = staff["hospital_id"]

    while True:
        print("\n========== HOSPITAL STAFF DASHBOARD ==========")
        print("Hospital:", staff["hospital_name"])
        print("1. View Hospital Appointments")
        print("2. Confirm Appointment")
        print("3. Cancel Appointment")
        print("4. View Hospital Resources")
        print("0. Logout")

        choice = input("\nEnter choice: ").strip()

        try:
            if choice == "1":
                view_hospital_appointments(connection, hospital_id)

            elif choice == "2":
                update_appointment_status(connection, hospital_id, "CONFIRMED")

            elif choice == "3":
                update_appointment_status(connection, hospital_id, "CANCELLED")

            elif choice == "4":
                view_hospital_resources(connection, hospital_id)

            elif choice == "0":
                print("Logged out successfully.")
                break

            else:
                print("Invalid choice.")

        except mysql.connector.Error as error:
            connection.rollback()
            print("Database error:", error)


def register_staff():
    print("\n===== REGISTER HOSPITAL STAFF =====")

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT hospital_id, name FROM hospitals ORDER BY hospital_id")
        hospitals = cursor.fetchall()

        if not hospitals:
            print("No hospitals found.")
            return

        for h in hospitals:
            print(h["hospital_id"], "-", h["name"])

        hospital_id = int(input("\nEnter Hospital ID: "))

        if hospital_id not in [h["hospital_id"] for h in hospitals]:
            print("Invalid Hospital ID.")
            return

        name = input("Enter Staff Name: ").strip()
        login_id = input("Create Login ID: ").strip()

        if not name or not login_id:
            print("Name and Login ID cannot be empty.")
            return

        password = getpass("Create Password: ")
        confirm = getpass("Confirm Password: ")

        if password != confirm:
            print("Passwords do not match.")
            return

        if len(password) < 12:
            print("Password must contain at least 12 characters.")
            return

        salt = os.urandom(16)
        iterations = 260000

        hashed = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
        password_hash = f"pbkdf2_sha256${iterations}${salt.hex()}${hashed.hex()}"

        cursor.execute(
            """
            INSERT INTO hospital_staff
            (hospital_id, full_name, login_id, password_hash)
            VALUES (%s, %s, %s, %s)
            """,
            (hospital_id, name, login_id, password_hash),
        )

        connection.commit()

        print("\nStaff registered successfully!")
        print("Staff ID:", cursor.lastrowid)
        print("Login ID:", login_id)

    except ValueError:
        print("Please enter a valid numeric Hospital ID.")

    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        print("Registration failed:", error)

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


if __name__ == "__main__":
    staff_login()