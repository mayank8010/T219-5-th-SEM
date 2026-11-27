import hashlib
import os
import re
from database import connect_db


def make_password_hash(plain_password: str) -> str:
    salt = os.urandom(16)
    iterations = 260000
    hashed = hashlib.pbkdf2_hmac("sha256", plain_password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${hashed.hex()}"


def slugify_hospital(name: str) -> str:
    clean = re.sub(r"[^a-z0-9]+", "", name.lower())
    return clean[:16] if clean else "hospital"


def setup_demo_accounts():
    conn = connect_db()
    cur = conn.cursor(dictionary=True)

    try:
        cur.execute("SELECT hospital_id, name, city FROM hospitals ORDER BY hospital_id ASC")
        hospitals = cur.fetchall()

        if not hospitals:
            print("No hospitals found in database. Please run seed_data.py first.")
            return

        print("\n" + "=" * 88)
        print(f"{'HOSPITAL ID':<12} | {'HOSPITAL NAME':<38} | {'STAFF LOGIN ID':<16} | {'PASSWORD'}")
        print("=" * 88)

        for h in hospitals:
            hid = h["hospital_id"]
            hname = h["name"]
            slug = slugify_hospital(hname)
            staff_login_id = f"staff_{slug}_{hid}"
            staff_password = f"{slug}_123"
            pw_hash = make_password_hash(staff_password)

            cur.execute("SELECT staff_id FROM hospital_staff WHERE hospital_id = %s LIMIT 1", (hid,))
            existing_staff = cur.fetchone()

            if existing_staff:
                cur.execute(
                    """
                    UPDATE hospital_staff
                    SET login_id = %s, password_hash = %s, full_name = %s
                    WHERE staff_id = %s
                    """,
                    (staff_login_id, pw_hash, f"{hname} Desk Admin", existing_staff["staff_id"]),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO hospital_staff (hospital_id, full_name, login_id, password_hash)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (hid, f"{hname} Desk Admin", staff_login_id, pw_hash),
                )

            print(f"{hid:<12} | {hname[:38]:<38} | {staff_login_id:<16} | {staff_password}")

        doctor_demo_pass = "Doctor@123"
        doctor_pw_hash = make_password_hash(doctor_demo_pass)

        cur.execute("SELECT doctor_id, hospital_id, full_name, specialty, login_id FROM doctors ORDER BY hospital_id, doctor_id")
        all_doctors = cur.fetchall()

        for idx, d in enumerate(all_doctors, start=1):
            clean_login = d["login_id"] or f"doc_{d['hospital_id']}_{d['doctor_id']}"
            cur.execute(
                "UPDATE doctors SET login_id = %s, password_hash = %s WHERE doctor_id = %s",
                (clean_login, doctor_pw_hash, d["doctor_id"]),
            )

        conn.commit()

        print("\n" + "=" * 88)
        print("GRAPHIC ERA HOSPITAL DOCTORS (DEMO CREDENTIALS)")
        print("=" * 88)
        print(f"{'DOC ID':<8} | {'DOCTOR NAME':<28} | {'SPECIALTY':<20} | {'LOGIN ID':<16} | {'PASSWORD'}")
        print("-" * 88)

        cur.execute(
            """
            SELECT d.doctor_id, d.full_name, d.specialty, d.login_id, h.name AS hospital_name
            FROM doctors d
            JOIN hospitals h ON d.hospital_id = h.hospital_id
            WHERE LOWER(h.name) LIKE '%graphic%' OR h.hospital_id = 1
            ORDER BY d.doctor_id ASC
            """
        )
        ge_doctors = cur.fetchall()

        for d in ge_doctors:
            print(
                f"{d['doctor_id']:<8} | {d['full_name'][:28]:<28} | "
                f"{d['specialty'][:20]:<20} | {d['login_id']:<16} | {doctor_demo_pass}"
            )

        print("\n" + "=" * 88)
        print("SAMPLE DOCTORS FROM OTHER HOSPITALS (ALL USE PASSWORD: Doctor@123)")
        print("=" * 88)
        cur.execute(
            """
            SELECT d.doctor_id, h.name AS hospital_name, d.full_name, d.specialty, d.login_id
            FROM doctors d
            JOIN hospitals h ON d.hospital_id = h.hospital_id
            WHERE LOWER(h.name) NOT LIKE '%graphic%' AND h.hospital_id != 1
            GROUP BY h.hospital_id, d.doctor_id, h.name, d.full_name, d.specialty, d.login_id
            ORDER BY h.hospital_id ASC
            LIMIT 12
            """
        )
        other_docs = cur.fetchall()
        seen_hospitals = set()
        for d in other_docs:
            if d["hospital_name"] in seen_hospitals:
                continue
            seen_hospitals.add(d["hospital_name"])
            print(
                f"Hosp: {d['hospital_name'][:26]:<26} | {d['full_name'][:22]:<22} | "
                f"{d['specialty'][:16]:<16} | ID: {d['login_id']} | Pass: {doctor_demo_pass}"
            )

        print("\nAll demo staff and doctor credentials updated in MySQL successfully!")

    except Exception as e:
        conn.rollback()
        print("Error setting up demo credentials:", e)
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    setup_demo_accounts()