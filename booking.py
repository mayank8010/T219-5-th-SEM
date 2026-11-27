import threading
import mysql.connector

# OS Concept: Mutual Exclusion Lock shared across CLI & Web API
booking_mutex = threading.Lock()


# =====================================================================
# 1. SHARED BACKEND SERVICE LAYER (Called by both Web API & CLI)
# =====================================================================

def create_appointment_service(
    connection,
    patient_id: int,
    hospital_id: int,
    doctor_id: int,
    concern: str,
    patient_name: str,
    patient_contact: str,
    patient_email: str,
    govt_id_no: str,
    current_address: str,
    payment_mode: str = "PAY_ON_DESK",
) -> dict:
    """
    Concurrency-safe OPD appointment creation using OS Mutex + MySQL Row Lock (FOR UPDATE).
    Updates patient profile details and inserts the confirmed appointment atomically.
    """
    with booking_mutex:
        cursor = None
        try:
            connection.autocommit = False
            cursor = connection.cursor(dictionary=True)

            # Pessimistic Row Lock on target doctor
            cursor.execute(
                "SELECT doctor_id, hospital_id, full_name FROM doctors WHERE doctor_id = %s FOR UPDATE",
                (doctor_id,),
            )
            doc = cursor.fetchone()
            if not doc:
                connection.rollback()
                raise ValueError("Selected doctor not found.")

            # Sync updated patient verification details
            cursor.execute(
                """
                UPDATE patients
                SET full_name = %s, phone = %s, email = %s, govt_id_no = %s, current_address = %s
                WHERE patient_id = %s
                """,
                (
                    patient_name.strip(),
                    patient_contact.strip(),
                    patient_email.strip(),
                    govt_id_no.strip(),
                    current_address.strip(),
                    patient_id,
                ),
            )

            clean_payment = "ONLINE_PAID" if payment_mode == "ONLINE_PAID" else "PAY_ON_DESK"

            cursor.execute(
                """
                INSERT INTO appointments
                (patient_id, hospital_id, doctor_id, concern, request_type, status,
                 patient_contact, patient_email, govt_id_no, current_address, payment_mode, requested_at)
                VALUES (%s, %s, %s, %s, 'APPOINTMENT', 'CONFIRMED', %s, %s, %s, %s, %s, NOW())
                """,
                (
                    patient_id,
                    hospital_id,
                    doctor_id,
                    concern.strip(),
                    patient_contact.strip(),
                    patient_email.strip(),
                    govt_id_no.strip(),
                    current_address.strip(),
                    clean_payment,
                ),
            )
            appt_id = cursor.lastrowid
            connection.commit()

            return {
                "appointment_id": appt_id,
                "status": "CONFIRMED",
                "payment_mode": clean_payment,
                "doctor_name": doc["full_name"],
            }
        except Exception:
            if connection:
                connection.rollback()
            raise
        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.autocommit = True


def fetch_patient_appointments_service(connection, patient_id: int) -> list:
    """
    Fetches all appointments and emergency records for a patient across the network.
    """
    cursor = None
    try:
        connection.autocommit = True
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                a.appointment_id,
                a.concern,
                a.request_type,
                a.status,
                a.payment_mode,
                a.scheduled_time,
                a.requested_at,
                a.govt_id_no,
                a.current_address,
                h.name AS hospital_name,
                h.phone AS hospital_phone,
                COALESCE(d.full_name, 'N/A') AS doctor_name,
                COALESCE(d.specialty, 'Emergency') AS specialty
            FROM appointments a
            JOIN hospitals h ON a.hospital_id = h.hospital_id
            LEFT JOIN doctors d ON a.doctor_id = d.doctor_id
            WHERE a.patient_id = %s
            ORDER BY a.requested_at DESC
            """,
            (patient_id,),
        )
        rows = cursor.fetchall()
        for r in rows:
            if r["requested_at"]:
                r["requested_at"] = r["requested_at"].strftime("%Y-%m-%d %I:%M %p")
        return rows
    finally:
        if cursor:
            cursor.close()


def search_emergency_resources_service(connection, resource_query: str) -> dict:
    """
    Queries live hospital emergency inventory and returns ambulance control room contacts.
    """
    q = resource_query.lower().strip()
    target = "ICU Bed"
    if "vent" in q:
        target = "Ventilator"
    elif "emerg" in q:
        target = "Emergency Bed"
    elif "gen" in q or "ward" in q:
        target = "General Bed"
    elif "icu" in q:
        target = "ICU Bed"

    cursor = None
    try:
        connection.autocommit = True
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT h.hospital_id, h.name AS hospital_name, h.city, h.address,
                   h.phone, h.ambulance_phone, h.email,
                   r.resource_id, r.resource_name, r.available_quantity, r.total_quantity
            FROM resources r
            JOIN hospitals h ON r.hospital_id = h.hospital_id
            WHERE r.resource_name = %s AND r.available_quantity > 0
            ORDER BY r.available_quantity DESC
            """,
            (target,),
        )
        return {"resource_name": target, "hospitals": cursor.fetchall()}
    finally:
        if cursor:
            cursor.close()


# =====================================================================
# 2. CLI TERMINAL INTERFACE (For main.py compatibility)
# =====================================================================

def book_doctor_appointment(connection, patient_id):
    """
    CLI interactive OPD booking backed by create_appointment_service().
    """
    if connection and connection.is_connected():
        try:
            connection.rollback()
        except Exception:
            pass

    print("\n===== BOOK DOCTOR APPOINTMENT =====")

    cursor = None
    try:
        connection.autocommit = True
        cursor = connection.cursor(dictionary=True)

        # Fetch patient defaults
        cursor.execute("SELECT * FROM patients WHERE patient_id = %s", (patient_id,))
        patient = cursor.fetchone()
        if not patient:
            print("Patient record not found.")
            return

        # 1. Fetch available hospitals
        cursor.execute("SELECT hospital_id, name, city, address FROM hospitals ORDER BY hospital_id ASC")
        hospitals = cursor.fetchall()

        if not hospitals:
            print("No hospitals found in database.")
            return

        print("\nAvailable Hospitals:")
        for h in hospitals:
            print(f"[{h['hospital_id']}] {h['name']} - {h['city']}")

        hospital_id_input = input("\nEnter Hospital ID: ").strip()
        if not hospital_id_input.isdigit():
            print("Invalid Hospital ID.")
            return
        hospital_id = int(hospital_id_input)

        # 2. Fetch doctors in selected hospital
        cursor.execute(
            """
            SELECT doctor_id, full_name, specialty
            FROM doctors
            WHERE hospital_id = %s
            ORDER BY doctor_id ASC
            """,
            (hospital_id,),
        )
        doctors = cursor.fetchall()

        if not doctors:
            print("No doctors registered at this hospital.")
            return

        print("\nAvailable Doctors:")
        for d in doctors:
            print(f"[{d['doctor_id']}] {d['full_name']} ({d['specialty']})")

        doctor_id_input = input("\nEnter Doctor ID: ").strip()
        if not doctor_id_input.isdigit():
            print("Invalid Doctor ID.")
            return
        doctor_id = int(doctor_id_input)

        concern = input("Enter Chief Medical Concern: ").strip() or "General Consultation"
        govt_id = input(f"Enter Govt ID / Aadhaar [{patient.get('govt_id_no') or 'Required'}]: ").strip() or (patient.get("govt_id_no") or "")
        address = input(f"Enter Current Address [{patient.get('current_address') or 'Required'}]: ").strip() or (patient.get("current_address") or "")
        pay_choice = input("Payment Mode (1 = Pay on Desk, 2 = Online Paid) [1]: ").strip()
        payment_mode = "ONLINE_PAID" if pay_choice == "2" else "PAY_ON_DESK"

        cursor.close()
        cursor = None

        result = create_appointment_service(
            connection=connection,
            patient_id=patient_id,
            hospital_id=hospital_id,
            doctor_id=doctor_id,
            concern=concern,
            patient_name=patient["full_name"],
            patient_contact=patient["phone"],
            patient_email=patient.get("email") or "",
            govt_id_no=govt_id,
            current_address=address,
            payment_mode=payment_mode,
        )
        print(f"\nAppointment #{result['appointment_id']} CONFIRMED with {result['doctor_name']} ({result['payment_mode']})!")

    except (mysql.connector.Error, ValueError) as err:
        if connection:
            connection.rollback()
        print(f"\nBooking failed: {err}")

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.autocommit = True


def view_my_appointments(connection, patient_id):
    """
    CLI view of all past and active appointments for the logged-in patient.
    """
    if connection and connection.is_connected():
        try:
            connection.rollback()
        except Exception:
            pass

    try:
        records = fetch_patient_appointments_service(connection, patient_id)
        if not records:
            print("\nNo appointments or emergency requests found.")
            return

        print("\n===== MY APPOINTMENTS & REQUESTS =====")
        for r in records:
            print(f"\nRequest ID : {r['appointment_id']}")
            print(f"Type       : {r['request_type']}")
            print(f"Hospital   : {r['hospital_name']}")
            print(f"Doctor     : {r['doctor_name']}")
            print(f"Concern    : {r['concern']}")
            print(f"Status     : {r['status']}")
            print(f"Payment    : {r['payment_mode']}")
            print(f"Requested  : {r['requested_at']}")
            print("-" * 45)
    except mysql.connector.Error as err:
        print(f"Error fetching appointments: {err}")


def request_emergency_resource(connection, patient_id):
    """
    CLI emergency bed/ventilator lookup and verbal ambulance control room dispatch.
    """
    if connection and connection.is_connected():
        try:
            connection.rollback()
        except Exception:
            pass

    print("\n===== EMERGENCY RESOURCE & AMBULANCE LOOKUP =====")
    print("1. ICU Bed")
    print("2. Emergency Bed")
    print("3. General Bed")
    print("4. Ventilator")

    choice = input("Enter choice: ").strip()
    resource_map = {
        "1": "ICU Bed",
        "2": "Emergency Bed",
        "3": "General Bed",
        "4": "Ventilator",
    }

    if choice not in resource_map:
        print("Invalid resource choice.")
        return

    try:
        data = search_emergency_resources_service(connection, resource_map[choice])
        hospitals = data["hospitals"]

        if not hospitals:
            print(f"\nNo hospitals with available {data['resource_name']}s found.")
            return

        print(f"\n===== HOSPITALS WITH AVAILABLE {data['resource_name'].upper()}S =====")
        for h in hospitals:
            print(f"\nHospital ID     : {h['hospital_id']}")
            print(f"Hospital        : {h['hospital_name']} ({h['city']})")
            print(f"Address         : {h['address']}")
            print(f"Available Units : {h['available_quantity']} / {h['total_quantity']}")
            print(f"Ambulance Desk  : {h['ambulance_phone']}  <-- Call directly for verbal dispatch")
            print(f"Hospital Desk   : {h['phone']}")
            print("-" * 55)

    except mysql.connector.Error as err:
        print(f"Emergency lookup failed: {err}")


def booking_menu(connection, patient_id):
    """
    Main patient menu handler for CareGrid bookings.
    """
    while True:
        if connection and connection.is_connected():
            try:
                connection.rollback()
            except Exception:
                pass

        print("\n===== CAREGRID BOOKING =====")
        print("1. Book Doctor Appointment")
        print("2. View My Appointments")
        print("3. Emergency Resource & Ambulance Control Lookup")
        print("0. Back")

        choice = input("Enter choice: ").strip()

        if choice == "1":
            book_doctor_appointment(connection, patient_id)
        elif choice == "2":
            view_my_appointments(connection, patient_id)
        elif choice == "3":
            request_emergency_resource(connection, patient_id)
        elif choice == "0":
            break
        else:
            print("Invalid choice. Please try again.")


# Alias for main.py compatibility
appointment_menu = booking_menu