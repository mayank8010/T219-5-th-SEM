import database
from database import test_connection
from patient import register_patient
from hospital import add_hospital, view_hospitals, hospital_details
from search import classify_department, rank_doctors_by_query
from booking import appointment_menu
from staff import staff_login, register_staff
from doctor import doctor_login


def get_db_connection():
    """Retrieves a live connection from the shared database module."""
    if hasattr(database, "conn") and database.conn and database.conn.is_connected():
        return database.conn
    elif hasattr(database, "connection") and database.connection and database.connection.is_connected():
        return database.connection
    elif hasattr(database, "connect_db"):
        return database.connect_db()
    elif hasattr(database, "get_connection"):
        return database.get_connection()
    else:
        import mysql.connector
        return mysql.connector.connect(
            host="127.0.0.1",
            user="root",
            password="",
            database="caregrid",
        )


def smart_hospital_search():
    """
    CLI Semantic Doctor & Hospital Search backed by the upgraded
    all-mpnet-base-v2 NLP engine in search.py.
    """
    print("\n===== SMART SEMANTIC DOCTOR & HOSPITAL SEARCH =====")
    concern = input("Enter symptoms, specialty, or doctor name: ").strip()
    if not concern:
        print("Search query cannot be empty.")
        return

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # 1. Direct doctor name check
        cursor.execute(
            """
            SELECT d.doctor_id, d.full_name, d.specialty, d.specialty_about,
                   d.working_days, d.total_exp_years,
                   h.hospital_id, h.name AS hospital_name, h.city, h.phone
            FROM doctors d
            JOIN hospitals h ON d.hospital_id = h.hospital_id
            WHERE LOWER(d.full_name) LIKE LOWER(%s)
            ORDER BY d.total_exp_years DESC
            """,
            (f"%{concern}%",),
        )
        doctors = cursor.fetchall()

        if doctors:
            matched_label = f"Direct Doctor Match ({doctors[0]['specialty']})"
            score = 1.0
        else:
            primary_dept, score, secondary_dept = classify_department(concern)
            depts = [primary_dept] + ([secondary_dept] if secondary_dept else [])
            placeholders = ", ".join(["%s"] * len(depts))

            cursor.execute(
                f"""
                SELECT d.doctor_id, d.full_name, d.specialty, d.specialty_about,
                       d.working_days, d.total_exp_years,
                       h.hospital_id, h.name AS hospital_name, h.city, h.phone
                FROM doctors d
                JOIN hospitals h ON d.hospital_id = h.hospital_id
                WHERE d.specialty IN ({placeholders})
                """,
                tuple(depts),
            )
            doctors = rank_doctors_by_query(concern, cursor.fetchall())
            matched_label = f"{primary_dept} + {secondary_dept}" if secondary_dept else primary_dept

        print(f"\nMatched Department : {matched_label} (Confidence: {int(score * 100)}%)")
        if not doctors:
            print("No matching specialists found.")
            return

        for d in doctors[:10]:
            print(f"\n[{d['doctor_id']}] {d['full_name']} — {d['specialty']} ({d['total_exp_years']} yrs exp)")
            print(f"    Hospital : {d['hospital_name']} ({d['city']}) | Desk: {d['phone']}")
            print(f"    Schedule : {d['working_days']}")
            print(f"    Focus    : {d['specialty_about']}")

    except Exception as e:
        print(f"Search error: {e}")
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def main():
    while True:
        print("\n========== CAREGRID ==========")
        print("1. Patient Registration")
        print("2. Add Hospital")
        print("3. View Hospitals")
        print("4. Hospital Details")
        print("5. Hospital Staff Login")
        print("6. Doctor Login")
        print("7. Test Database Connection")
        print("8. Smart Hospital Search")
        print("9. Appointment Booking")
        print("10. Register Hospital Staff")
        print("0. Exit")

        choice = input("Enter your choice: ").strip()

        if choice == "1":
            register_patient()

        elif choice == "2":
            add_hospital()

        elif choice == "3":
            view_hospitals()

        elif choice == "4":
            hospital_details()

        elif choice == "5":
            staff_login()

        elif choice == "6":
            doctor_login()

        elif choice == "7":
            test_connection()

        elif choice == "8":
            smart_hospital_search()

        elif choice == "9":
            identifier = input("Enter Patient ID or Registered Phone No: ").strip()
            if not identifier.isdigit():
                print("Invalid input. Please enter a numeric Patient ID or Phone Number.")
                continue

            conn = None
            cursor = None
            try:
                conn = get_db_connection()
                cursor = conn.cursor(dictionary=True)

                # Resolve either by patient_id or phone number
                cursor.execute(
                    "SELECT patient_id FROM patients WHERE patient_id = %s OR phone = %s LIMIT 1",
                    (int(identifier), identifier),
                )
                row = cursor.fetchone()
                cursor.close()
                cursor = None

                if not row:
                    print("Patient not found. Please register first (Option 1).")
                    continue

                appointment_menu(conn, row["patient_id"])
            except Exception as e:
                print(f"Database connection error: {e}")
            finally:
                if cursor:
                    cursor.close()
                if conn and conn.is_connected():
                    conn.close()

        elif choice == "10":
            register_staff()

        elif choice == "0":
            print("Exiting CareGrid...")
            break

        else:
            print("Invalid choice!")


if __name__ == "__main__":
    main()