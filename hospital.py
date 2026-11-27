from datetime import datetime
from database import connect_db
import mysql.connector


# =====================================================================
# 1. SHARED BACKEND SERVICE LAYER (Called by both Web API & CLI)
# =====================================================================

def fetch_hospitals_by_city_service(connection, city: str = "Dehradun") -> list:
    """
    Fetches all registered hospitals in a given city along with ambulance
    control room numbers, specialties, and dynamic years established.
    """
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT hospital_id, name, city, address, phone, ambulance_phone,
                   email, established_year, specialties, description
            FROM hospitals
            WHERE LOWER(city) = LOWER(%s)
            ORDER BY hospital_id ASC
            """,
            (city.strip(),),
        )
        rows = cursor.fetchall()
        current_year = datetime.now().year
        for r in rows:
            est = int(r["established_year"]) if r.get("established_year") else current_year
            r["years_established"] = max(1, current_year - est)
        return rows
    finally:
        cursor.close()


# =====================================================================
# 2. CLI TERMINAL INTERFACE (For main.py compatibility)
# =====================================================================

def add_hospital():
    print("\n===== ADD HOSPITAL =====")

    name = input("Hospital name: ").strip()
    city = input("City: ").strip()
    address = input("Full address: ").strip()
    phone = input("Desk contact number: ").strip()
    ambulance_phone = input("Ambulance control room phone: ").strip()
    email = input("Official desk email: ").strip()
    est_year_str = input("Established year (e.g., 2015): ").strip()
    specialties = input("Specialties (comma-separated): ").strip()
    description = input("Hospital description: ").strip()

    if not name or not city or not address:
        print("Hospital name, city and address are required.")
        return

    est_year = int(est_year_str) if est_year_str.isdigit() else datetime.now().year

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor()

        query = """
            INSERT INTO hospitals
            (name, city, address, phone, ambulance_phone, email, established_year, specialties, description)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """

        values = (
            name,
            city,
            address,
            phone or "0135-0000000",
            ambulance_phone or "+91-98370-00000",
            email or None,
            est_year,
            specialties or "General Medicine",
            description or None,
        )

        cursor.execute(query, values)
        connection.commit()

        print("\nHospital added successfully!")
        print("Hospital ID:", cursor.lastrowid)

    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        print("Error:", error)

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def view_hospitals():
    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor()

        cursor.execute(
            "SELECT hospital_id, name, city, phone, ambulance_phone FROM hospitals ORDER BY hospital_id"
        )

        hospitals = cursor.fetchall()

        print("\n===== REGISTERED HOSPITALS =====")

        if not hospitals:
            print("No hospitals registered yet.")
            return

        for hospital in hospitals:
            print(
                f"ID: {hospital[0]} | "
                f"Name: {hospital[1]} | "
                f"City: {hospital[2]} | "
                f"Desk: {hospital[3]} | "
                f"Ambulance: {hospital[4]}"
            )

    except mysql.connector.Error as error:
        print("Error:", error)

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def hospital_details():
    hospital_id = input("Enter Hospital ID: ").strip()

    if not hospital_id.isdigit():
        print("Invalid Hospital ID.")
        return

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM hospitals WHERE hospital_id = %s",
            (int(hospital_id),),
        )

        hospital = cursor.fetchone()

        if not hospital:
            print("Hospital not found.")
            return

        print("\n===== HOSPITAL DETAILS =====")
        print("Hospital ID      :", hospital["hospital_id"])
        print("Name             :", hospital["name"])
        print("City             :", hospital["city"])
        print("Address          :", hospital["address"])
        print("Desk Phone       :", hospital["phone"] or "Not provided")
        print("Ambulance Phone  :", hospital.get("ambulance_phone") or "Not provided")
        print("Email            :", hospital.get("email") or "Not provided")
        print("Established Year :", hospital.get("established_year") or "Not provided")
        print("Specialties      :", hospital.get("specialties") or "Not provided")
        print("Description      :", hospital["description"] or "Not provided")

    except mysql.connector.Error as error:
        print("Error:", error)

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()