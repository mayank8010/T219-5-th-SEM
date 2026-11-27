import difflib
import numpy as np
from sentence_transformers import SentenceTransformer


MODEL_NAME = "sentence-transformers/all-mpnet-base-v2"
model = SentenceTransformer(MODEL_NAME)

DEPARTMENT_KNOWLEDGE = {
    "Cardiology": [
        "chest pain", "chest tightness", "heart palpitations", "irregular heartbeat",
        "shortness of breath when walking", "high blood pressure", "hypertension",
        "heart attack risk", "angioplasty", "ecg checkup", "cholesterol and heart health"
    ],
    "Neurology": [
        "severe headache", "chronic migraine", "dizziness and vertigo", "numbness in hands or feet",
        "seizures", "epilepsy", "nerve pain", "memory loss", "stroke recovery",
        "brain tumor", "slip disc nerve compression", "tremors"
    ],
    "Orthopedics": [
        "knee pain", "joint pain", "lower back pain", "bone fracture", "broken bone",
        "ankle sprain", "shoulder stiffness", "arthritis", "ligament tear",
        "sports injury", "neck and spine stiffness", "joint replacement"
    ],
    "Oncology": [
        "tumor", "cancer screening", "abnormal lump", "biopsy report",
        "chemotherapy consultation", "breast lump", "malignancy", "oncology checkup"
    ],
    "Gastroenterology": [
        "stomach pain", "severe acidity", "acid reflux", "heartburn", "liver problem",
        "fatty liver", "jaundice", "constipation", "stomach ulcer", "bloating and gas",
        "gallbladder stone", "hepatitis", "digestive disorder"
    ],
    "Urology": [
        "kidney stone", "painful urination", "burning while peeing", "bladder infection",
        "prostate enlargement", "blood in urine", "urinary tract infection", "frequent urination"
    ],
    "Nephrology": [
        "chronic kidney disease", "dialysis", "kidney failure", "high creatinine level",
        "swelling in feet and ankles from kidney", "renal transplant evaluation"
    ],
    "Pulmonology": [
        "asthma attack", "chronic cough", "difficulty breathing", "wheezing",
        "lung infection", "bronchitis", "pneumonia", "tuberculosis", "sleep apnea", "copd"
    ],
    "Endocrinology": [
        "diabetes", "high blood sugar", "thyroid imbalance", "hypothyroidism",
        "hormonal disorder", "pcos hormonal", "unexplained weight gain or loss", "insulin check"
    ],
    "Gynecology": [
        "pregnancy checkup", "irregular periods", "pelvic pain", "missed period",
        "antenatal care", "menstrual cramps", "pcod", "infertility consultation", "women health"
    ],
    "Pediatrics": [
        "child fever", "baby vaccination", "newborn checkup", "infant rash",
        "child cough and cold", "toddler stomach pain", "child growth and nutrition"
    ],
    "ENT": [
        "ear pain", "hearing loss", "blocked ear", "sinusitis", "sinus headache",
        "sore throat", "tonsillitis", "blocked nose", "nasal allergy", "ringing in ears"
    ],
    "Ophthalmology": [
        "blurry vision", "eye pain", "cataract", "red watery eyes",
        "eye checkup", "glaucoma", "weak eyesight", "retina check", "itching in eyes"
    ],
    "Dermatology": [
        "skin rash", "acne and pimples", "eczema", "psoriasis", "allergic skin reaction",
        "severe skin itching", "hair fall and dandruff", "fungal skin infection", "pigmentation"
    ],
    "Psychiatry": [
        "anxiety and panic attacks", "depression", "severe stress", "insomnia trouble sleeping",
        "mood swings", "mental health therapy", "overthinking and burnout"
    ],
    "Dentistry": [
        "toothache", "dental cavity", "root canal", "bleeding gums",
        "wisdom tooth pain", "teeth cleaning", "broken tooth", "jaw pain"
    ],
    "General Surgery": [
        "hernia", "appendix pain", "appendicitis", "laparoscopic surgery",
        "gallbladder removal", "lump removal surgery", "piles and fissure surgery"
    ],
    "Emergency Medicine": [
        "road accident trauma", "severe bleeding", "unconscious patient",
        "critical emergency", "acute poisoning", "severe burn injury"
    ],
    "General Medicine": [
        "high fever", "viral infection", "body ache and weakness", "cold and flu",
        "typhoid", "dengue fever", "general health checkup", "fatigue"
    ]
}

DEPARTMENT_VECTORS = {
    dept: model.encode(phrases, normalize_embeddings=True)
    for dept, phrases in DEPARTMENT_KNOWLEDGE.items()
}

ALL_DEPARTMENTS = list(DEPARTMENT_KNOWLEDGE.keys())


def fuzzy_department_match(text: str):
    words = text.lower().split()
    for dept in ALL_DEPARTMENTS:
        if dept.lower() in text.lower():
            return dept, 1.0
        for w in words:
            if len(w) >= 5 and difflib.SequenceMatcher(None, w, dept.lower()).ratio() >= 0.82:
                return dept, 0.95
    return None, 0.0


def classify_department(concern: str):
    text = concern.strip()
    if not text:
        return "General Medicine", 0.5, None

    fuzzy_dept, fuzzy_score = fuzzy_department_match(text)
    if fuzzy_dept:
        return fuzzy_dept, fuzzy_score, None

    query_vec = model.encode(text, normalize_embeddings=True)

    scored_depts = []
    for dept, phrase_matrix in DEPARTMENT_VECTORS.items():
        similarities = np.dot(phrase_matrix, query_vec)
        top_k = np.sort(similarities)[-2:]
        combined_score = float(0.75 * top_k[-1] + 0.25 * top_k[0])
        scored_depts.append((dept, combined_score))

    scored_depts.sort(key=lambda x: x[1], reverse=True)
    best_dept, best_score = scored_depts[0]
    second_dept, second_score = scored_depts[1]

    if best_score < 0.30:
        return "General Medicine", round(best_score, 2), None

    secondary = second_dept if (best_score - second_score) <= 0.06 and second_score >= 0.42 else None
    return best_dept, round(best_score, 2), secondary


def rank_doctors_by_query(concern: str, doctors: list) -> list:
    if len(doctors) <= 1 or not concern.strip():
        return doctors

    query_vec = model.encode(concern.strip(), normalize_embeddings=True)
    bios = [f"{d['specialty']} {d.get('specialty_about', '')}" for d in doctors]
    bio_vecs = model.encode(bios, normalize_embeddings=True)
    scores = np.dot(bio_vecs, query_vec)

    for doc, sc in zip(doctors, scores):
        doc["relevance_score"] = round(float(sc), 2)

    return sorted(doctors, key=lambda d: (d["relevance_score"], d.get("total_exp_years", 0)), reverse=True)