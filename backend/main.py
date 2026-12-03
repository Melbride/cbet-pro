import hashlib
import hmac
import os
import tempfile
import time
import uuid
from uuid import UUID

import httpx
import jwt
import pymupdf
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from engine.catalog import ingest_pdf
from engine.db import (
    search_units, get_or_create_user, get_user, get_unit,
    get_user_by_phone, set_pin_hash, set_security_question, set_name,
    create_project, get_project, get_unit_by_id,
    save_generated_doc, get_latest_doc, list_projects,
    normalize_phone,
    get_paid_doc_types, get_payment_by_reference, create_payment,
    update_payment_status, has_paid_payment,
)
from engine.doc_renderer import (render_learning_plan, render_session_plans,
                                 render_record_of_work, render_training_notes,
                                 render_assessment_bundle)
from engine.learning_plan import generate_learning_plan
from engine.session_plans import generate_session_plans
from engine.record_of_work import build_record_of_work
from engine.training_notes import generate_training_notes
from engine.assessment_bundle import generate_assessment_bundle
from engine.llm_client import LLMError
from fastapi.middleware.cors import CORSMiddleware

from dotenv import load_dotenv
load_dotenv()

DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MAX_UPLOAD_MB = 30

_PAYSTACK_SECRET = os.getenv("PAYSTACK_SECRET_KEY", "")
_PAYSTACK_CHARGE_URL = "https://api.paystack.co/charge"
_PAYSTACK_VERIFY_URL = "https://api.paystack.co/transaction/verify/"

DOC_PRICES: dict[str, int] = {
    "learning_plan":     50,
    "session_plans":     20,
    "record_of_work":    20,
    "training_notes":    40,
    "assessment_bundle": 18,
}

# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

_JWT_SECRET = os.getenv("JWT_SECRET")
if not _JWT_SECRET:
    raise RuntimeError("JWT_SECRET must be configured")
_JWT_ALGO   = "HS256"
_JWT_EXP    = 60 * 24 * 30   # 30 days in minutes

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
_bearer = HTTPBearer()


def _make_token(user_id: str, phone: str) -> str:
    import time
    payload = {
        "sub": user_id,
        "phone": phone,
        "exp": int(time.time()) + _JWT_EXP * 60,
    }
    return jwt.encode(payload, _JWT_SECRET, algorithm=_JWT_ALGO)


def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(_bearer),
) -> dict:
    """FastAPI dependency — decodes the Bearer JWT and returns {user_id, phone}."""
    try:
        payload = jwt.decode(creds.credentials, _JWT_SECRET, algorithms=[_JWT_ALGO])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Session expired, please log in again")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    return {"user_id": payload["sub"], "phone": payload["phone"]}


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title="CBET SaaS API")

frontend_url = (
    os.getenv("FRONTEND_URL") or "http://localhost:3000"
).strip().rstrip("/") or "http://localhost:3000"
allowed_origins = list(dict.fromkeys(["http://localhost:3000", frontend_url]))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------

class PhoneRequest(BaseModel):
    phone: str

SECURITY_QUESTIONS = [
    "What is your favorite meal?",
]

class PinRequest(BaseModel):
    phone: str
    pin: str = Field(min_length=4, max_length=4, pattern=r"^\d{4}$")

class RegisterRequest(BaseModel):
    phone: str
    name: str = Field(min_length=2, max_length=80)
    pin: str = Field(min_length=4, max_length=4, pattern=r"^\d{4}$")
    security_question: str
    security_answer: str = Field(min_length=1, max_length=120)

class ForgotPinResetRequest(BaseModel):
    phone: str
    security_answer: str = Field(min_length=1, max_length=120)
    new_pin: str = Field(min_length=4, max_length=4, pattern=r"^\d{4}$")

class ChangePinRequest(BaseModel):
    current_pin: str = Field(min_length=4, max_length=4, pattern=r"^\d{4}$")
    new_pin: str = Field(min_length=4, max_length=4, pattern=r"^\d{4}$")

class ProjectRequest(BaseModel):
    unit_code: str
    institution: str = Field(min_length=2, max_length=120)
    trainer_name: str = Field(min_length=2, max_length=80)
    level: str | None = None
    cycle: str | None = None
    weeks: int = Field(ge=1, le=20)
    lessons_per_week: int = Field(ge=1, le=10)

class PaymentInitiateRequest(BaseModel):
    project_id: str
    doc_type: str
    phone: str | None = None

# ---------------------------------------------------------------------------
# Public routes
# ---------------------------------------------------------------------------

@app.api_route("/", methods=["GET", "HEAD"])
def home():
    return {"message": "CBET SaaS API is running"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/units/search")
def units_search(q: str = Query(..., min_length=2, max_length=80)):
    return {"results": search_units(q)}


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------

@app.post("/auth/check-phone")
def auth_check_phone(body: PhoneRequest):
    """Return {exists: true} if the phone already has a PIN set."""
    try:
        phone = normalize_phone(body.phone)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    user = get_user_by_phone(phone)
    # exists=True only when there is a row AND a pin_hash already saved
    exists = bool(user and user.get("pin_hash"))
    return {"exists": exists}


@app.get("/auth/security-questions")
def auth_security_questions():
    """Return the list of available recovery questions for the register form."""
    return {"questions": SECURITY_QUESTIONS}


@app.post("/auth/register")
def auth_register(body: RegisterRequest):
    """Create or fetch the user, hash PIN + security answer, return a JWT."""
    if body.security_question not in SECURITY_QUESTIONS:
        raise HTTPException(status_code=400, detail="Invalid security question")
    try:
        user = get_or_create_user(body.phone)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    if user.get("pin_hash"):
        raise HTTPException(status_code=409, detail="A PIN is already set for this number. Use /auth/login.")
    set_name(user["id"], body.name)
    set_pin_hash(user["id"], _pwd.hash(body.pin))
    set_security_question(
        user["id"],
        body.security_question,
        _pwd.hash(body.security_answer.strip().lower()),
    )
    token = _make_token(user["id"], user["phone"])
    return {"token": token, "user_id": user["id"], "phone": user["phone"], "name": body.name.strip()}


@app.get("/auth/forgot-pin/question")
def auth_forgot_pin_question(phone: str = Query(...)):
    """Return the security question for a phone number so the frontend can display it."""
    try:
        phone = normalize_phone(phone)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    user = get_user_by_phone(phone)
    if not user or not user.get("security_question"):
        raise HTTPException(status_code=404, detail="No recovery question found for this number")
    return {"security_question": user["security_question"]}


@app.post("/auth/forgot-pin/reset")
def auth_forgot_pin_reset(body: ForgotPinResetRequest):
    """Verify the security answer, update the PIN, and return a fresh JWT."""
    try:
        phone = normalize_phone(body.phone)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    user = get_user_by_phone(phone)
    if not user or not user.get("security_answer_hash"):
        raise HTTPException(status_code=404, detail="No account found for this number")
    if not _pwd.verify(body.security_answer.strip().lower(), user["security_answer_hash"]):
        raise HTTPException(status_code=401, detail="Incorrect answer")
    set_pin_hash(user["id"], _pwd.hash(body.new_pin))
    token = _make_token(user["id"], user["phone"])
    return {"token": token, "user_id": user["id"], "phone": user["phone"], "name": user.get("name") or ""}


@app.post("/auth/change-pin")
def auth_change_pin(
    body: ChangePinRequest,
    current_user: dict = Depends(get_current_user),
):
    """Verify current PIN then replace it with the new one."""
    user = get_user(current_user["user_id"])
    if not user or not user.get("pin_hash"):
        raise HTTPException(status_code=404, detail="User not found")
    if not _pwd.verify(body.current_pin, user["pin_hash"]):
        raise HTTPException(status_code=400, detail="Current PIN is incorrect.")
    if body.new_pin == body.current_pin:
        raise HTTPException(status_code=400, detail="New PIN must be different from your current PIN.")
    set_pin_hash(user["id"], _pwd.hash(body.new_pin))
    return {"ok": True}


@app.post("/auth/login")
def auth_login(body: PinRequest):
    """Verify PIN and return a JWT."""
    try:
        phone = normalize_phone(body.phone)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))
    user = get_user_by_phone(phone)
    if not user or not user.get("pin_hash"):
        raise HTTPException(status_code=404, detail="No account found. Please register first.")
    if not _pwd.verify(body.pin, user["pin_hash"]):
        raise HTTPException(status_code=401, detail="Incorrect PIN")
    token = _make_token(user["id"], user["phone"])
    return {"token": token, "user_id": user["id"], "phone": user["phone"], "name": user.get("name") or ""}


# Keep the old /login alive so nothing breaks during transition
@app.post("/login")
def login_legacy(body: PhoneRequest):
    try:
        user = get_or_create_user(body.phone)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    return {"user_id": user["id"], "phone": user["phone"]}


# ---------------------------------------------------------------------------
# Protected routes — all require a valid JWT
# ---------------------------------------------------------------------------

@app.post("/projects")
def projects_create(
    body: ProjectRequest,
    current_user: dict = Depends(get_current_user),
):
    unit = get_unit(body.unit_code)
    if unit is None:
        raise HTTPException(status_code=404, detail="Unit not found in the catalog")
    project = create_project(current_user["user_id"], unit["id"], body.model_dump())
    return {
        "project_id": project["id"],
        "unit_code": unit["unit_code"],
        "unit_title": unit["unit_title"],
        "weeks": project["weeks"],
        "lessons_per_week": project["lessons_per_week"],
    }


@app.get("/projects")
def projects_list(current_user: dict = Depends(get_current_user)):
    return {"projects": list_projects(current_user["user_id"])}


def _require_project(project_id: UUID, current_user: dict) -> dict:
    """Load a project and verify it belongs to the current user."""
    project = get_project(str(project_id))
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    if project["user_id"] != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied")
    return project


@app.post("/projects/{project_id}/learning-plan")
def learning_plan_create(
    project_id: UUID,
    current_user: dict = Depends(get_current_user),
):
    project = _require_project(project_id, current_user)
    unit_row = get_unit_by_id(project["unit_id"])
    if unit_row is None or not unit_row.get("curriculum_text"):
        raise HTTPException(status_code=404, detail="The unit has no saved text")
    unit = {
        "unit_code": unit_row["unit_code"],
        "unit_title": unit_row["unit_title"],
        "text": unit_row["curriculum_text"],
    }
    settings = {
        "institution": project["institution"],
        "trainer_name": project["trainer_name"],
        "level": project["level"] or "",
        "cycle": project["cycle"] or "",
        "weeks": project["weeks"],
        "lessons_per_week": project["lessons_per_week"],
    }
    try:
        plan = generate_learning_plan(unit, settings)
    except LLMError as error:
        raise HTTPException(status_code=502, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    doc = save_generated_doc(project["id"], "learning_plan", plan)
    return {"doc_id": doc["id"], "lessons": len(plan["lessons"]), "preview": plan["lessons"][:2]}


@app.get("/projects/{project_id}/learning-plan/download")
def learning_plan_download(
    project_id: UUID,
    current_user: dict = Depends(get_current_user),
):
    _require_project(project_id, current_user)
    if not has_paid_payment(str(project_id), "learning_plan"):
        raise HTTPException(status_code=402, detail="Payment required to download this document")
    doc = get_latest_doc(str(project_id), "learning_plan")
    if doc is None:
        raise HTTPException(status_code=404, detail="No Learning Plan has been generated yet")
    plan = doc["data"]
    handle, path = tempfile.mkstemp(suffix=".docx")
    os.close(handle)
    render_learning_plan(plan, path)
    safe_code = plan["unit_code"].replace("/", "-")
    return FileResponse(path, media_type=DOCX_TYPE,
                        filename=f"Learning_Plan_{safe_code}.docx",
                        background=BackgroundTask(os.remove, path))


@app.post("/units/upload")
def units_upload(
    file: UploadFile = File(...),
    level: str | None = Form(None, max_length=40),
    cycle: str | None = Form(None, max_length=40),
    current_user: dict = Depends(get_current_user),
):
    filename = os.path.basename(file.filename or "")
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file")
    limit = MAX_UPLOAD_MB * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status_code=413, detail=f"The file is larger than {MAX_UPLOAD_MB} MB")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="This file is not a valid PDF")
    handle, path = tempfile.mkstemp(suffix=".pdf")
    try:
        with os.fdopen(handle, "wb") as temp_file:
            temp_file.write(data)
        try:
            pymupdf.open(path).close()
        except Exception:
            raise HTTPException(status_code=400,
                                detail="This PDF could not be opened (damaged or password-protected)")
        report = ingest_pdf(path, level=level, cycle=cycle, source_file=filename[:200])
    finally:
        os.remove(path)
    found = len(report["added"]) + len(report["already_there"]) + len(report["skipped"])
    if found == 0:
        report["warnings"].append("No units were found in this PDF.")
    return {"units_found": found, **report}


@app.post("/projects/{project_id}/session-plans")
def session_plans_create(
    project_id: UUID,
    current_user: dict = Depends(get_current_user),
):
    project = _require_project(project_id, current_user)
    plan_doc = get_latest_doc(str(project_id), "learning_plan")
    if plan_doc is None:
        raise HTTPException(status_code=409, detail="Generate the Learning Plan first")
    unit_row = get_unit_by_id(project["unit_id"])
    if unit_row is None or not unit_row.get("curriculum_text"):
        raise HTTPException(status_code=404, detail="The unit has no saved text")
    unit = {"unit_code": unit_row["unit_code"], "unit_title": unit_row["unit_title"],
            "text": unit_row["curriculum_text"]}
    try:
        data = generate_session_plans(unit, plan_doc["data"])
    except LLMError as error:
        raise HTTPException(status_code=502, detail=str(error))
    doc = save_generated_doc(project["id"], "session_plans", data)
    return {"doc_id": doc["id"], "sessions": len(data["sessions"])}


@app.get("/projects/{project_id}/session-plans/download")
def session_plans_download(
    project_id: UUID,
    current_user: dict = Depends(get_current_user),
):
    _require_project(project_id, current_user)
    if not has_paid_payment(str(project_id), "session_plans"):
        raise HTTPException(status_code=402, detail="Payment required to download this document")
    doc = get_latest_doc(str(project_id), "session_plans")
    if doc is None:
        raise HTTPException(status_code=404, detail="No Session Plans generated yet")
    data = doc["data"]
    handle, path = tempfile.mkstemp(suffix=".docx")
    os.close(handle)
    render_session_plans(data, path)
    safe_code = data["unit_code"].replace("/", "-")
    return FileResponse(path, media_type=DOCX_TYPE,
                        filename=f"Session_Plans_{safe_code}.docx",
                        background=BackgroundTask(os.remove, path))


def _plan_and_unit(project_id: UUID, current_user: dict):
    project = _require_project(project_id, current_user)
    plan_doc = get_latest_doc(str(project_id), "learning_plan")
    if plan_doc is None:
        raise HTTPException(status_code=409, detail="Generate the Learning Plan first")
    unit_row = get_unit_by_id(project["unit_id"])
    if unit_row is None or not unit_row.get("curriculum_text"):
        raise HTTPException(status_code=404, detail="The unit has no saved text")
    unit = {"unit_code": unit_row["unit_code"], "unit_title": unit_row["unit_title"],
            "text": unit_row["curriculum_text"]}
    return project, plan_doc["data"], unit


def _send_doc(project_id: UUID, doc_type: str, render, prefix: str, label: str,
              current_user: dict):
    _require_project(project_id, current_user)
    doc = get_latest_doc(str(project_id), doc_type)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"No {label} generated yet")
    data = doc["data"]
    handle, path = tempfile.mkstemp(suffix=".docx")
    os.close(handle)
    render(data, path)
    safe_code = data["unit_code"].replace("/", "-")
    return FileResponse(path, media_type=DOCX_TYPE,
                        filename=f"{prefix}_{safe_code}.docx",
                        background=BackgroundTask(os.remove, path))


@app.post("/projects/{project_id}/record-of-work")
def record_of_work_create(
    project_id: UUID,
    current_user: dict = Depends(get_current_user),
):
    project, plan, unit = _plan_and_unit(project_id, current_user)
    data = build_record_of_work(plan)
    doc = save_generated_doc(project["id"], "record_of_work", data)
    return {"doc_id": doc["id"], "rows": len(data["rows"])}


@app.get("/projects/{project_id}/record-of-work/download")
def record_of_work_download(
    project_id: UUID,
    current_user: dict = Depends(get_current_user),
):
    if not has_paid_payment(str(project_id), "record_of_work"):
        raise HTTPException(status_code=402, detail="Payment required to download this document")
    return _send_doc(project_id, "record_of_work", render_record_of_work,
                     "Record_of_Work", "Record of Work", current_user)


@app.post("/projects/{project_id}/training-notes")
def training_notes_create(
    project_id: UUID,
    current_user: dict = Depends(get_current_user),
):
    project, plan, unit = _plan_and_unit(project_id, current_user)
    try:
        data = generate_training_notes(unit, plan)
    except LLMError as error:
        raise HTTPException(status_code=502, detail=str(error))
    doc = save_generated_doc(project["id"], "training_notes", data)
    return {"doc_id": doc["id"], "lessons": len(data["notes"])}


@app.get("/projects/{project_id}/training-notes/download")
def training_notes_download(
    project_id: UUID,
    current_user: dict = Depends(get_current_user),
):
    if not has_paid_payment(str(project_id), "training_notes"):
        raise HTTPException(status_code=402, detail="Payment required to download this document")
    return _send_doc(project_id, "training_notes", render_training_notes,
                     "Training_Notes", "Training Notes", current_user)


@app.post("/projects/{project_id}/assessment-bundle")
def assessment_bundle_create(
    project_id: UUID,
    current_user: dict = Depends(get_current_user),
):
    project, plan, unit = _plan_and_unit(project_id, current_user)
    try:
        data = generate_assessment_bundle(unit, plan)
    except LLMError as error:
        raise HTTPException(status_code=502, detail=str(error))
    doc = save_generated_doc(project["id"], "assessment_bundle", data)
    return {"doc_id": doc["id"], "written_questions": len(data["written"]),
            "total_marks": data["total_marks"]}


@app.get("/projects/{project_id}/assessment-bundle/download")
def assessment_bundle_download(
    project_id: UUID,
    current_user: dict = Depends(get_current_user),
):
    if not has_paid_payment(str(project_id), "assessment_bundle"):
        raise HTTPException(status_code=402, detail="Payment required to download this document")
    return _send_doc(project_id, "assessment_bundle", render_assessment_bundle,
                     "Assessment_Bundle", "Assessment Bundle", current_user)


# ---------------------------------------------------------------------------
# Payments
# ---------------------------------------------------------------------------

@app.get("/projects/{project_id}/payments")
def project_payments(
    project_id: UUID,
    current_user: dict = Depends(get_current_user),
):
    _require_project(project_id, current_user)
    return {"paid_doc_types": get_paid_doc_types(str(project_id))}


@app.post("/payments/initiate")
def payments_initiate(
    body: PaymentInitiateRequest,
    current_user: dict = Depends(get_current_user),
):
    if body.doc_type not in DOC_PRICES:
        raise HTTPException(status_code=400, detail="Unknown document type")
    _require_project(UUID(body.project_id), current_user)

    if has_paid_payment(body.project_id, body.doc_type):
        return {"already_paid": True}

    raw_phone = body.phone or current_user["phone"]
    try:
        phone = normalize_phone(raw_phone)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))

    amount_kes = DOC_PRICES[body.doc_type]
    reference = f"cbet-{uuid.uuid4().hex[:16]}"
    phone_digits = phone.lstrip("+")
    email = f"{phone_digits}@cbetpro.co.ke"

    create_payment(
        user_id=current_user["user_id"],
        project_id=body.project_id,
        doc_type=body.doc_type,
        reference=reference,
        amount_kes=amount_kes,
        phone=phone,
    )

    payload = {
        "amount": amount_kes * 100,
        "currency": "KES",
        "email": email,
        "mobile_money": {"phone": phone, "provider": "mpesa"},
        "reference": reference,
    }
    headers = {
        "Authorization": f"Bearer {_PAYSTACK_SECRET}",
        "Content-Type": "application/json",
    }
    try:
        resp = httpx.post(_PAYSTACK_CHARGE_URL, json=payload, headers=headers, timeout=30)
        data = resp.json()
    except Exception as err:
        raise HTTPException(status_code=502, detail=f"Paystack unreachable: {err}")

    if not data.get("status"):
        print("PAYSTACK RESPONSE:", data)
        inner = data.get("data") or {}
        reason = (
            inner.get("message")
            or inner.get("display_text")
            or data.get("message", "Paystack error")
        )
        raise HTTPException(status_code=502, detail=reason)
    
    return {
        "reference": reference,
        "amount_kes": amount_kes,
        "status": "pending",
        "display_text": data.get("data", {}).get("display_text", ""),
    }


@app.get("/payments/status/{reference}")
def payments_status(
    reference: str,
    current_user: dict = Depends(get_current_user),
):
    payment = get_payment_by_reference(reference)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    if payment["user_id"] != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="Access denied")

    if payment["status"] == "paid":
        return {"status": "paid"}

    # Poll Paystack to check if it has been confirmed
    headers = {"Authorization": f"Bearer {_PAYSTACK_SECRET}"}
    try:
        resp = httpx.get(f"{_PAYSTACK_VERIFY_URL}{reference}", headers=headers, timeout=15)
        data = resp.json().get("data", {})
    except Exception:
        return {"status": payment["status"]}

    if data.get("status") == "success":
        update_payment_status(reference, "paid")
        return {"status": "paid"}

    return {"status": payment["status"]}


@app.post("/webhooks/paystack")
async def webhooks_paystack(request: Request):
    body = await request.body()
    sig = request.headers.get("x-paystack-signature", "")
    expected = hmac.new(
        _PAYSTACK_SECRET.encode(), body, hashlib.sha512
    ).hexdigest()
    if not hmac.compare_digest(expected, sig):
        raise HTTPException(status_code=400, detail="Invalid signature")

    import json as _json
    event = _json.loads(body)
    if event.get("event") == "charge.success":
        ref = event.get("data", {}).get("reference", "")
        if ref:
            update_payment_status(ref, "paid")
    return {"ok": True}
