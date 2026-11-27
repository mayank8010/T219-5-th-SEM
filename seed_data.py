"""Insert complete hospital, doctor, staff, and resource data into CareGrid."""

import hashlib
import os
from getpass import getpass
import mysql.connector


HOSPITALS = [
    (
        "Graphic Era Hospital",
        "Dehradun",
        "16th Milestone, Chakrata Road, Dehradun, Uttarakhand",
        "0135-2642727",
        "+91-98370-10001",
        "desk@graphicerahospital.in",
        2019,
        "Cardiology, Neurology, Orthopedics, Oncology, Gastroenterology, Urology, General Medicine, Surgeries",
        "Super-specialty teaching hospital offering broad multi-specialty medical and surgical care."
    ),
    (
        "Indresh Hospital",
        "Dehradun",
        "Patel Nagar, Dehradun, Uttarakhand",
        "0135-2522100",
        "+91-98370-10002",
        "desk@indreshhospital.in",
        2002,
        "Urology, ENT, Orthopedics, Cardiology, Gastroenterology, General & Laparoscopic Surgery, Oncology, Gynecology, Critical Care",
        "Broad multi-specialty teaching hospital with advanced critical care and surgical wings."
    ),
    (
        "Max Hospital",
        "Dehradun",
        "Mussoorie Diversion Road, Malsi, Dehradun, Uttarakhand",
        "0135-7193000",
        "+91-98370-10003",
        "desk@maxdehradun.in",
        2012,
        "Cardiac Sciences, Neurosciences, Orthopedics, Urology, Nephrology, Pulmonology, Internal Medicine, Obstetrics & Gynecology, Robotic Surgery",
        "Tertiary super-specialty hospital equipped with robotic and minimal access surgery."
    ),
    (
        "Galaxy Hospital",
        "Dehradun",
        "Rajpur Road, Near Jakhan, Dehradun, Uttarakhand",
        "0135-2734500",
        "+91-98370-10004",
        "desk@galaxyhospital.in",
        2014,
        "Orthopedics, General Medicine, Kidney Stone & Bladder Treatment",
        "Specialized orthopedic, internal medicine, and urological stone care center."
    ),
    (
        "Welmed Hospital",
        "Dehradun",
        "Turner Road, Clement Town, Dehradun, Uttarakhand",
        "0135-2640800",
        "+91-98370-10005",
        "desk@welmedhospital.in",
        2016,
        "Urology, Nephrology & Chronic Kidney Disease Care, Obstetrics & Gynecology",
        "Dedicated renal sciences, dialysis, and maternal healthcare hospital."
    ),
    (
        "Vibhuti Hospital",
        "Dehradun",
        "Haridwar Bypass Road, Dehradun, Uttarakhand",
        "0135-2661200",
        "+91-98370-10006",
        "desk@vibhutihospital.in",
        2015,
        "Trauma & Emergency Care, Neuro & Spine Surgery, Orthopedics & Joint Replacement, Gastroenterology & GI Surgery, Uro Surgery, Pediatrics & NICU, Internal Medicine",
        "24x7 trauma, neuro-spine, joint replacement, and neonatal intensive care hospital."
    ),
    (
        "Midlife Super Speciality Hospital",
        "Dehradun",
        "GMS Road, Ballupur Chowk, Dehradun, Uttarakhand",
        "0135-2765400",
        "+91-98370-10007",
        "desk@midlifehospital.in",
        2017,
        "Urology, Laparoscopy, Dialysis, Cardiac & Super-Specialty Services",
        "Modern super-specialty hospital focused on minimal access surgery, dialysis, and cardiac care."
    ),
    (
        "Synergy Hospital",
        "Dehradun",
        "Canal Road, Ballupur, Dehradun, Uttarakhand",
        "0135-2532500",
        "+91-98370-10008",
        "desk@synergyhospital.in",
        2013,
        "Neuro Care, Cardiac Care, Critical Care",
        "Dedicated neurosciences, interventional cardiology, and intensive care institute."
    ),
    (
        "Subharti Medical Centre",
        "Dehradun",
        "Subhartipuram, Kotda Santaur, Nanda Ki Chowki, Dehradun, Uttarakhand",
        "0135-2770011",
        "+91-98370-10009",
        "desk@subhartimedical.in",
        2011,
        "General Medicine, General Surgery, Pediatrics, ENT, Ophthalmology, Dermatology, Obstetrics & Gynecology",
        "Super-specialty teaching hospital offering broad multi-specialty medical and surgical care."
    ),
    (
        "Hill Side Hospital",
        "Dehradun",
        "124 Mussoorie Road, Rajpur, Dehradun, Uttarakhand",
        "0135-2731100",
        "+91-98370-10010",
        "desk@hillsidehospital.in",
        2015,
        "Orthopedics, Dermatology, General Medicine, Pediatrics, Psychiatry",
        "Broad multi-specialty care, trauma, and specialized medical and surgical departments."
    ),
    (
        "Himalayan Valley Hospital",
        "Dehradun",
        "Jolly Grant, Airport Road, Dehradun, Uttarakhand",
        "0135-2471100",
        "+91-98370-10011",
        "desk@himalayanvalley.in",
        2007,
        "Pulmonology, Endocrinology, Nephrology, Ophthalmology, ENT, General Medicine",
        "Regional multi-specialty institute with advanced respiratory, endocrine, and eye care."
    ),
    (
        "Shri Rama Hospital",
        "Dehradun",
        "Sahastradhara Road, Kulhan, Dehradun, Uttarakhand",
        "0135-2604422",
        "+91-98370-10012",
        "desk@shriramahospital.in",
        2018,
        "Pediatrics & Neonatology, Obstetrics & Gynecology, Dentistry, General Medicine",
        "Family healthcare center specializing in mother-child care, neonatology, and dental sciences."
    ),
    (
        "Central CareGrid Hospital",
        "Dehradun",
        "12 EC Road, Near Clock Tower, Dehradun, Uttarakhand",
        "0135-2749001",
        "+91-98370-10013",
        "desk@centralcaregrid.in",
        2010,
        "Interventional Cardiology, Neuro & Spine Surgery, Gastroenterology & Surgical Gastro, Urology, Orthopedics, Pulmonology, Oncology, Gynecology",
        "Flagship network hub offering comprehensive super-specialty medical and surgical care."
    )
]


# 104 Doctors distributed evenly: exactly 8 doctors per hospital (Indices 0 to 12)
DOCTORS = [
    # --- Hospital 0: Graphic Era Hospital (8 Doctors) ---
    (0, "Dr. Akhilesh Pandey", "Cardiology", "Director – Cardiac Sciences & Senior Consultant (CTVS) specializing in complex cardiac surgeries.", "Monday, Wednesday, Friday", 7, 22, "doc_ge_01"),
    (0, "Dr. Partha Pratim Bishnu", "Neurology", "Director (Neurosciences / Neurosurgery) treating brain tumors, spine trauma, and neuro disorders.", "Tuesday, Thursday, Saturday", 7, 28, "doc_ge_02"),
    (0, "Dr. Rahul Agarwal", "Orthopedics", "Senior Consultant & HOD (Orthopedics) for joint replacements, trauma, and spine care.", "Monday, Tuesday, Thursday, Friday", 6, 18, "doc_ge_03"),
    (0, "Dr. Navneet Jain", "Oncology", "Senior Consultant (Surgical Oncology) focusing on tumor resection and comprehensive cancer care.", "Wednesday, Friday, Saturday", 6, 19, "doc_ge_04"),
    (0, "Dr. Sachin Dev Munjal", "Gastroenterology", "Senior Consultant & Head (Gastroenterology & Hepatology) treating liver and digestive disorders.", "Monday, Wednesday, Thursday", 5, 15, "doc_ge_05"),
    (0, "Dr. Vimal Kumar Dixit", "Urology", "Senior Consultant (Urology) specializing in endoscopic stone removal and prostate care.", "Tuesday, Friday, Saturday", 7, 20, "doc_ge_06"),
    (0, "Dr. Guru Datt Sharma", "General Medicine", "Senior Consultant & HOD (General Medicine) with 40+ years in internal medicine diagnostics.", "Monday, Tuesday, Wednesday, Thursday, Friday", 7, 40, "doc_ge_07"),
    (0, "Dr. Manjush Kumar Srivastava", "General Surgery", "Senior Consultant & HOD (General Surgery) performing complex abdominal and trauma surgeries.", "Monday, Thursday, Saturday", 6, 26, "doc_ge_08"),

    # --- Hospital 1: Indresh Hospital (8 Doctors) ---
    (1, "Dr. Akshaya Upadhyay", "Urology", "Consultant (Urology) managing kidney stones, urinary tract conditions, and uro-oncology.", "Monday, Wednesday, Friday", 5, 9, "doc_ind_01"),
    (1, "Dr. K.V.K. Sudhakar", "ENT", "HOD & Senior Consultant (ENT) treating sinus, ear microsurgery, and head-neck disorders.", "Monday, Tuesday, Thursday, Saturday", 10, 25, "doc_ind_02"),
    (1, "Dr. Elvis Benjamin", "Orthopedics", "Senior Consultant (Orthopedics) specializing in arthroscopy, fracture fixation, and sports medicine.", "Tuesday, Wednesday, Friday", 8, 16, "doc_ind_03"),
    (1, "Dr. Raj Pratap Singh", "Cardiology", "Senior Consultant & Head (Cardiology) for angioplasty, echocardiography, and heart failure.", "Monday, Thursday, Saturday", 9, 18, "doc_ind_04"),
    (1, "Dr. Marrapu Sudheer", "Gastroenterology", "Associate Consultant (Gastroenterology) handling endoscopy, acidity, and liver conditions.", "Tuesday, Thursday, Friday", 4, 7, "doc_ind_05"),
    (1, "Dr. Col (Dr.) Rajiv Garg", "General Surgery", "Senior Consultant (General & Laparoscopic Surgery) specializing in minimally invasive procedures.", "Monday, Wednesday, Saturday", 11, 28, "doc_ind_06"),
    (1, "Dr. Akash Narain Gaind", "Oncology", "Senior Consultant (Surgical Oncology) managing breast, head-neck, and GI malignancies.", "Wednesday, Friday", 7, 16, "doc_ind_07"),
    (1, "Dr. Shweta Nimonkar", "Gynecology", "Senior Consultant & HOD (Obstetrics & Gynecology) for high-risk pregnancy and women's health.", "Monday, Tuesday, Thursday, Friday", 9, 20, "doc_ind_08"),

    # --- Hospital 2: Max Hospital (8 Doctors) ---
    (2, "Dr. Himanshu Rana", "Cardiology", "Consultant (Cardiology) specializing in interventional cardiac care and preventive cardiology.", "Monday, Wednesday, Friday, Saturday", 6, 10, "doc_max_01"),
    (2, "Dr. Ankur Kapoor", "Neurology", "Senior Consultant (Neurosurgery) focusing on minimally invasive brain and spine surgery.", "Tuesday, Thursday, Saturday", 8, 15, "doc_max_02"),
    (2, "Dr. Sushant Verma", "Orthopedics", "Senior Consultant (Orthopedics) specializing in robotic knee replacement and complex trauma.", "Monday, Wednesday, Friday", 7, 15, "doc_max_03"),
    (2, "Dr. Arun Joshi", "Nephrology", "Consultant (Nephrology) managing chronic kidney disease, dialysis, and renal transplants.", "Tuesday, Thursday, Friday", 6, 11, "doc_max_04"),
    (2, "Dr. Puneet Tyagi", "Pulmonology", "Medical Director & Senior Consultant (Respiratory Medicine) for asthma, COPD, and sleep disorders.", "Monday, Tuesday, Thursday, Saturday", 10, 25, "doc_max_05"),
    (2, "Dr. Nitin Kumar Bansal", "General Medicine", "Senior Consultant (Internal Medicine) managing complex multi-system adult illnesses.", "Monday, Wednesday, Friday", 12, 34, "doc_max_06"),
    (2, "Dr. Priyanka Chaudhri", "Gynecology", "Senior Consultant (Obstetrics & Gynecology) specializing in laparoscopic gynecological surgery.", "Tuesday, Thursday, Saturday", 8, 18, "doc_max_07"),
    (2, "Dr. Dayashankar Rajagopalan", "General Surgery", "Consultant (GI, Minimal Access & Bariatric Surgery) for robotic and laparoscopic surgeries.", "Monday, Friday, Saturday", 6, 12, "doc_max_08"),

    # --- Hospital 3: Galaxy Hospital (8 Doctors) ---
    (3, "Dr. Akshat Mittal", "Orthopedics", "Senior Consultant (Orthopedics) treating bone fractures, back pain, and sports injuries.", "Monday, Wednesday, Friday, Saturday", 7, 14, "doc_gal_01"),
    (3, "Dr. Archit Agarwal", "Orthopedics", "Senior Consultant (Orthopedics) specializing in joint reconstruction and arthritis care.", "Tuesday, Thursday, Saturday", 6, 13, "doc_gal_02"),
    (3, "Dr. Narayan Jeet Singh", "General Medicine", "Professor (General Medicine) offering primary care, fever management, and chronic disease control.", "Monday, Tuesday, Thursday, Friday", 9, 25, "doc_gal_03"),
    (3, "Dr. Nidhi Uniyal", "General Medicine", "Senior Consultant (General Medicine) focusing on metabolic disorders, thyroid, and hypertension.", "Wednesday, Friday, Saturday", 8, 20, "doc_gal_04"),
    (3, "Dr. Vikas Avasthi", "General Medicine", "Senior Consultant (General Medicine) treating infectious diseases and respiratory illnesses.", "Monday, Thursday, Saturday", 7, 18, "doc_gal_05"),
    (3, "Dr. Ankur Laskar", "Urology", "Associate Consultant (Nephrology & Stone Care) treating kidney stones and bladder infections.", "Tuesday, Friday", 4, 7, "doc_gal_06"),
    (3, "Dr. Pooja Barak", "Urology", "Assistant Professor (Renal & Bladder Care) focusing on urinary tract and kidney health.", "Monday, Wednesday, Thursday", 3, 5, "doc_gal_07"),
    (3, "Dr. Deepak Kunwar", "General Medicine", "Consultant (General Medicine) providing outpatient consultations and preventive health checkups.", "Tuesday, Thursday, Saturday", 5, 10, "doc_gal_08"),

    # --- Hospital 4: Welmed Hospital (8 Doctors) ---
    (4, "Dr. Annet Thatal", "Gynecology", "Senior Consultant (Obstetrics & Gynecology) for maternity care, infertility, and gynecology.", "Monday, Wednesday, Friday", 7, 16, "doc_wel_01"),
    (4, "Dr. Swati Agrawal", "Gynecology", "Consultant (Obstetrics & Gynecology) specializing in antenatal care and painless delivery.", "Tuesday, Thursday, Saturday", 5, 11, "doc_wel_02"),
    (4, "Dr. Neha Kachroo", "Gynecology", "Consultant (Obstetrics & Gynecology) managing PCOD, menstrual disorders, and women's wellness.", "Monday, Thursday, Friday", 5, 10, "doc_wel_03"),
    (4, "Dr. Ankita Bais", "Gynecology", "Consultant (Obstetrics & Gynecology) providing obstetric ultrasounds and maternal care.", "Wednesday, Friday, Saturday", 4, 8, "doc_wel_04"),
    (4, "Dr. Sanjay Kumar Varun", "General Medicine", "Consultant (Internal & Renal Medicine) managing hypertension, diabetes, and kidney protection.", "Monday, Tuesday, Thursday", 6, 14, "doc_wel_05"),
    (4, "Dr. Aashima Walia", "General Medicine", "Associate Consultant (General Medicine) for routine checkups and chronic illness management.", "Wednesday, Friday, Saturday", 4, 8, "doc_wel_06"),
    (4, "Dr. Neha Mahajan", "General Surgery", "Senior Consultant (General & Uro-Laparoscopic Surgery) for minimally invasive procedures.", "Tuesday, Thursday", 6, 15, "doc_wel_07"),
    (4, "Dr. Girish Gupta", "Pediatrics", "Professor Emeritus & Director (Neonatology) overseeing newborn and maternal-infant care.", "Monday, Wednesday, Saturday", 8, 47, "doc_wel_08"),

    # --- Hospital 5: Vibhuti Hospital (8 Doctors) ---
    (5, "Dr. Yogesh Narwat", "Emergency Medicine", "Professor & HOD (Emergency Medicine) leading 24x7 trauma and acute critical resuscitation.", "Monday, Tuesday, Thursday, Saturday", 7, 18, "doc_vib_01"),
    (5, "Dr. Payoz Pandey", "Neurology", "Consultant (Neurosurgery & Spine) treating head injuries, slip disc, and spinal trauma.", "Monday, Wednesday, Friday", 4, 8, "doc_vib_02"),
    (5, "Dr. Vishal Gupta", "Orthopedics", "Senior Consultant (Orthopedics & Joint Replacement) for fracture surgery and joint care.", "Tuesday, Thursday, Saturday", 6, 14, "doc_vib_03"),
    (5, "Dr. Sachin Arora", "Gastroenterology", "Consultant (Surgical Gastroenterology) specializing in GI trauma and laparoscopic surgery.", "Monday, Wednesday, Friday", 5, 11, "doc_vib_04"),
    (5, "Dr. Kuldeep Singh Yadav", "General Surgery", "Senior Consultant (General & Uro Surgery) performing emergency and elective surgeries.", "Tuesday, Thursday, Saturday", 6, 14, "doc_vib_05"),
    (5, "Dr. Syed Moiz Ahmed", "Pediatrics", "Consultant (Neonatology & Pediatrics) managing NICU emergencies and child healthcare.", "Monday, Wednesday, Friday, Saturday", 5, 10, "doc_vib_06"),
    (5, "Dr. Pradeep Tomar", "General Medicine", "Associate Consultant (Internal Medicine) handling acute infections and inpatient care.", "Tuesday, Thursday, Friday", 4, 9, "doc_vib_07"),
    (5, "Dr. Shreya Tomar", "General Surgery", "Consultant (Pediatric Surgery) specializing in congenital and pediatric surgical care.", "Monday, Thursday", 4, 9, "doc_vib_08"),

    # --- Hospital 6: Midlife Super Speciality Hospital (8 Doctors) ---
    (6, "Dr. Ashish Kumar Singh", "Cardiology", "Associate Consultant (Cardiology) for ECG, stress testing, and cardiac consultations.", "Monday, Wednesday, Friday", 3, 6, "doc_mid_01"),
    (6, "Dr. Amit Singh", "Gastroenterology", "Consultant (Surgical Gastroenterology & Laparoscopy) for gallbladder, hernia, and GI surgery.", "Tuesday, Thursday, Saturday", 5, 10, "doc_mid_02"),
    (6, "Dr. Ankit Jain", "General Surgery", "Associate Professor (Laparoscopic Surgery) focusing on minimal access surgical care.", "Monday, Wednesday, Friday", 4, 9, "doc_mid_03"),
    (6, "Dr. Aman Kamra", "General Surgery", "Consultant (General & Laparoscopic Surgery) treating abdominal and soft-tissue conditions.", "Tuesday, Thursday, Saturday", 4, 8, "doc_mid_04"),
    (6, "Dr. Jasmin Kaur", "General Medicine", "Associate Consultant (General Medicine) managing diabetes, fever, and renal-dialysis patients.", "Monday, Tuesday, Thursday, Friday", 4, 7, "doc_mid_05"),
    (6, "Dr. Sachin Panwar", "General Medicine", "Assistant Professor (General Medicine) providing adult outpatient medical consultations.", "Wednesday, Friday, Saturday", 3, 6, "doc_mid_06"),
    (6, "Dr. Nishank Manohar", "General Surgery", "Consultant (Plastic & Reconstructive Surgery) for burns, trauma reconstruction, and microsurgery.", "Monday, Thursday", 5, 10, "doc_mid_07"),
    (6, "Dr. Divya Mishra", "Gynecology", "Consultant (Obstetrics & Gynecology) for laparoscopic gynecology and women's health.", "Tuesday, Friday, Saturday", 4, 9, "doc_mid_08"),

    # --- Hospital 7: Synergy Hospital (8 Doctors) ---
    (7, "Dr. Neha Agarwal", "Neurology", "Senior Consultant (Neurology) treating stroke, epilepsy, migraines, and nerve disorders.", "Monday, Wednesday, Friday", 7, 13, "doc_syn_01"),
    (7, "Dr. Ishita Dilipkumar Desai", "Neurology", "Assistant Professor (Neurology) specializing in neuro-electrophysiology and headache clinics.", "Tuesday, Thursday, Saturday", 3, 5, "doc_syn_02"),
    (7, "Dr. Gaurav Raturi", "Emergency Medicine", "Additional Medical Superintendent (Transfusion & Critical Care) supporting ICU and trauma care.", "Monday, Wednesday, Friday, Saturday", 6, 12, "doc_syn_03"),
    (7, "Dr. (Col) Jasjit Singh", "General Medicine", "Senior Consultant (Clinical Hematology & Critical Care) managing blood and systemic disorders.", "Tuesday, Thursday", 9, 30, "doc_syn_04"),
    (7, "Dr. Deo Narayan Chaudhary", "General Medicine", "Senior Resident (Internal & Critical Care Medicine) monitoring ICU and cardiac ward patients.", "Monday, Tuesday, Wednesday, Friday", 2, 3, "doc_syn_05"),
    (7, "Dr. Gopesh Gupta", "General Medicine", "Senior Consultant & Director (Radiodiagnosis) leading CT, MRI, and cardiac imaging diagnostics.", "Monday, Wednesday, Thursday, Saturday", 10, 24, "doc_syn_06"),
    (7, "Dr. Mukta Baxi", "General Surgery", "Assistant Professor (Surgical Critical Care) assisting in emergency surgical stabilization.", "Tuesday, Friday", 3, 6, "doc_syn_07"),
    (7, "Dr. Sanket Narayan Singh", "General Surgery", "Consultant (Vascular & General Surgery) supporting cardiac and trauma surgical teams.", "Wednesday, Saturday", 4, 8, "doc_syn_08"),

    # --- Hospital 8: Subharti Medical Centre (8 Doctors) ---
    (8, "Dr. Archana Thakur", "General Medicine", "Dean & Professor (Microbiology & Infectious Diseases) overseeing clinical diagnostics.", "Monday, Wednesday, Friday", 10, 40, "doc_sub_01"),
    (8, "Dr. N.K. Mohindroo", "ENT", "Professor (ENT) with 30+ years treating ear, nose, throat, and vertigo disorders.", "Monday, Tuesday, Thursday, Saturday", 11, 30, "doc_sub_02"),
    (8, "Dr. Chhavi Gupta", "ENT", "Consultant (ENT) specializing in endoscopic sinus surgery and pediatric ENT care.", "Wednesday, Friday, Saturday", 5, 10, "doc_sub_03"),
    (8, "Dr. Priyanka Gupta", "Ophthalmology", "HOD & Consultant (Ophthalmology) for cataract microsurgery, glaucoma, and retina care.", "Monday, Tuesday, Thursday, Friday", 8, 16, "doc_sub_04"),
    (8, "Dr. Parvathi C.N.", "Dermatology", "HOD & Consultant (Dermatology) treating eczema, psoriasis, acne, and skin allergies.", "Monday, Wednesday, Friday, Saturday", 9, 18, "doc_sub_05"),
    (8, "Dr. Padmini Kumari Gupta", "General Surgery", "Consultant (General Surgery) performing hernia, appendix, and gallbladder surgeries.", "Tuesday, Thursday, Saturday", 4, 7, "doc_sub_06"),
    (8, "Dr. Ramya Mishra", "Gynecology", "Consultant (Obstetrics & Gynecology) providing antenatal checkups and gynecological care.", "Monday, Wednesday, Friday", 4, 8, "doc_sub_07"),
    (8, "Dr. Aashish Sethi", "Pediatrics", "Consultant (Pediatrics) treating childhood infections, growth monitoring, and vaccinations.", "Tuesday, Thursday, Saturday", 5, 11, "doc_sub_08"),

    # --- Hospital 9: Hill Side Hospital (8 Doctors) ---
    (9, "Dr. Manik Rana", "Orthopedics", "Consultant (Orthopedics) treating joint pain, fractures, backache, and ligament injuries.", "Monday, Wednesday, Friday, Saturday", 5, 9, "doc_hil_01"),
    (9, "Dr. Narendra Singh Butola", "Orthopedics", "Consultant (Orthopedics) specializing in trauma fixation and spine rehabilitation.", "Tuesday, Thursday, Saturday", 5, 10, "doc_hil_02"),
    (9, "Dr. Anurag Sood", "Dermatology", "Senior Consultant (Dermatology) with 20+ years in clinical dermatology and skin care.", "Monday, Tuesday, Thursday, Friday", 8, 20, "doc_hil_03"),
    (9, "Dr. Ravi Shubham", "Dermatology", "Consultant (Dermatology) treating acne, pigmentation, hair loss, and fungal infections.", "Wednesday, Friday, Saturday", 4, 8, "doc_hil_04"),
    (9, "Dr. (Lt. Col.) Sudip Azad", "Psychiatry", "Consultant (Psychiatry) offering therapy and medication for anxiety, depression, and stress.", "Monday, Wednesday, Friday", 6, 15, "doc_hil_05"),
    (9, "Dr. Prabha Verma", "Pediatrics", "Consultant (Pediatrics) providing comprehensive child health checkups and immunization.", "Tuesday, Thursday, Saturday", 6, 13, "doc_hil_06"),
    (9, "Dr. Parvendra Singh", "ENT", "Senior Consultant (ENT) treating hearing loss, tonsillitis, and sinusitis.", "Monday, Thursday, Friday", 7, 15, "doc_hil_07"),
    (9, "Dr. Varadaraj Durairaj Karthigeyan", "Ophthalmology", "Consultant (Ophthalmology) for vision testing, cataract, and corneal eye care.", "Tuesday, Wednesday, Saturday", 5, 10, "doc_hil_08"),

    # --- Hospital 10: Himalayan Valley Hospital (8 Doctors) ---
    (10, "Dr. Abhishek Goyal", "Pulmonology", "Senior Consultant & HOD (Respiratory Medicine) treating asthma, TB, COPD, and lung infections.", "Monday, Wednesday, Friday, Saturday", 8, 16, "doc_him_01"),
    (10, "Dr. Sunil Kumar Mishra", "Endocrinology", "Director (Diabetes & Endocrinology) managing diabetes, thyroid, PCOS, and hormonal disorders.", "Tuesday, Thursday, Saturday", 9, 23, "doc_him_02"),
    (10, "Dr. Ruchi Tomer", "Ophthalmology", "Consultant (Ophthalmology) specializing in phaco cataract surgery and diabetic retinopathy.", "Monday, Wednesday, Friday", 5, 9, "doc_him_03"),
    (10, "Dr. Monika Jain", "Ophthalmology", "Associate Professor (Ophthalmology) for pediatric eye care, squint, and glaucoma.", "Tuesday, Thursday, Saturday", 6, 11, "doc_him_04"),
    (10, "Dr. Himani Singh", "ENT", "Associate Consultant (ENT) managing nasal allergies, throat infections, and ear disorders.", "Monday, Tuesday, Thursday", 4, 7, "doc_him_05"),
    (10, "Dr. Swati Pant", "ENT", "Assistant Professor (ENT) providing diagnostic endoscopy and outpatient ENT consultations.", "Wednesday, Friday, Saturday", 3, 6, "doc_him_06"),
    (10, "Dr. Chandan Kumar Baranwal", "Gastroenterology", "Consultant (Hepatology) specializing in fatty liver, hepatitis, and cirrhosis management.", "Monday, Thursday, Friday", 5, 10, "doc_him_07"),
    (10, "Dr. (Maj) Gaurav Mukhija", "Pediatrics", "Consultant (Pediatrics) treating pediatric respiratory allergies, fevers, and nutrition.", "Tuesday, Friday, Saturday", 6, 12, "doc_him_08"),

    # --- Hospital 11: Shri Rama Hospital (8 Doctors) ---
    (11, "Prof. Dr. Rupa Dalmia Singh", "Pediatrics", "Senior Consultant & HOD (Pediatrics & Neonatology) with 32+ years in child healthcare.", "Monday, Wednesday, Friday", 7, 32, "doc_ram_01"),
    (11, "Dr. Shantanu Shubham", "Pediatrics", "Consultant (Pediatrics & Neonatology) for newborn care, vaccinations, and growth tracking.", "Tuesday, Thursday, Saturday", 5, 9, "doc_ram_02"),
    (11, "Dr. Deep Shikha Baranwal", "Pediatrics", "Consultant (Pediatric Nephrology) managing childhood kidney and urinary disorders.", "Monday, Thursday, Friday", 5, 9, "doc_ram_03"),
    (11, "Dr. Richa Joshi", "Pediatrics", "Consultant (Pediatrics & Neonatology) providing outpatient pediatric and infant care.", "Wednesday, Friday, Saturday", 4, 8, "doc_ram_04"),
    (11, "Dr. Palak Tomar", "Gynecology", "Consultant (Obstetrics & Gynecology) for maternity care, normal delivery, and women's health.", "Monday, Tuesday, Thursday", 4, 7, "doc_ram_05"),
    (11, "Dr. Divya Punetha", "Gynecology", "Consultant (Obstetrics & Gynecology) specializing in high-risk obstetrics and gynecology.", "Wednesday, Friday, Saturday", 5, 10, "doc_ram_06"),
    (11, "Dr. Shailesh Jain", "Dentistry", "Senior Consultant & Head (Dentistry) for root canal, dental implants, and oral surgery.", "Monday, Wednesday, Friday, Saturday", 7, 18, "doc_ram_07"),
    (11, "Dr. Mohit Singh", "Dentistry", "Senior Consultant (Dentistry) specializing in orthodontics, crowns, and cosmetic dentistry.", "Tuesday, Thursday, Saturday", 6, 15, "doc_ram_08"),

    # --- Hospital 12: Central CareGrid Hospital (8 Doctors) ---
    (12, "Dr. Abhas Gupta", "Pediatrics", "Consultant (Pediatrics) treating acute pediatric illnesses and preventive child health.", "Monday, Wednesday, Friday", 4, 8, "doc_cen_01"),
    (12, "Dr. Mohd Shah Fahd", "Pediatrics", "Assistant Professor (Pediatrics) providing general pediatric outpatient consultations.", "Tuesday, Thursday, Saturday", 3, 5, "doc_cen_02"),
    (12, "Dr. Manu Bharadwaj", "Ophthalmology", "Consultant (Ophthalmology) for comprehensive eye exams, cataract, and laser vision care.", "Monday, Wednesday, Friday", 5, 9, "doc_cen_03"),
    (12, "Dr. (Lt Col) Mohammed Muzamil", "Ophthalmology", "Consultant (Ophthalmology) with 18+ years in ocular trauma, cataract, and retina care.", "Tuesday, Thursday, Saturday", 7, 18, "doc_cen_04"),
    (12, "Dr. Akhilesh Pandey", "Cardiology", "Senior Visiting Director (Interventional Cardiology) for complex cardiac evaluations.", "Tuesday, Saturday", 8, 22, "doc_cen_05"),
    (12, "Dr. Partha Pratim Bishnu", "Neurology", "Senior Visiting Director (Neuro & Spine Surgery) for advanced neurosurgical consultations.", "Wednesday, Friday", 8, 28, "doc_cen_06"),
    (12, "Dr. Sachin Dev Munjal", "Gastroenterology", "Senior Visiting Consultant (Gastroenterology) for complex GI and hepatobiliary disorders.", "Tuesday, Friday", 6, 15, "doc_cen_07"),
    (12, "Dr. Vimal Kumar Dixit", "Urology", "Senior Visiting Consultant (Urology) for minimally invasive urology and stone surgery.", "Monday, Thursday", 7, 20, "doc_cen_08")
]


STAFF = [
    (0, "Graphic Era Desk Staff", "staff_graphic"),
    (1, "Indresh Desk Staff", "staff_indresh"),
    (2, "Max Desk Staff", "staff_max"),
    (3, "Galaxy Desk Staff", "staff_galaxy"),
    (4, "Welmed Desk Staff", "staff_welmed"),
    (5, "Vibhuti Desk Staff", "staff_vibhuti"),
    (6, "Midlife Desk Staff", "staff_midlife"),
    (7, "Synergy Desk Staff", "staff_synergy"),
    (8, "Subharti Desk Staff", "staff_subharti"),
    (9, "Hill Side Desk Staff", "staff_hillside"),
    (10, "Himalayan Valley Desk Staff", "staff_himalayan"),
    (11, "Shri Rama Desk Staff", "staff_shrirama"),
    (12, "Central CareGrid Desk Staff", "staff_central")
]


# (ICU Total, ICU Avail, Emg Total, Emg Avail, Gen Total, Gen Avail, Vent Total, Vent Avail)
CAPACITY = [
    (16, 5, 20, 8, 80, 32, 10, 4),   # Graphic Era Hospital
    (14, 4, 18, 6, 75, 28, 8, 3),    # Indresh Hospital
    (20, 6, 25, 9, 90, 35, 14, 5),   # Max Hospital
    (6, 2, 10, 4, 40, 18, 3, 1),     # Galaxy Hospital
    (8, 3, 12, 5, 45, 20, 4, 2),     # Welmed Hospital
    (15, 4, 22, 7, 65, 24, 10, 3),   # Vibhuti Hospital
    (10, 3, 14, 6, 50, 22, 6, 2),    # Midlife Super Speciality Hospital
    (18, 5, 16, 5, 55, 19, 12, 4),   # Synergy Hospital
    (12, 4, 18, 7, 70, 30, 8, 3),    # Subharti Medical Centre
    (8, 2, 12, 4, 45, 16, 5, 2),     # Hill Side Hospital
    (14, 5, 16, 6, 60, 25, 9, 3),    # Himalayan Valley Hospital
    (10, 3, 14, 5, 50, 21, 6, 2),    # Shri Rama Hospital
    (16, 6, 20, 8, 75, 29, 11, 4)    # Central CareGrid Hospital
]


def hash_password(password):
    salt = os.urandom(16)
    iterations = 260000
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt, iterations
    )
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def main():
    print("\n===== CAREGRID COMPLETE DATABASE SEEDER =====")

    db_password = getpass("Enter MySQL root password: ")
    connection = None
    cursor = None

    try:
        connection = mysql.connector.connect(
            host="127.0.0.1",
            user="root",
            password=db_password,
            database="caregrid",
            autocommit=False
        )
        cursor = connection.cursor()

        cursor.execute("SELECT COUNT(*) FROM hospitals")
        if cursor.fetchone()[0] > 0:
            print("Hospitals already exist in database. Drop/recreate DB first to avoid duplicates.")
            return

        demo_password = getpass("Create password for all staff & doctor accounts (min 12 chars): ")
        confirm = getpass("Confirm password: ")

        if len(demo_password) < 12 or demo_password != confirm:
            print("Passwords must match and contain at least 12 characters.")
            return

        hospital_ids = []

        for hospital in HOSPITALS:
            cursor.execute(
                """
                INSERT INTO hospitals
                (name, city, address, phone, ambulance_phone, email, established_year, specialties, description)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                hospital
            )
            hospital_ids.append(cursor.lastrowid)

        hashed = hash_password(demo_password)

        for (
            index, name, specialty, specialty_about,
            working_days, hospital_exp, total_exp, login_id
        ) in DOCTORS:
            cursor.execute(
                """
                INSERT INTO doctors
                (hospital_id, full_name, specialty, specialty_about,
                 working_days, hospital_exp_years, total_exp_years,
                 login_id, password_hash)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    hospital_ids[index], name, specialty, specialty_about,
                    working_days, hospital_exp, total_exp, login_id, hashed
                )
            )

        for index, name, login_id in STAFF:
            cursor.execute(
                """
                INSERT INTO hospital_staff
                (hospital_id, full_name, login_id, password_hash)
                VALUES (%s, %s, %s, %s)
                """,
                (hospital_ids[index], name, login_id, hashed)
            )

        resource_names = [
            "ICU Bed", "Emergency Bed", "General Bed", "Ventilator"
        ]

        for index, quantities in enumerate(CAPACITY):
            for resource, total, available in zip(
                resource_names, quantities[::2], quantities[1::2]
            ):
                cursor.execute(
                    """
                    INSERT INTO resources
                    (hospital_id, resource_name, total_quantity, available_quantity)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (hospital_ids[index], resource, total, available)
                )

        connection.commit()

        print("\nDatabase populated successfully!")
        print(f"Hospitals inserted : {len(HOSPITALS)}")
        print(f"Doctors inserted   : {len(DOCTORS)} (8 per hospital)")
        print(f"Staff inserted     : {len(STAFF)} (1 per hospital)")
        print(f"Resources inserted : {len(HOSPITALS) * 4}")

    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        print("Import failed:", error)

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


if __name__ == "__main__":
    main()