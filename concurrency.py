import os
import threading
import mysql.connector
from getpass import getpass

# OS Concept 1: Mutual Exclusion Locks (Prevents race conditions across threads)
mutex = threading.Lock()
resource_mutex = threading.Lock()

DB_PASSWORD = os.environ.get("CAREGRID_DB_PASSWORD", "")


def connect():
    return mysql.connector.connect(
        host="127.0.0.1",
        user="root",
        password=DB_PASSWORD,
        database="caregrid",
    )


def _extract_resource_name(concern_text: str) -> str:
    """
    Maps an emergency concern string (e.g. 'Emergency Allocation: ICU Bed')
    to the matching resource_name in the resources table.
    """
    if not concern_text:
        return ""
    text = concern_text.lower()
    if "ventilator" in text:
        return "Ventilator"
    if "icu" in text:
        return "ICU Bed"
    if "emergency bed" in text:
        return "Emergency Bed"
    if "general bed" in text:
        return "General Bed"
    return ""


def parallel_hospital_snapshot(hospital_id: int) -> dict:
    """
    OS Concept 2: Multithreading (Concurrent I/O)
    Spawns two worker threads to fetch hospital resource inventory and the
    Priority + FCFS ordered patient queue simultaneously, synchronizing via join().
    """
    snapshot = {"resources": [], "appointments": []}

    def fetch_resources_worker():
        conn = connect()
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(
                """
                SELECT resource_id, resource_name, available_quantity, total_quantity
                FROM resources
                WHERE hospital_id = %s
                ORDER BY resource_id ASC
                """,
                (hospital_id,),
            )
            snapshot["resources"] = cur.fetchall()
        finally:
            cur.close()
            conn.close()

    def fetch_priority_queue_worker():
        conn = connect()
        cur = conn.cursor(dictionary=True)
        try:
            # OS Concept 3: Non-Preemptive Priority + FCFS Scheduling
            # EMERGENCY = Priority 1, APPOINTMENT = Priority 2, ties broken by requested_at (FCFS)
            cur.execute(
                """
                SELECT a.appointment_id, a.concern, a.request_type, a.status,
                       a.payment_mode, a.scheduled_time, a.requested_at,
                       a.govt_id_no, a.current_address,
                       p.full_name AS patient_name, p.phone AS patient_phone,
                       d.full_name AS doctor_name, d.specialty,
                       CASE WHEN a.request_type = 'EMERGENCY' THEN 1 ELSE 2 END AS priority_level
                FROM appointments a
                JOIN patients p ON a.patient_id = p.patient_id
                LEFT JOIN doctors d ON a.doctor_id = d.doctor_id
                WHERE a.hospital_id = %s
                ORDER BY priority_level ASC, a.requested_at ASC
                """,
                (hospital_id,),
            )
            rows = cur.fetchall()
            for r in rows:
                if r["requested_at"]:
                    r["requested_at"] = r["requested_at"].strftime("%Y-%m-%d %I:%M %p")
            snapshot["appointments"] = rows
        finally:
            cur.close()
            conn.close()

    t1 = threading.Thread(target=fetch_resources_worker, name="Thread-ResourceInventory")
    t2 = threading.Thread(target=fetch_priority_queue_worker, name="Thread-PriorityScheduler")
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    return snapshot


def allocate_resource(appointment_id):
    """
    OS Concept 4: Pessimistic Row-Level Locking (SELECT ... FOR UPDATE)
    within READ COMMITTED isolation to prevent double-allocation of scarce beds.
    """
    connection = None
    cursor = None

    try:
        connection = connect()
        connection.start_transaction(isolation_level="READ COMMITTED")
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT hospital_id, concern
            FROM appointments
            WHERE appointment_id = %s
            AND request_type = 'EMERGENCY'
            """,
            (appointment_id,),
        )

        request = cursor.fetchone()
        resource_name = _extract_resource_name(request["concern"]) if request else ""

        if not request or not resource_name:
            connection.rollback()
            print(f"Request {appointment_id}: Not found or invalid emergency resource.")
            return

        # Lock the hospital resource row
        cursor.execute(
            """
            SELECT resource_id, available_quantity
            FROM resources
            WHERE hospital_id = %s
            AND resource_name = %s
            FOR UPDATE
            """,
            (request["hospital_id"], resource_name),
        )

        resource = cursor.fetchone()

        if not resource or resource["available_quantity"] <= 0:
            connection.rollback()
            print(f"Request {appointment_id}: No {resource_name} available.")
            return

        # Lock and recheck the appointment
        cursor.execute(
            """
            SELECT status, hospital_id, concern
            FROM appointments
            WHERE appointment_id = %s
            FOR UPDATE
            """,
            (appointment_id,),
        )

        current = cursor.fetchone()

        if (
            not current
            or current["status"] != "PENDING"
            or current["hospital_id"] != request["hospital_id"]
        ):
            connection.rollback()
            print(f"Request {appointment_id}: Not eligible.")
            return

        # Decrease availability safely
        cursor.execute(
            """
            UPDATE resources
            SET available_quantity = available_quantity - 1
            WHERE resource_id = %s
            AND available_quantity > 0
            """,
            (resource["resource_id"],),
        )

        if cursor.rowcount != 1:
            connection.rollback()
            print(f"Request {appointment_id}: Allocation failed.")
            return

        # Confirm the same emergency request
        cursor.execute(
            """
            UPDATE appointments
            SET status = 'CONFIRMED'
            WHERE appointment_id = %s
            AND status = 'PENDING'
            """,
            (appointment_id,),
        )

        if cursor.rowcount != 1:
            connection.rollback()
            print(f"Request {appointment_id}: Status changed.")
            return

        connection.commit()
        print(f"Request {appointment_id}: ALLOCATED ({resource_name}) successfully!")

    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        print(f"Request {appointment_id}: Database error: {error}")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def synchronized_allocation(appointment_id):
    with mutex:
        allocate_resource(appointment_id)


def run_test():
    global DB_PASSWORD

    print("\n===== CAREGRID CONCURRENCY TEST =====")
    print("Uses existing PENDING emergency requests.")
    print("Successful allocations change database records.")

    if not DB_PASSWORD:
        DB_PASSWORD = getpass("Enter MySQL root password: ")

    try:
        connection = connect()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                a.appointment_id,
                h.name AS hospital,
                a.concern
            FROM appointments a
            JOIN hospitals h ON a.hospital_id = h.hospital_id
            WHERE a.request_type = 'EMERGENCY'
            AND a.status = 'PENDING'
            ORDER BY a.appointment_id
            """
        )

        raw_requests = cursor.fetchall()
        requests = []
        for req in raw_requests:
            res_name = _extract_resource_name(req["concern"])
            if not res_name:
                continue
            cursor.execute(
                """
                SELECT r.available_quantity
                FROM resources r
                JOIN hospitals h ON r.hospital_id = h.hospital_id
                WHERE h.name = %s AND r.resource_name = %s
                """,
                (req["hospital"], res_name),
            )
            res_row = cursor.fetchone()
            req["requested_resource"] = res_name
            req["available_quantity"] = res_row["available_quantity"] if res_row else 0
            requests.append(req)

        cursor.close()
        connection.close()

        if not requests:
            print("No pending emergency requests found.")
            return

        print("\n===== PENDING REQUESTS =====")
        for request in requests:
            print(
                f"ID: {request['appointment_id']} | "
                f"Hospital: {request['hospital']} | "
                f"Resource: {request['requested_resource']} | "
                f"Available: {request['available_quantity']}"
            )

        ids = input("\nEnter two Request IDs separated by space: ").split()

        if (
            len(ids) != 2
            or not all(value.isdigit() for value in ids)
            or ids[0] == ids[1]
        ):
            print("Enter two different numeric Request IDs.")
            return

        first = next((r for r in requests if r["appointment_id"] == int(ids[0])), None)
        second = next((r for r in requests if r["appointment_id"] == int(ids[1])), None)

        if not first or not second:
            print("Both IDs must be pending emergency requests.")
            return

        if (
            first["hospital"] != second["hospital"]
            or first["requested_resource"] != second["requested_resource"]
        ):
            print("Choose requests for the same hospital and resource.")
            return

        print("\n1. Python Mutex + MySQL Transaction")
        print("2. MySQL Transaction Only")

        mode = input("Select mode: ").strip()

        if mode == "1":
            worker = synchronized_allocation
        elif mode == "2":
            worker = allocate_resource
        else:
            print("Invalid mode.")
            return

        confirm = input("Allocate resources for these requests? (yes/no): ").strip().lower()
        if confirm != "yes":
            print("Test cancelled.")
            return

        threads = [
            threading.Thread(target=worker, args=(int(request_id),))
            for request_id in ids
        ]

        print("\nStarting concurrent requests...")
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        print("\nConcurrency test completed.")

    except mysql.connector.Error as error:
        print("Database error:", error)


if __name__ == "__main__":
    run_test()