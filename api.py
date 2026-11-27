import hashlib
import hmac
import os
import socket
import uuid
from typing import Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from database import connect_db
import search as search_module

app = FastAPI(title="CareGrid API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DEMO_QR_SESSIONS: dict[str, dict] = {}
DEMO_RESOURCE_QR_SESSIONS: dict[str, dict] = {}

EXCLUDED_RESOURCES = ("oxygen cylinder", "ambulance", "operation theatre")

URGENCY_PRIORITY_MAP = {
    "P1_CRITICAL": 1,
    "CRITICAL": 1,
    "EMERGENCY": 1,
    "P2_URGENT": 2,
    "URGENT": 2,
    "P3_STANDARD": 3,
    "STANDARD": 3,
    "NORMAL": 3,
}

RESOURCE_DEFAULT_PRIORITY = {
    "ventilator": (1, "P1_CRITICAL"),
    "icu bed": (1, "P1_CRITICAL"),
    "emergency bed": (1, "P1_CRITICAL"),
    "nicu bed": (2, "P2_URGENT"),
    "dialysis machine": (2, "P2_URGENT"),
    "isolation bed": (2, "P2_URGENT"),
    "general bed": (3, "P3_STANDARD"),
    "mri machine": (3, "P3_STANDARD"),
    "ct scan machine": (3, "P3_STANDARD"),
    "x-ray machine": (3, "P3_STANDARD"),
}

SYMPTOM_SPECIALTY_MAP = {
    "chest": ["cardiology", "cardiologist", "heart", "pulmonology", "general medicine"],
    "heart": ["cardiology", "cardiologist", "cardiac"],
    "bp": ["cardiology", "general medicine"],
    "breath": ["pulmonology", "cardiology", "general medicine"],
    "lung": ["pulmonology", "chest"],
    "headache": ["neurology", "neurologist", "general medicine"],
    "migraine": ["neurology", "neurologist"],
    "brain": ["neurology", "neurosurgery"],
    "nerve": ["neurology", "neurologist"],
    "bone": ["orthopedics", "orthopedic", "ortho"],
    "joint": ["orthopedics", "orthopedic", "ortho"],
    "fracture": ["orthopedics", "orthopedic", "ortho"],
    "knee": ["orthopedics", "orthopedic", "ortho"],
    "back pain": ["orthopedics", "orthopedic", "neurology"],
    "skin": ["dermatology", "dermatologist"],
    "rash": ["dermatology", "dermatologist"],
    "allergy": ["dermatology", "general medicine", "ent"],
    "acne": ["dermatology", "dermatologist"],
    "child": ["pediatrics", "pediatrician"],
    "baby": ["pediatrics", "pediatrician"],
    "fever": ["general medicine", "pediatrics", "internal medicine"],
    "cold": ["general medicine", "ent"],
    "cough": ["general medicine", "pulmonology", "ent"],
    "ear": ["ent", "otolaryngology"],
    "nose": ["ent", "otolaryngology"],
    "throat": ["ent", "otolaryngology"],
    "eye": ["ophthalmology", "ophthalmologist"],
    "vision": ["ophthalmology", "ophthalmologist"],
    "tooth": ["dental", "dentist"],
    "dental": ["dental", "dentist"],
    "stomach": ["gastroenterology", "general medicine"],
    "acidity": ["gastroenterology", "general medicine"],
    "liver": ["gastroenterology", "hepatology"],
    "kidney": ["nephrology", "urology"],
    "urine": ["urology", "nephrology"],
    "pregnancy": ["gynecology", "obstetrics", "gynecologist"],
    "women": ["gynecology", "obstetrics"],
}


def get_public_or_lan_base_url() -> str:
    env_url = (
        os.getenv("PUBLIC_BASE_URL")
        or os.getenv("RENDER_EXTERNAL_URL")
        or os.getenv("APP_URL")
        or ""
    ).strip().rstrip("/")
    if env_url:
        return env_url
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            return f"http://{ip}:8000"
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127."):
                return f"http://{ip}:8000"
    except Exception:
        pass
    return "http://127.0.0.1:8000"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations_str, salt_hex, hash_hex = stored_hash.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        computed = hashlib.pbkdf2_hmac("sha256", plain_password.encode(), salt, iterations)
        return hmac.compare_digest(computed, expected)
    except Exception:
        return False


def serialize_rows(rows: list) -> list:
    for row in rows:
        for k, v in list(row.items()):
            if hasattr(v, "isoformat"):
                row[k] = str(v)
            elif hasattr(v, "is_finite"):
                row[k] = float(v)
    return rows


class PatientLoginRequest(BaseModel):
    phone: str


class PatientRegisterRequest(BaseModel):
    full_name: str
    date_of_birth: str
    gender: str
    phone: str
    email: Optional[str] = ""
    city: str


class StaffLoginRequest(BaseModel):
    hospital_id: int
    login_id: str
    password: str


class DoctorLoginRequest(BaseModel):
    login_id: str
    password: str


class AppointmentBookRequest(BaseModel):
    patient_id: int
    hospital_id: int
    doctor_id: int
    concern: str
    patient_name: str
    patient_contact: str
    patient_email: Optional[str] = ""
    govt_id_no: str
    current_address: str
    payment_mode: str = "PAY_ON_DESK"


class QrSessionCreateRequest(BaseModel):
    booking: AppointmentBookRequest


class QrActionRequest(BaseModel):
    action: str


class ResourceBookRequest(BaseModel):
    patient_id: int
    hospital_id: int
    resource_id: Optional[int] = None
    resource_name: str
    quantity: int = 1
    unit_price: Optional[float] = None
    total_amount: Optional[float] = None
    patient_name: str
    patient_contact: str
    govt_id_no: str
    current_address: str
    concern: str = "Emergency resource admission"
    urgency_level: str = "AUTO"
    payment_mode: str = "PAY_ON_DESK"


class ResourceQrCreateRequest(BaseModel):
    booking: ResourceBookRequest


class ResourceUpdateRequest(BaseModel):
    hospital_id: int
    resource_name: str
    available_quantity: int
    total_quantity: Optional[int] = None


class StatusUpdateRequest(BaseModel):
    status: str


class DoctorManageRequest(BaseModel):
    status: str
    scheduled_time: Optional[str] = None


@app.post("/api/auth/patient/login")
def patient_login(req: PatientLoginRequest):
    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT * FROM patients WHERE phone = %s", (req.phone.strip(),))
        patient = cur.fetchone()
        if not patient:
            raise HTTPException(status_code=404, detail="Phone number not registered. Use New Patient Entry first.")
        serialize_rows([patient])
        return {"patient": patient}
    finally:
        cur.close()
        conn.close()


@app.post("/api/auth/patient/register")
def patient_register(req: PatientRegisterRequest):
    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT * FROM patients WHERE phone = %s", (req.phone.strip(),))
        existing = cur.fetchone()
        if existing:
            serialize_rows([existing])
            return {"patient": existing}

        cur.execute(
            """
            INSERT INTO patients (full_name, date_of_birth, gender, phone, email, city)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                req.full_name.strip(),
                req.date_of_birth,
                req.gender,
                req.phone.strip(),
                req.email.strip() if req.email else "",
                req.city.strip(),
            ),
        )
        conn.commit()
        new_id = cur.lastrowid
        cur.execute("SELECT * FROM patients WHERE patient_id = %s", (new_id,))
        patient = cur.fetchone()
        serialize_rows([patient])
        return {"patient": patient}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        cur.close()
        conn.close()


@app.post("/api/auth/staff/login")
def staff_login(req: StaffLoginRequest):
    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT s.staff_id, s.hospital_id, s.full_name, s.login_id, s.password_hash, h.name AS hospital_name
            FROM hospital_staff s
            JOIN hospitals h ON s.hospital_id = h.hospital_id
            WHERE s.hospital_id = %s AND s.login_id = %s
            """,
            (req.hospital_id, req.login_id.strip()),
        )
        staff = cur.fetchone()
        if not staff or not verify_password(req.password, staff["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid Staff ID, Hospital ID, or Password.")

        del staff["password_hash"]
        return {"staff": staff}
    finally:
        cur.close()
        conn.close()


@app.post("/api/auth/doctor/login")
def doctor_login(req: DoctorLoginRequest):
    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT d.*, h.name AS hospital_name
            FROM doctors d
            LEFT JOIN hospitals h ON d.hospital_id = h.hospital_id
            WHERE d.login_id = %s
            """,
            (req.login_id.strip(),),
        )
        doctor = cur.fetchone()
        if not doctor or not verify_password(req.password, doctor["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid Doctor Login ID or Password.")

        doctor.pop("password_hash", None)
        doctor["full_name"] = doctor.get("full_name") or doctor.get("doctor_name") or doctor.get("name") or "Doctor"
        doctor["specialty"] = doctor.get("specialty") or doctor.get("department") or "General Medicine"
        serialize_rows([doctor])
        return {"doctor": doctor}
    finally:
        cur.close()
        conn.close()


@app.get("/api/hospitals")
def get_hospitals(city: str = Query("Dehradun")):
    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT * FROM hospitals WHERE LOWER(city) = LOWER(%s) ORDER BY hospital_id ASC", (city.strip(),))
        hospitals = cur.fetchall()
        if not hospitals:
            cur.execute("SELECT * FROM hospitals ORDER BY hospital_id ASC")
            hospitals = cur.fetchall()
        for h in hospitals:
            est = h.get("established_year") or 2005
            h["years_established"] = max(1, 2026 - int(est))
        serialize_rows(hospitals)
        return {"hospitals": hospitals}
    finally:
        cur.close()
        conn.close()


@app.get("/api/doctors/search")
def search_doctors(concern: str = Query(...)):
    q = concern.strip()
    q_lower = q.lower()

    target_keywords: list[str] = []
    matched_dept = ""
    score = 0.90

    for symptom_key, specialties in SYMPTOM_SPECIALTY_MAP.items():
        if symptom_key in q_lower:
            target_keywords.extend(specialties)
            if not matched_dept:
                matched_dept = specialties[0].title()

    try:
        if hasattr(search_module, "match_specialty_from_concern"):
            nlp_dept, nlp_score = search_module.match_specialty_from_concern(q)
            if nlp_dept:
                target_keywords.append(str(nlp_dept).lower())
                if not matched_dept:
                    matched_dept = str(nlp_dept)
                    score = float(nlp_score or 0.88)
    except Exception:
        pass

    query_tokens = [t for t in q_lower.replace(",", " ").split() if len(t) >= 3]
    target_keywords.extend(query_tokens)

    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT d.*, h.name AS hospital_name, h.city
            FROM doctors d
            LEFT JOIN hospitals h ON d.hospital_id = h.hospital_id
            """
        )
        all_docs = cur.fetchall()

        scored_docs = []
        for d in all_docs:
            d.pop("password_hash", None)
            doc_name = d.get("full_name") or d.get("doctor_name") or d.get("name") or "Specialist"
            specialty = d.get("specialty") or d.get("department") or "General Medicine"
            about = d.get("specialty_about") or d.get("bio") or d.get("about") or ""
            exp_years = d.get("total_exp_years") or d.get("experience_years") or d.get("experience") or 5
            working_days = d.get("working_days") or d.get("availability") or "Mon - Sat"
            hosp_id = d.get("hospital_id") or 1
            hosp_name = d.get("hospital_name") or "CareGrid Network Hospital"
            city = d.get("city") or "Dehradun"

            d["full_name"] = doc_name
            d["specialty"] = specialty
            d["specialty_about"] = about
            d["total_exp_years"] = exp_years
            d["working_days"] = working_days
            d["hospital_id"] = hosp_id
            d["hospital_name"] = hosp_name
            d["city"] = city

            spec_lower = specialty.lower()
            name_lower = doc_name.lower()
            about_lower = about.lower()

            match_points = 0
            if q_lower and q_lower in name_lower:
                match_points += 10
            if q_lower and q_lower in spec_lower:
                match_points += 8
            for kw in target_keywords:
                if kw in spec_lower:
                    match_points += 5
                elif kw in about_lower or kw in name_lower:
                    match_points += 2

            if match_points > 0:
                scored_docs.append((match_points, d))

        scored_docs.sort(key=lambda item: item[0], reverse=True)
        results = [item[1] for item in scored_docs]

        if results:
            if not matched_dept:
                matched_dept = results[0]["specialty"]
        else:
            matched_dept = matched_dept or "No exact specialty match"
            results = []

        serialize_rows(results)
        return {
            "matched_department": matched_dept,
            "similarity_score": round(float(score), 2),
            "doctors": results,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Doctor search error: {str(e)}")
    finally:
        cur.close()
        conn.close()


def insert_appointment_record(b: dict, payment_mode: str, initial_status: str = "PENDING") -> tuple[int, str, str]:
    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        try:
            cur.execute(
                "UPDATE patients SET govt_id_no = %s, current_address = %s WHERE patient_id = %s",
                (b["govt_id_no"].strip(), b["current_address"].strip(), b["patient_id"]),
            )
        except Exception:
            pass

        cur.execute("SELECT * FROM doctors WHERE doctor_id = %s", (b["doctor_id"],))
        doc = cur.fetchone() or {}
        doc_name = doc.get("full_name") or doc.get("doctor_name") or doc.get("name") or "Specialist"
        doc_dept = doc.get("specialty") or doc.get("department") or "General Medicine"

        cur.execute("SHOW COLUMNS FROM appointments")
        col_rows = cur.fetchall()

        norm_payment = str(payment_mode or "PAY_ON_DESK").strip().upper()
        if norm_payment in ("PAY_LATER", "DESK", "CASH", "OFFLINE", "PAY_ON_DESK"):
            norm_payment = "PAY_ON_DESK"
        elif norm_payment in ("PAID", "ONLINE", "QR", "UPI", "ONLINE_PAID"):
            norm_payment = "ONLINE_PAID"

        mapped_payment = norm_payment
        mapped_status = str(initial_status or "PENDING").strip().upper()

        for r in col_rows:
            field = r["Field"]
            col_type = str(r.get("Type") or "").lower()
            if field == "payment_mode" and col_type.startswith("enum("):
                allowed = [x.strip().strip("'\"") for x in col_type[5:-1].split(",")]
                if norm_payment in allowed:
                    mapped_payment = norm_payment
                elif norm_payment == "ONLINE_PAID":
                    for candidate in ("ONLINE_PAID", "PAID", "ONLINE", "QR", "UPI"):
                        if candidate in allowed:
                            mapped_payment = candidate
                            break
                else:
                    for candidate in ("PAY_ON_DESK", "PAY_LATER", "DESK", "CASH", "OFFLINE"):
                        if candidate in allowed:
                            mapped_payment = candidate
                            break
                    else:
                        mapped_payment = allowed[-1] if allowed else "PAY_ON_DESK"

            if field == "status" and col_type.startswith("enum("):
                allowed_st = [x.strip().strip("'\"") for x in col_type[5:-1].split(",")]
                if mapped_status not in allowed_st:
                    for candidate in (mapped_status, "PENDING", "RESERVED", "CONFIRMED"):
                        if candidate in allowed_st:
                            mapped_status = candidate
                            break
                    if mapped_status not in allowed_st and allowed_st:
                        mapped_status = allowed_st[0]

        candidate_values = {
            "patient_id": b["patient_id"],
            "hospital_id": b["hospital_id"],
            "doctor_id": b["doctor_id"],
            "request_type": "APPOINTMENT",
            "priority_level": 2,
            "concern": b["concern"].strip(),
            "patient_name": b["patient_name"].strip(),
            "patient_contact": b["patient_contact"].strip(),
            "patient_email": b["patient_email"].strip() if b.get("patient_email") else "",
            "govt_id_no": b["govt_id_no"].strip(),
            "current_address": b["current_address"].strip(),
            "payment_mode": mapped_payment,
            "status": mapped_status,
            "consultation_fee": 500,
            "fee": 500,
            "amount": 500,
            "department": doc_dept,
            "specialty": doc_dept,
        }

        insert_cols = []
        params = []

        for r in col_rows:
            field = r["Field"]
            extra = str(r.get("Extra") or "").lower()
            if "auto_increment" in extra or "generated" in extra:
                continue

            col_type = str(r.get("Type") or "").lower()
            is_nullable = str(r.get("Null") or "").upper() == "YES"
            has_default = r.get("Default") is not None

            if field in candidate_values:
                insert_cols.append(field)
                params.append(candidate_values[field])
            elif not is_nullable and not has_default:
                if "int" in col_type or "decimal" in col_type or "float" in col_type or "double" in col_type:
                    val = 1 if field.endswith("_id") else 0
                elif "date" in col_type and "time" not in col_type:
                    val = "2026-11-25"
                elif "datetime" in col_type or "timestamp" in col_type:
                    val = "2026-11-25 10:00:00"
                elif "time" in col_type:
                    val = "10:00:00"
                elif col_type.startswith("enum("):
                    allowed = [x.strip().strip("'\"") for x in col_type[5:-1].split(",")]
                    val = allowed[0] if allowed else ""
                else:
                    val = ""
                insert_cols.append(field)
                params.append(val)

        placeholders = ", ".join(["%s"] * len(insert_cols))
        cols_sql = ", ".join(insert_cols)

        cur.execute(f"INSERT INTO appointments ({cols_sql}) VALUES ({placeholders})", tuple(params))
        conn.commit()
        return cur.lastrowid, doc_name, mapped_status
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=f"DB insert failed: {str(e)}")
    finally:
        cur.close()
        conn.close()


@app.post("/api/appointments/book")
def book_appointment(req: AppointmentBookRequest):
    mode = str(req.payment_mode or "PAY_ON_DESK").strip().upper()
    desired_status = "PENDING" if mode == "PAY_ON_DESK" else "CONFIRMED"
    appt_id, doc_name, final_status = insert_appointment_record(
        req.model_dump(), mode, initial_status=desired_status
    )
    return {"appointment_id": appt_id, "doctor_name": doc_name, "status": final_status}


@app.get("/api/patient/{patient_id}/appointments")
def get_patient_appointments(patient_id: int):
    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT a.*, h.name AS hospital_name, d.*
            FROM appointments a
            LEFT JOIN hospitals h ON a.hospital_id = h.hospital_id
            LEFT JOIN doctors d ON a.doctor_id = d.doctor_id
            WHERE a.patient_id = %s
            ORDER BY a.appointment_id DESC
            """,
            (patient_id,),
        )
        appts = cur.fetchall()
        for a in appts:
            a.pop("password_hash", None)
            a["doctor_name"] = a.get("full_name") or a.get("doctor_name") or a.get("name") or "Specialist"
            a["specialty"] = a.get("specialty") or a.get("department") or "General Medicine"
            a["hospital_name"] = a.get("hospital_name") or "CareGrid Network Hospital"
            if not a.get("payment_mode"):
                a["payment_mode"] = "PAY_ON_DESK"
        serialize_rows(appts)
        return {"appointments": appts}
    finally:
        cur.close()
        conn.close()


@app.get("/api/emergency/search")
def search_emergency_resources(resource: str = Query("")):
    q = resource.strip()
    base_token = q.rstrip("sS").lower()

    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT * FROM resources ORDER BY hospital_id ASC, resource_id ASC")
        all_res_rows = cur.fetchall()
        hospital_inventory: dict[int, list] = {}
        for r in all_res_rows:
            r_name = str(r.get("resource_name") or "")
            if any(ex in r_name.lower() for ex in EXCLUDED_RESOURCES):
                continue
            hid = int(r.get("hospital_id") or 0)
            hospital_inventory.setdefault(hid, []).append({
                "resource_id": r.get("resource_id"),
                "resource_name": r_name,
                "available_quantity": int(r.get("available_quantity") or 0),
                "total_quantity": int(r.get("total_quantity") or 0),
                "price": float(r.get("price") or 1500.0),
            })

        sql = """
            SELECT r.*, h.name AS hospital_name, h.address, h.city,
                   h.phone, h.email, h.ambulance_phone,
                   h.established_year, h.specialties, h.description
            FROM resources r
            JOIN hospitals h ON r.hospital_id = h.hospital_id
            WHERE r.available_quantity > 0
        """
        params = []
        if base_token:
            sql += " AND LOWER(r.resource_name) LIKE %s"
            params.append(f"%{base_token}%")
        sql += " ORDER BY r.price ASC, h.hospital_id ASC"

        cur.execute(sql, tuple(params))
        raw_results = cur.fetchall()
        results = []
        for row in raw_results:
            r_name = str(row.get("resource_name") or "")
            if any(ex in r_name.lower() for ex in EXCLUDED_RESOURCES):
                continue
            row["price"] = float(row.get("price") or 1500.0)
            hid = int(row.get("hospital_id") or 0)
            row["all_resources"] = hospital_inventory.get(hid, [])
            results.append(row)

        serialize_rows(results)
        return {"hospitals": results}
    finally:
        cur.close()
        conn.close()


def resolve_resource_priority(resource_name: str, urgency_level: Optional[str]) -> tuple[int, str]:
    res_key = str(resource_name or "").strip().lower()
    default_prio, default_urg = RESOURCE_DEFAULT_PRIORITY.get(res_key, (2, "P2_URGENT"))
    raw_urg = str(urgency_level or "").strip().upper()
    if raw_urg == "AUTO" or not raw_urg:
        return default_prio, default_urg
    return URGENCY_PRIORITY_MAP.get(raw_urg, default_prio), raw_urg


def reserve_resource_in_db(b: dict, payment_mode: str, initial_status: str = "PENDING_APPROVAL") -> tuple[int, int, float]:
    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        qty = max(1, int(b.get("quantity") or 1))
        if b.get("resource_id"):
            cur.execute(
                "SELECT * FROM resources WHERE resource_id = %s AND hospital_id = %s",
                (b["resource_id"], b["hospital_id"]),
            )
        else:
            cur.execute(
                "SELECT * FROM resources WHERE hospital_id = %s AND resource_name = %s",
                (b["hospital_id"], b["resource_name"]),
            )
        res_row = cur.fetchone()
        if not res_row or int(res_row["available_quantity"] or 0) < qty:
            raise HTTPException(status_code=400, detail="Insufficient resource quantity available.")

        unit_price = float(res_row.get("price") or b.get("unit_price") or 1500.0)
        total_amount = unit_price * qty

        new_avail = int(res_row["available_quantity"]) - qty
        cur.execute(
            "UPDATE resources SET available_quantity = %s WHERE resource_id = %s",
            (new_avail, res_row["resource_id"]),
        )

        priority_num, urgency = resolve_resource_priority(b["resource_name"], b.get("urgency_level"))

        cur.execute("SHOW TABLES LIKE 'resource_bookings'")
        if cur.fetchone():
            cur.execute("SHOW COLUMNS FROM resource_bookings")
            existing_cols = {r["Field"] for r in cur.fetchall()}

            candidate = {
                "patient_id": b["patient_id"],
                "hospital_id": b["hospital_id"],
                "resource_id": res_row["resource_id"],
                "resource_name": b["resource_name"],
                "quantity": qty,
                "unit_price": unit_price,
                "total_amount": total_amount,
                "patient_name": b["patient_name"].strip(),
                "patient_contact": b["patient_contact"].strip(),
                "govt_id_no": b["govt_id_no"].strip(),
                "current_address": b["current_address"].strip(),
                "concern": b.get("concern", "Emergency resource admission").strip(),
                "urgency_level": urgency,
                "priority_level": priority_num,
                "payment_mode": payment_mode,
                "status": initial_status,
            }
            cols = [k for k in candidate if k in existing_cols]
            vals = [candidate[k] for k in cols]
            placeholders = ", ".join(["%s"] * len(cols))
            cur.execute(f"INSERT INTO resource_bookings ({', '.join(cols)}) VALUES ({placeholders})", tuple(vals))
            booking_id = cur.lastrowid
        else:
            booking_id = res_row["resource_id"]

        conn.commit()
        return booking_id, new_avail, total_amount
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=f"Resource booking failed: {str(e)}")
    finally:
        cur.close()
        conn.close()


@app.post("/api/emergency/book-resource")
def book_emergency_resource(req: ResourceBookRequest):
    booking_id, new_avail, total_amount = reserve_resource_in_db(
        req.model_dump(), req.payment_mode, initial_status="PENDING_APPROVAL"
    )
    return {
        "booking_id": booking_id,
        "available_quantity": new_avail,
        "total_amount": total_amount,
        "status": "PENDING_APPROVAL",
    }


@app.post("/api/emergency/qr-create")
def create_resource_qr(req: ResourceQrCreateRequest):
    session_id = uuid.uuid4().hex[:10]
    DEMO_RESOURCE_QR_SESSIONS[session_id] = {
        "status": "PENDING",
        "booking": req.booking.model_dump(),
        "booking_id": None,
    }
    base_url = get_public_or_lan_base_url()
    return {"session_id": session_id, "scan_url": f"{base_url}/res-pay/{session_id}"}


@app.get("/api/emergency/qr/{session_id}")
def get_resource_qr(session_id: str):
    item = DEMO_RESOURCE_QR_SESSIONS.get(session_id)
    if not item:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"status": item["status"], "booking_id": item["booking_id"]}


@app.post("/api/emergency/qr/{session_id}/action")
def resource_qr_action(session_id: str, req: QrActionRequest):
    item = DEMO_RESOURCE_QR_SESSIONS.get(session_id)
    if not item:
        raise HTTPException(status_code=404, detail="Session not found.")
    action = req.action.strip().upper()
    if action == "PAY":
        if not item["booking_id"]:
            bid, _, _ = reserve_resource_in_db(item["booking"], "ONLINE_PAID", initial_status="PENDING_APPROVAL")
            item["booking_id"] = bid
        item["status"] = "PAID"
        return {"status": "PAID", "booking_id": item["booking_id"]}
    if action == "PAY_LATER":
        if not item["booking_id"]:
            bid, _, _ = reserve_resource_in_db(item["booking"], "PAY_ON_DESK", initial_status="PENDING_APPROVAL")
            item["booking_id"] = bid
        item["status"] = "PAY_LATER"
        return {"status": "PAY_LATER", "booking_id": item["booking_id"]}
    raise HTTPException(status_code=400, detail="Invalid action.")


@app.get("/res-pay/{session_id}", response_class=HTMLResponse)
def resource_qr_page(session_id: str):
    item = DEMO_RESOURCE_QR_SESSIONS.get(session_id)
    if not item:
        return HTMLResponse("<h2>Invalid or expired QR</h2>", status_code=404)
    b = item["booking"]
    qty = max(1, int(b.get("quantity") or 1))
    unit_price = float(b.get("unit_price") or 1500.0)
    amount = int(round(float(b.get("total_amount") or (unit_price * qty))))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>CareGrid Resource Request — ₹{amount}</title>
  <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-slate-950 text-slate-100 min-h-screen flex items-center justify-center p-6 font-sans">
  <div class="max-w-sm w-full bg-slate-900 border border-slate-800 rounded-2xl p-6 text-center space-y-5 shadow-2xl">
    <span class="text-xs font-mono uppercase bg-emerald-500/15 text-emerald-400 border border-emerald-500/25 px-3 py-1 rounded-full">
      Emergency Resource Request
    </span>
    <div>
      <h1 class="text-2xl font-bold text-white">₹{amount} ({qty}x {b['resource_name']})</h1>
      <p class="text-xs text-slate-400 mt-1">Patient: <strong class="text-white">{b['patient_name']}</strong></p>
    </div>
    <div id="btnRow" class="flex gap-3">
      <button onclick="sendAction('PAY_LATER')" class="flex-1 py-3 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm font-semibold">
        Pay on Desk
      </button>
      <button onclick="sendAction('PAY')" class="flex-1 py-3 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-bold shadow-lg shadow-emerald-600/25">
        Pay & Request
      </button>
    </div>
    <div id="resultBox" class="hidden text-sm font-semibold p-3.5 rounded-xl"></div>
  </div>
  <script>
    async function sendAction(action) {{
      const res = await fetch('/api/emergency/qr/{session_id}/action', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ action }})
      }});
      const data = await res.json();
      const box = document.getElementById('resultBox');
      document.getElementById('btnRow').classList.add('hidden');
      box.classList.remove('hidden');
      if (res.ok) {{
        box.className = 'text-sm font-semibold p-3.5 rounded-xl bg-amber-500/15 text-amber-300 border border-amber-500/30';
        box.innerText = 'Emergency Request #' + data.booking_id + ' sent! Awaiting hospital staff confirmation.';
      }} else {{
        box.className = 'text-sm font-semibold p-3.5 rounded-xl bg-rose-500/15 text-rose-400 border border-rose-500/30';
        box.innerText = data.detail || 'Error completing request.';
      }}
    }}
  </script>
</body>
</html>"""


@app.post("/api/qr-payment/create")
def create_qr_payment_session(req: QrSessionCreateRequest):
    session_id = uuid.uuid4().hex[:10]
    payload = req.booking.model_dump()
    DEMO_QR_SESSIONS[session_id] = {
        "status": "PENDING",
        "booking": payload,
        "appointment_id": None,
    }
    base_url = get_public_or_lan_base_url()
    scan_url = f"{base_url}/qr-pay/{session_id}"
    return {"session_id": session_id, "scan_url": scan_url}


@app.get("/api/qr-payment/{session_id}")
def get_qr_payment_status(session_id: str):
    item = DEMO_QR_SESSIONS.get(session_id)
    if not item:
        raise HTTPException(status_code=404, detail="QR session not found.")
    return {
        "status": item["status"],
        "appointment_id": item["appointment_id"],
        "patient_name": item["booking"]["patient_name"],
    }


@app.post("/api/qr-payment/{session_id}/action")
def handle_qr_phone_action(session_id: str, req: QrActionRequest):
    item = DEMO_QR_SESSIONS.get(session_id)
    if not item:
        raise HTTPException(status_code=404, detail="QR session not found.")

    action = req.action.strip().upper()
    if action == "PAY_LATER":
        if item["status"] == "PAY_LATER" and item["appointment_id"]:
            return {"status": "PAY_LATER", "appointment_id": item["appointment_id"]}
        appt_id, _, _ = insert_appointment_record(
            item["booking"], "PAY_ON_DESK", initial_status="PENDING"
        )
        item["status"] = "PAY_LATER"
        item["appointment_id"] = appt_id
        return {"status": "PAY_LATER", "appointment_id": appt_id}

    if action == "PAY":
        if item["status"] == "PAID" and item["appointment_id"]:
            return {"status": "PAID", "appointment_id": item["appointment_id"]}
        appt_id, _, _ = insert_appointment_record(
            item["booking"], "ONLINE_PAID", initial_status="CONFIRMED"
        )
        item["status"] = "PAID"
        item["appointment_id"] = appt_id
        return {"status": "PAID", "appointment_id": appt_id}

    raise HTTPException(status_code=400, detail="Invalid action. Use PAY or PAY_LATER.")


@app.get("/qr-pay/{session_id}", response_class=HTMLResponse)
def qr_phone_checkout_page(session_id: str):
    item = DEMO_QR_SESSIONS.get(session_id)
    if not item:
        return HTMLResponse("<h2>Invalid or expired Demo QR</h2>", status_code=404)
    patient_name = item["booking"]["patient_name"]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>CareGrid Demo Pay — ₹500</title>
  <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-slate-950 text-slate-100 min-h-screen flex items-center justify-center p-6 font-sans">
  <div class="max-w-sm w-full bg-slate-900 border border-slate-800 rounded-2xl p-6 text-center space-y-5 shadow-2xl">
    <span class="text-xs font-mono uppercase bg-emerald-500/15 text-emerald-400 border border-emerald-500/25 px-3 py-1 rounded-full">
      Demo Checkout
    </span>
    <div>
      <h1 class="text-2xl font-bold text-white">₹500 Consultation</h1>
      <p class="text-xs text-slate-400 mt-1">Patient: <strong class="text-white">{patient_name}</strong></p>
    </div>
    <div id="btnRow" class="flex gap-3">
      <button onclick="sendAction('PAY_LATER')" class="flex-1 py-3 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm font-semibold">
        Pay Later
      </button>
      <button onclick="sendAction('PAY')" class="flex-1 py-3 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-bold shadow-lg shadow-emerald-600/25">
        Pay
      </button>
    </div>
    <div id="resultBox" class="hidden text-sm font-semibold p-3.5 rounded-xl"></div>
  </div>
  <script>
    async function sendAction(action) {{
      const res = await fetch('/api/qr-payment/{session_id}/action', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ action }})
      }});
      const data = await res.json();
      const box = document.getElementById('resultBox');
      document.getElementById('btnRow').classList.add('hidden');
      box.classList.remove('hidden');
      if (action === 'PAY' && res.ok) {{
        box.className = 'text-sm font-semibold p-3.5 rounded-xl bg-emerald-500/15 text-emerald-400 border border-emerald-500/30';
        box.innerText = 'Payment Done! Appointment #' + data.appointment_id + ' confirmed.';
      }} else if (res.ok) {{
        box.className = 'text-sm font-semibold p-3.5 rounded-xl bg-amber-500/15 text-amber-300 border border-amber-500/30';
        box.innerText = 'Appointment #' + data.appointment_id + ' reserved (Pay on Desk).';
      }} else {{
        box.className = 'text-sm font-semibold p-3.5 rounded-xl bg-rose-500/15 text-rose-400 border border-rose-500/30';
        box.innerText = data.detail || 'Error completing request.';
      }}
    }}
  </script>
</body>
</html>"""


@app.get("/api/staff/{hospital_id}/dashboard")
def get_staff_dashboard(hospital_id: int):
    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            "SELECT * FROM resources WHERE hospital_id = %s ORDER BY resource_id ASC",
            (hospital_id,),
        )
        raw_resources = cur.fetchall()
        resources = []
        for idx, r in enumerate(raw_resources, start=1):
            r_name = str(r.get("resource_name") or "Resource")
            if any(ex in r_name.lower() for ex in EXCLUDED_RESOURCES):
                continue
            avail_val = int(r.get("available_quantity") if r.get("available_quantity") is not None else 0)
            tot_val = int(r.get("total_quantity") if r.get("total_quantity") is not None else avail_val)
            resources.append({
                "resource_id": r.get("resource_id") or idx,
                "hospital_id": r.get("hospital_id") or hospital_id,
                "resource_name": r_name,
                "available_quantity": avail_val,
                "total_quantity": tot_val,
            })

        cur.execute(
            """
            SELECT a.*, d.full_name AS doc_full_name, d.specialty,
                   p.full_name AS registered_patient_name, p.phone AS registered_phone
            FROM appointments a
            LEFT JOIN doctors d ON a.doctor_id = d.doctor_id
            LEFT JOIN patients p ON a.patient_id = p.patient_id
            WHERE a.hospital_id = %s
            ORDER BY a.appointment_id ASC
            """,
            (hospital_id,),
        )
        appointments = cur.fetchall()
        for a in appointments:
            a["patient_name"] = a.get("patient_name") or a.get("registered_patient_name") or f"Patient #{a.get('patient_id')}"
            a["doctor_name"] = a.get("doc_full_name") or a.get("doctor_name") or "Assigned Doctor"
            a["patient_phone"] = a.get("patient_contact") or a.get("registered_phone") or "N/A"
            req_type = str(a.get("request_type") or "APPOINTMENT").upper()
            if a.get("priority_level") is None:
                a["priority_level"] = 1 if req_type in ("EMERGENCY", "AMBULANCE") else 2
            a["request_type"] = req_type
            if not a.get("payment_mode"):
                a["payment_mode"] = "PAY_ON_DESK"

        appointments.sort(key=lambda x: (int(x["priority_level"]), int(x.get("appointment_id") or 0)))
        serialize_rows(appointments)

        resource_requests = []
        cur.execute("SHOW TABLES LIKE 'resource_bookings'")
        if cur.fetchone():
            cur.execute(
                """
                SELECT rb.*, r.price AS resource_unit_price
                FROM resource_bookings rb
                LEFT JOIN resources r ON rb.resource_id = r.resource_id
                WHERE rb.hospital_id = %s
                ORDER BY rb.booking_id ASC
                """,
                (hospital_id,),
            )
            resource_requests = cur.fetchall()
            for rb in resource_requests:
                default_prio, default_urg = resolve_resource_priority(rb.get("resource_name"), rb.get("urgency_level"))
                rb["priority_level"] = int(rb.get("priority_level") or default_prio)
                rb["urgency_level"] = rb.get("urgency_level") or default_urg
                unit_p = float(rb.get("unit_price") or rb.get("resource_unit_price") or 1500.0)
                qty = int(rb.get("quantity") or 1)
                rb["total_amount"] = float(rb.get("total_amount") or (unit_p * qty))
            resource_requests.sort(key=lambda x: (int(x["priority_level"]), int(x.get("booking_id") or 0)))
            serialize_rows(resource_requests)

        return {
            "resources": resources,
            "appointments": appointments,
            "resource_requests": resource_requests,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Dashboard query error: {str(e)}")
    finally:
        cur.close()
        conn.close()


@app.post("/api/staff/resource-bookings/{booking_id}/status")
def staff_update_resource_booking_status(booking_id: int, req: StatusUpdateRequest):
    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        new_status = req.status.strip().upper()
        cur.execute("SELECT * FROM resource_bookings WHERE booking_id = %s", (booking_id,))
        rb = cur.fetchone()
        if not rb:
            raise HTTPException(status_code=404, detail="Resource booking not found.")

        old_status = str(rb.get("status") or "").upper()
        if new_status == "REJECTED" and old_status != "REJECTED":
            cur.execute(
                "UPDATE resources SET available_quantity = LEAST(total_quantity, available_quantity + %s) WHERE resource_id = %s",
                (int(rb.get("quantity") or 1), rb["resource_id"]),
            )

        cur.execute(
            "UPDATE resource_bookings SET status = %s WHERE booking_id = %s",
            (new_status, booking_id),
        )
        conn.commit()
        return {"message": f"Resource booking #{booking_id} updated to {new_status}.", "status": new_status}
    except HTTPException:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cur.close()
        conn.close()


@app.post("/api/staff/resources/update")
def update_hospital_resource(req: ResourceUpdateRequest):
    if req.available_quantity < 0:
        raise HTTPException(status_code=400, detail="Available quantity cannot be negative.")

    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            "SELECT resource_id, total_quantity FROM resources WHERE hospital_id = %s AND resource_name = %s",
            (req.hospital_id, req.resource_name.strip()),
        )
        existing = cur.fetchone()

        if existing:
            new_total = (
                req.total_quantity
                if req.total_quantity is not None
                else max(int(existing["total_quantity"] or 0), req.available_quantity)
            )
            cur.execute(
                "UPDATE resources SET available_quantity = %s, total_quantity = %s WHERE resource_id = %s",
                (req.available_quantity, new_total, existing["resource_id"]),
            )
        else:
            new_total = req.total_quantity if req.total_quantity is not None else req.available_quantity
            cur.execute(
                "INSERT INTO resources (hospital_id, resource_name, available_quantity, total_quantity) VALUES (%s, %s, %s, %s)",
                (req.hospital_id, req.resource_name.strip(), req.available_quantity, new_total),
            )

        conn.commit()
        return {"message": f"{req.resource_name} updated."}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cur.close()
        conn.close()


@app.post("/api/staff/appointments/{appointment_id}/status")
def staff_update_appointment_status(appointment_id: int, req: StatusUpdateRequest):
    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        new_status = req.status.strip().upper()
        cur.execute("SHOW COLUMNS FROM appointments LIKE 'status'")
        col = cur.fetchone()
        if col and str(col.get("Type") or "").lower().startswith("enum("):
            allowed = [x.strip().strip("'\"") for x in str(col["Type"])[5:-1].split(",")]
            if new_status not in allowed and allowed:
                new_status = allowed[0]

        if new_status == "CONFIRMED":
            cur.execute("SHOW COLUMNS FROM appointments LIKE 'payment_mode'")
            pcol = cur.fetchone()
            if pcol:
                cur.execute(
                    "UPDATE appointments SET status = %s, payment_mode = 'ONLINE_PAID' WHERE appointment_id = %s AND payment_mode = 'PAY_ON_DESK'",
                    (new_status, appointment_id),
                )

        cur.execute(
            "UPDATE appointments SET status = %s WHERE appointment_id = %s",
            (new_status, appointment_id),
        )
        conn.commit()
        return {"message": "Status updated.", "status": new_status}
    finally:
        cur.close()
        conn.close()


@app.get("/api/doctor/{doctor_id}/appointments")
def get_doctor_appointments(doctor_id: int):
    conn = connect_db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT a.*, p.full_name AS registered_patient_name, p.gender, p.phone AS registered_phone
            FROM appointments a
            LEFT JOIN patients p ON a.patient_id = p.patient_id
            WHERE a.doctor_id = %s
            ORDER BY a.appointment_id ASC
            """,
            (doctor_id,),
        )
        appts = cur.fetchall()
        for a in appts:
            a["patient_name"] = a.get("patient_name") or a.get("registered_patient_name") or f"Patient #{a.get('patient_id')}"
            a["patient_phone"] = a.get("patient_contact") or a.get("registered_phone") or "N/A"
            req_type = str(a.get("request_type") or "APPOINTMENT").upper()
            if a.get("priority_level") is None:
                a["priority_level"] = 1 if req_type in ("EMERGENCY", "AMBULANCE") else 2
        appts.sort(key=lambda x: (int(x["priority_level"]), int(x.get("appointment_id") or 0)))
        serialize_rows(appts)
        return {"appointments": appts}
    finally:
        cur.close()
        conn.close()


@app.post("/api/doctor/appointments/{appointment_id}/manage")
def doctor_manage_appointment(appointment_id: int, req: DoctorManageRequest):
    conn = connect_db()
    cur = conn.cursor()
    try:
        cur.execute(
            "UPDATE appointments SET status = %s, scheduled_time = %s WHERE appointment_id = %s",
            (req.status.strip().upper(), req.scheduled_time, appointment_id),
        )
        conn.commit()
        return {"message": "Appointment updated."}
    finally:
        cur.close()
        conn.close()


app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")