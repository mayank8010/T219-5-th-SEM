import hashlib
import hmac
from typing import Optional
import mysql.connector
from getpass import getpass
from database import connect_db


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations, salt, saved_hash = stored_hash.split("$")

        if algorithm != "pbkdf2_sha256":
            return False

        calculated = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode(),
            bytes.fromhex(salt),
            int(iterations),
        )

        return hmac.compare_digest(
            calculated,
            bytes.fromhex(saved_hash),
        )

    except (ValueError, TypeError, AttributeError):
        return False


# =====================================================================
# 1. SHARED BACKEND SERVICE LAYER (Called by both Web API & CLI)
# =====================================================================

def authenticate_doctor_service(connection, login_id: str, password: str) -> Optional[dict]:
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT d.doctor_id, d.hospital_id, d.full_name, d.specialty,
                   d.working_days, d.hospital_exp_years, d.total_exp_years,
                   d.login_id, d.password_hash, h.name AS hospital_name
            FROM doctors d
            JOIN hospitals h ON d.hospital_id = h.hospital_id
            WHERE d.login_id = %s
            """,
            (login_id.strip(),),
        )
        doctor = cursor.fetchone()
        if not doctor or not verify_password(password, doctor["password_hash"]):
            return None

        del doctor["password_hash"]
        return doctor
    finally:
        cursor.close()


def fetch_doctor_appointments_service(connection, doctor_id: int) -> list:
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT a.appointment_id, a.concern, a.status, a.payment_mode,
                   a.scheduled_time, a.requested_at, a.govt_id_no, a.current_address,
                   p.full_name AS patient_name, p.gender, p.date_of_birth, p.phone AS patient_phone
            FROM appointments a
            JOIN patients p ON a.patient_id = p.patient_id
            WHERE a.doctor_id = %s
            ORDER BY a.requested_at ASC
            """,
            (doctor_id,),
        )
        rows = cursor.fetchall()
        for r in rows:
            if r["requested_at"]:
                r["requested_at"] = r["requested_at"].strftime("%Y-%m-%d %I:%M %p")
            if r["date_of_birth"]:
                r["date_of_birth"] = str(r["date_of_birth"])
        return rows
    finally:
        cursor.close()


def manage_doctor_appointment_service(
    connection,
    appointment_id: int,
    status: str,
    scheduled_time: Optional[str] = None,
    doctor_id: Optional[int] = None,
) -> bool:
    cursor = connection.cursor()
    try:
        if doctor_id is not None:
            if scheduled_time:
                cursor.execute(
                    """
                    UPDATE appointments
                    SET status = %s, scheduled_time = %s
                    WHERE appointment_id = %s AND doctor_id = %s
                    """,
                    (status, scheduled_time.strip(), appointment_id, doctor_id),
                )
            else:
                cursor.execute(
                    """
                    UPDATE appointments
                    SET status = %s
                    WHERE appointment_id = %s AND doctor_id = %s
                    """,
                    (status, appointment_id, doctor_id),
                )
        else:
            if scheduled_time:
                cursor.execute(
                    """
                    UPDATE appointments
                    SET status = %s, scheduled_time = %s
                    WHERE appointment_id = %s
                    """,
                    (status, scheduled_time.strip(), appointment_id),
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

def view_appointments(connection, doctor_id, hospital_id):
    appointments = fetch_doctor_appointments_service(connection, doctor_id)

    if not appointments:
        print("\nNo appointments assigned.")
        return

    print("\n===== MY APPOINTMENTS =====")

    for a in appointments:
        print("\nAppointment ID :", a["appointment_id"])
        print("Patient        :", a["patient_name"], f"({a.get('patient_phone', 'N/A')})")
        print("Govt ID        :", a.get("govt_id_no") or "N/A")
        print("Address        :", a.get("current_address") or "N/A")
        print("Concern        :", a["concern"])
        print("Payment        :", a.get("payment_mode") or "PAY_ON_DESK")
        print("Scheduled Slot :", a.get("scheduled_time") or "Not assigned yet")
        print("Requested At   :", a["requested_at"])
        print("Status         :", a["status"])
        print("-" * 45)


def complete_appointment(connection, doctor_id, hospital_id):
    appointment_id = input("Enter Appointment ID: ").strip()

    if not appointment_id.isdigit():
        print("Invalid Appointment ID.")
        return

    slot = input("Optional Scheduled Slot (press Enter to skip): ").strip() or None

    try:
        ok = manage_doctor_appointment_service(
            connection=connection,
            appointment_id=int(appointment_id),
            status="COMPLETED",
            scheduled_time=slot,
            doctor_id=doctor_id,
        )
        if not ok:
            print("No matching appointment found for your account.")
            return

        print("Appointment marked as COMPLETED.")

    except mysql.connector.Error as error:
        print("Update failed:", error)


def doctor_login():
    print("\n===== DOCTOR LOGIN =====")

    login_id = input("Doctor Login ID: ").strip()
    password = getpass("Doctor Password: ")

    connection = None

    try:
        connection = connect_db()
        doctor = authenticate_doctor_service(connection, login_id, password)

        if not doctor:
            print("Invalid Doctor Login ID or password.")
            return

        print("\nLogin successful!")
        print("Welcome:", doctor["full_name"])
        print("Specialty:", doctor["specialty"])
        print("Hospital:", doctor["hospital_name"])

        while True:
            print("\n===== DOCTOR DASHBOARD =====")
            print("1. View My Appointments")
            print("2. Complete Appointment")
            print("0. Logout")

            choice = input("Enter choice: ").strip()

            if choice == "1":
                view_appointments(
                    connection,
                    doctor["doctor_id"],
                    doctor["hospital_id"],
                )

            elif choice == "2":
                complete_appointment(
                    connection,
                    doctor["doctor_id"],
                    doctor["hospital_id"],
                )

            elif choice == "0":
                print("Logged out successfully.")
                break

            else:
                print("Invalid choice.")

    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        print("Database error:", error)

    finally:
        if connection and connection.is_connected():
            connection.close()


if __name__ == "__main__":
    doctor_login()