import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()
url = os.environ["DIRECT_URL"].replace("postgresql://", "postgresql+psycopg://", 1)
engine = create_engine(url)

SRC = "Kenya National Immunization Policy Guidelines 2023, Table 2 and Annex 4"

# code, name, category, disease
VACCINES = [
    ("BCG", "BCG", "vaccine", "Tuberculosis"),
    ("OPV", "Oral polio vaccine", "vaccine", "Polio"),
    ("DPT_HEPB_HIB", "DPT-HepB-Hib", "vaccine",
     "Diphtheria, pertussis, tetanus, hepatitis B, Hib"),
    ("PCV10", "Pneumococcal conjugate vaccine (PCV10)", "vaccine", "Pneumococcal disease"),
    ("ROTA", "Rotavirus", "vaccine", "Rotavirus diarrhoea"),
    ("IPV", "Inactivated polio vaccine", "vaccine", "Polio"),
    ("VIT_A", "Vitamin A", "supplement", None),
    ("MALARIA", "Malaria vaccine", "vaccine", "Malaria"),
    ("MR", "Measles-Rubella", "vaccine", "Measles and rubella"),
    ("YF", "Yellow fever", "vaccine", "Yellow fever"),
    ("TCV", "Typhoid conjugate vaccine", "vaccine", "Typhoid"),
]


def rule(code, dose, value, unit, interval=None, max_age=None,
         coverage="national", status="confirmed", source=SRC):
    return dict(code=code, dose=dose, value=value, unit=unit, interval=interval,
                max_age=max_age, coverage=coverage, status=status, source=source)


RULES = [
    rule("BCG", 1, 0, "weeks", max_age=59),
    rule("OPV", 0, 0, "weeks"),
    rule("OPV", 1, 6, "weeks"),
    rule("OPV", 2, 10, "weeks", interval=28),
    rule("OPV", 3, 14, "weeks", interval=28),
    rule("DPT_HEPB_HIB", 1, 6, "weeks"),
    rule("DPT_HEPB_HIB", 2, 10, "weeks", interval=28),
    rule("DPT_HEPB_HIB", 3, 14, "weeks", interval=28),
    rule("PCV10", 1, 6, "weeks"),
    rule("PCV10", 2, 10, "weeks", interval=28),
    rule("PCV10", 3, 14, "weeks", interval=28),
    rule("ROTA", 1, 6, "weeks", max_age=12),
    rule("ROTA", 2, 10, "weeks", interval=28),
    rule("ROTA", 3, 14, "weeks", interval=28),
    rule("IPV", 1, 14, "weeks"),
    rule("IPV", 2, 9, "months", status="to_confirm",
         source=SRC + "; IPV 2 under consideration, confirm with current ministry document"),
    rule("VIT_A", 1, 6, "months"),
    rule("VIT_A", 2, 12, "months"),
    rule("VIT_A", 3, 18, "months"),
    rule("MALARIA", 1, 6, "months", coverage="selected_areas"),
    rule("MALARIA", 2, 7, "months", coverage="selected_areas"),
    rule("MALARIA", 3, 9, "months", coverage="selected_areas"),
    rule("MALARIA", 4, 24, "months", coverage="selected_areas",
         source=SRC + "; a ministry slide may say 18 months, VERIFY"),
    rule("MR", 1, 9, "months"),
    rule("MR", 2, 18, "months"),
    rule("YF", 1, 9, "months", coverage="selected_areas"),
    rule("TCV", 1, 9, "months", status="to_confirm",
         source=SRC + "; TCV integration at 9 months, confirm with current ministry document"),
]

INSERT_VACCINE = text("""
    INSERT INTO vaccines (code, name, category, disease)
    VALUES (:code, :name, :category, :disease)
    ON CONFLICT (code) DO NOTHING
""")

INSERT_RULE = text("""
    INSERT INTO schedule_rules
        (country_code, vaccine_id, dose_number, due_offset_value, due_offset_unit,
         min_interval_days, max_start_age_months, coverage, status, source_ref)
    SELECT 'KE', vaccine_id, :dose, :value, :unit,
           :interval, :max_age, :coverage, :status, :source
    FROM vaccines WHERE code = :code
    ON CONFLICT (country_code, vaccine_id, dose_number) DO NOTHING
""")

with engine.begin() as conn:
    for code, name, category, disease in VACCINES:
        conn.execute(INSERT_VACCINE, dict(code=code, name=name,
                                          category=category, disease=disease))
    for r in RULES:
        conn.execute(INSERT_RULE, r)
    n_vaccines = conn.execute(text("SELECT count(*) FROM vaccines")).scalar()
    n_rules = conn.execute(text("SELECT count(*) FROM schedule_rules")).scalar()

print(f"vaccines: {n_vaccines} (expected 11), schedule_rules: {n_rules} (expected 27)")
