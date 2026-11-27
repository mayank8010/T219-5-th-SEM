from datetime import datetime
from typing import Optional
import mysql.connector
from database import connect_db


# =====================================================================
# 1. SHARED BACKEND SERVICE LAYER (Called by both Web API & CLI)
# =====================================================================

def register_patient_service(
    connection,
    full_name: str,
    date_of_birth: str,
    gender: str,
    phone: str,
    email: Optional[str] = "",
    city: str = "Dehradun",
) -> dict:
    """
    Registers a new patient in MySQL or returns the existing profile if
    the phone number is already registered.
    """
    clean_phone = phone.strip()
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM patients WHERE phone = %s", (clean_phone,))
        existing = cursor.fetchone()
        if existing:
            if existing.get("date_of_birth"):
                existing["date_of_birth"] = str(existing["date_of_birth"])
            return {"patient": existing, "message": "Existing patient profile loaded."}

        cursor.execute(
            """
            INSERT INTO patients (full_name, date_of_birth, gender, phone, email, city)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                full_name.strip(),
                date_of_birth.strip(),
                gender.strip(),
                clean_phone,
                email.strip() if email else None,
                city.strip(),
            ),
        )
        connection.commit()

        cursor.execute("SELECT * FROM patients WHERE patient_id = %s", (cursor.lastrowid,))
        patient = cursor.fetchone()
        if patient and patient.get("date_of_birth"):
            patient["date_of_birth"] = str(patient["date_of_birth"])
        return {"patient": patient, "message": "Patient registered in MySQL database."}
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()


def login_patient_service(connection, phone: str) -> Optional[dict]:
    """
    Authenticates/loads a patient profile by registered mobile number.
    """
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM patients WHERE phone = %s", (phone.strip(),))
        patient = cursor.fetchone()
        if patient and patient.get("date_of_birth"):
            patient["date_of_birth"] = str(patient["date_of_birth"])
        return patient
    finally:
        cursor.close()


# =====================================================================
# 2. CLI TERMINAL INTERFACE (For main.py compatibility)
# =====================================================================

def register_patient():
    print("\n===== PATIENT REGISTRATION =====")

    name = input("Enter full name: ").strip()
    dob = input("Enter date of birth (YYYY-MM-DD): ").strip()
    gender = input("Enter gender: ").strip()
    phone = input("Enter phone number: ").strip()
    email = input("Enter email (optional): ").strip()
    city = input("Enter city: ").strip()

    if not name or not gender or not phone or not city:
        print("Please fill all required fields.")
        return

    try:
        datetime.strptime(dob, "%Y-%m-%d")
    except ValueError:
        print("Invalid date. Use YYYY-MM-DD.")
        return

    connection = None

    try:
        connection = connect_db()
        result = register_patient_service(
            connection=connection,
            full_name=name,
            date_of_birth=dob,
            gender=gender,
            phone=phone,
            email=email,
            city=city,
        )
        patient = result["patient"]
        print(f"\n{result['message']}")
        print("Your Patient ID:", patient["patient_id"])

    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        print("Registration failed:", error)

    finally:
        if connection and connection.is_connected():
            connection.close()