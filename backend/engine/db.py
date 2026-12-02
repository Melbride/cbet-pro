import os 
import re
from dotenv import load_dotenv
from supabase import create_client 

load_dotenv()
_db = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SECRET_KEY"))

def get_unit(unit_code: str):
    """Return the catalog row for a unit code, or None if it is not there."""
    result = (_db.table("units")
              .select("*")
              .eq("unit_code", unit_code)
              .limit(1)
              .execute())
    return result.data[0] if result.data else None


def _clean(text: str) -> str:
    """Strip null bytes that Supabase/Postgres rejects."""
    return text.replace("\x00", "")


def save_unit(unit: dict, level=None, cycle=None, source_file=None, is_os: bool = False):
    """Add or update a unit in the shared catalog.

    - New unit: insert a full row.
    - Existing unit: fill in whichever text column (os_text or curriculum_text)
      is still null, and backfill level/cycle if missing. Never overwrites data.
    Returns (row, True) if a new row was created, (row, False) if it already existed.
    """
    text = _clean(unit["text"])
    text_col = "os_text" if is_os else "curriculum_text"

    existing = get_unit(unit["unit_code"])
    if existing:
        updates = {}
        if not existing.get(text_col):
            updates[text_col] = text
        if not existing.get("level") and level:
            updates["level"] = level
        if not existing.get("cycle") and cycle:
            updates["cycle"] = cycle
        if updates:
            result = (_db.table("units")
                        .update(updates)
                        .eq("unit_code", unit["unit_code"])
                        .execute())
            return result.data[0], False
        return existing, False

    row = {
        "unit_code":  unit["unit_code"],
        "unit_title": unit["unit_title"],
        text_col:     text,
        "level":      level,
        "cycle":      cycle,
        "source_file": source_file,
    }
    result = _db.table("units").insert(row).execute()
    return result.data[0], True



def search_units(query: str, limit: int = 20) -> list[dict]:
    """Find catalog units whose title or code contains the search text."""
    # Remove characters that act as wildcards or escapes in the search pattern
    cleaned = re.sub(r"[%\\]", " ", query).strip()
    if not cleaned:
        return []

    pattern = f"%{cleaned}%"                       # the text can appear anywhere
    columns = "id, unit_code, unit_title, level, cycle"   # never the unit text

    found = {}                                     # id -> row, so a unit appears once
    for column in ("unit_title", "unit_code"):
        result = (_db.table("units")
                     .select(columns)
                     .ilike(column, pattern)       # ignores capital letters
                     .limit(limit)
                     .execute())
        for row in result.data:
            found[row["id"]] = row
    rows = sorted(found.values(), key=lambda row: row["unit_title"])
    return rows[:limit]


def normalize_phone(raw: str) -> str:
    """0712 345 678 / 254712345678 / +254712345678 into +254712345678."""
    digits = re.sub(r"[\s\-()]", "", raw)
    if digits.startswith("+"):
        digits = digits[1:]
    if digits.startswith("0"):
        digits = "254" + digits[1:]
    if not re.fullmatch(r"254[17]\d{8}", digits):
        raise ValueError("Enter a valid Kenyan phone number, e.g. 0712345678")
    return "+" + digits


def get_or_create_user(phone: str) -> dict:
    """Anyone who types a number gets the user record."""
    phone = normalize_phone(phone)
    result = _db.table("users").select("*").eq("phone", phone).limit(1).execute()
    if result.data:
        return result.data[0]
    return _db.table("users").insert({"phone": phone}).execute().data[0]


def get_user_by_phone(phone: str) -> dict | None:
    """Return the user row for a normalized phone number, or None."""
    phone = normalize_phone(phone)
    result = _db.table("users").select("*").eq("phone", phone).limit(1).execute()
    return result.data[0] if result.data else None


def set_pin_hash(user_id: str, pin_hash: str) -> None:
    """Save a bcrypt pin_hash onto an existing user row."""
    _db.table("users").update({"pin_hash": pin_hash}).eq("id", user_id).execute()


def set_security_question(user_id: str, question: str, answer_hash: str) -> None:
    """Save the recovery question and hashed answer onto an existing user row."""
    _db.table("users").update({
        "security_question": question,
        "security_answer_hash": answer_hash,
    }).eq("id", user_id).execute()


def set_name(user_id: str, name: str) -> None:
    """Save the trainer's display name onto an existing user row."""
    _db.table("users").update({"name": name.strip()}).eq("id", user_id).execute()


def get_user(user_id: str):
    """Return the user row for an ID, or None."""
    result = _db.table("users").select("*").eq("id", user_id).limit(1).execute()
    return result.data[0] if result.data else None


def create_project(user_id: str, unit_id: str, settings: dict) -> dict:
    """Save a new project for a user and a catalog unit."""
    row = {
        "user_id": user_id,
        "unit_id": unit_id,
        "institution": settings["institution"],
        "trainer_name": settings["trainer_name"],
        "level": settings.get("level"),
        "cycle": settings.get("cycle"),
        "weeks": settings["weeks"],
        "lessons_per_week": settings["lessons_per_week"],
    }
    return _db.table("projects").insert(row).execute().data[0]

def get_project(project_id: str):
    """Return the project row for an ID, or None."""
    result = _db.table("projects").select("*").eq("id", project_id).limit(1).execute()
    return result.data[0] if result.data else None

def get_unit_by_id(unit_id: str):
    """Return the full catalog including the unit text for a unit ID, or None."""
    result = (_db.table("units")
              .select("*")
              .eq("id", unit_id)
              .limit(1)
              .execute())
    return result.data[0] if result.data else None

def save_generated_doc(project_id: str, doc_type: str, data: dict) -> dict:
    """Store a generated document as data for a project."""
    row = {"project_id": project_id, "doc_type": doc_type, "data": data}
    return _db.table("generated_docs").insert(row).execute().data[0]

def get_latest_doc(project_id: str, doc_type: str):
    """Return the newest generated document of this type for a project, or None."""
    result = (_db.table("generated_docs")
              .select("*")
              .eq("project_id", project_id)
              .eq("doc_type", doc_type)
              .order("created_at", desc=True)
              .limit(1)
              .execute())
    return result.data[0] if result.data else None


# ---------------------------------------------------------------------------
# Payments
# ---------------------------------------------------------------------------

def get_paid_doc_types(project_id: str) -> list[str]:
    """Return doc_types that have a paid payment for this project."""
    result = (_db.table("payments")
              .select("doc_type")
              .eq("project_id", project_id)
              .eq("status", "paid")
              .execute())
    return [r["doc_type"] for r in result.data]


def get_payment_by_reference(reference: str) -> dict | None:
    result = (_db.table("payments")
              .select("*")
              .eq("reference", reference)
              .limit(1)
              .execute())
    return result.data[0] if result.data else None


def create_payment(user_id: str, project_id: str, doc_type: str,
                   reference: str, amount_kes: int, phone: str) -> dict:
    row = {
        "user_id": user_id,
        "project_id": project_id,
        "doc_type": doc_type,
        "reference": reference,
        "amount_kes": amount_kes,
        "phone": phone,
        "status": "pending",
    }
    return _db.table("payments").insert(row).execute().data[0]


def update_payment_status(reference: str, status: str) -> None:
    _db.table("payments").update({"status": status}).eq("reference", reference).execute()


def has_paid_payment(project_id: str, doc_type: str) -> bool:
    result = (_db.table("payments")
              .select("id")
              .eq("project_id", project_id)
              .eq("doc_type", doc_type)
              .eq("status", "paid")
              .limit(1)
              .execute())
    return bool(result.data)


def list_projects(user_id: str) -> list[dict]:
    """All projects of one user, newest first, with unit info and their documents."""
    projects = (_db.table("projects")
                .select("*")
                .eq("user_id", user_id)
                .order("created_at", desc=True)
                .execute()).data
    if not projects:
        return []

    unit_ids = list({p["unit_id"] for p in projects})
    units = (_db.table("units")
             .select("id, unit_code, unit_title, level, cycle")
             .in_("id", unit_ids)
             .execute()).data
    units_by_id = {u["id"]: u for u in units}

    project_ids = [p["id"] for p in projects]
    docs = (_db.table("generated_docs")
            .select("project_id, doc_type")
            .in_("project_id", project_ids)
            .execute()).data
    docs_by_project: dict[str, set] = {}
    for d in docs:
        docs_by_project.setdefault(d["project_id"], set()).add(d["doc_type"])

    result = []
    for p in projects:
        unit = units_by_id.get(p["unit_id"], {})
        result.append({
            "project_id": p["id"],
            "unit_code": unit.get("unit_code", ""),
            "unit_title": unit.get("unit_title", "Unknown unit"),
            "institution": p["institution"],
            "trainer_name": p["trainer_name"],
            "level": p.get("level"),
            "cycle": p.get("cycle"),
            "weeks": p["weeks"],
            "lessons_per_week": p["lessons_per_week"],
            "created_at": p.get("created_at"),
            "docs": sorted(docs_by_project.get(p["id"], set())),
        })
    return result