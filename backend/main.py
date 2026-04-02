from __future__ import annotations

import json
import os
import random
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import bcrypt
from dotenv import load_dotenv
from fastapi import Cookie, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from itsdangerous import BadSignature, URLSafeTimedSerializer

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
STORE_PATH = DATA_DIR / "store.json"

AUTH_SECRET = os.getenv("AUTH_SECRET", "replace-with-a-long-random-secret")
SESSION_COOKIE_NAME = os.getenv("SESSION_COOKIE_NAME", "wlselect_session")
SESSION_MAX_AGE = int(os.getenv("SESSION_MAX_AGE", "604800"))
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "https://select.wlsa.club")

SER = URLSafeTimedSerializer(AUTH_SECRET, salt="wlselect-session")
LOCK = threading.RLock()


def nid() -> str:
    return uuid.uuid4().hex


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def fallback_avatar(seed: str) -> str:
    return f"https://api.dicebear.com/9.x/initials/svg?seed={(seed or 'WL').strip() or 'WL'}"


def role(v: str) -> str:
    v = (v or "student").lower()
    return v if v in {"student", "teacher", "admin"} else "student"


def empty_store() -> dict[str, list[dict[str, Any]]]:
    return {
        "users": [],
        "student_profiles": [],
        "teacher_profiles": [],
        "courses": [],
        "teacher_courses": [],
        "comments": [],
        "comment_replies": [],
        "questions": [],
        "question_replies": [],
        "ratings": [],
        "favorites": [],
        "comment_likes": [],
        "question_likes": [],
        "notifications": [],
        "moderation_logs": [],
        "course_requests": [],
    }


def read_store() -> dict[str, list[dict[str, Any]]]:
    with LOCK:
        if not STORE_PATH.exists():
            s = empty_store()
            STORE_PATH.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
            return s
        try:
            data = json.loads(STORE_PATH.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("bad store")
            return {**empty_store(), **data}
        except Exception:
            s = empty_store()
            STORE_PATH.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
            return s


def write_store(store: dict[str, list[dict[str, Any]]]) -> None:
    with LOCK:
        STORE_PATH.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")


def hpw(raw: str) -> str:
    return bcrypt.hashpw(raw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def cpw(raw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(raw.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def u_by_id(store, uid):
    return next((u for u in store["users"] if u["id"] == uid), None)


def u_by_email(store, email):
    return next((u for u in store["users"] if u["email"] == email.lower()), None)


def sp_by_uid(store, uid):
    return next((x for x in store["student_profiles"] if x["userId"] == uid), None)


def tp_by_uid(store, uid):
    return next((x for x in store["teacher_profiles"] if x["userId"] == uid), None)


def tp_by_id(store, tid):
    return next((x for x in store["teacher_profiles"] if x["id"] == tid), None)


def c_by_id(store, cid):
    return next((x for x in store["courses"] if x["id"] == cid), None)


def c_by_slug(store, slug):
    return next((x for x in store["courses"] if x["slug"] == slug), None)


def disp_name(store, user):
    tp = tp_by_uid(store, user["id"])
    if tp and tp.get("displayName"):
        return tp["displayName"]
    sp = sp_by_uid(store, user["id"])
    if sp and sp.get("accountName"):
        return sp["accountName"]
    return user["email"].split("@")[0]


def avatar(store, user):
    tp = tp_by_uid(store, user["id"])
    if tp and tp.get("avatarUrl"):
        return tp["avatarUrl"]
    sp = sp_by_uid(store, user["id"])
    if sp and sp.get("avatarUrl"):
        return sp["avatarUrl"]
    return fallback_avatar(disp_name(store, user))


def app_user(store, user):
    if not user:
        return None
    sp = sp_by_uid(store, user["id"])
    tp = tp_by_uid(store, user["id"])
    return {
        "id": user["id"],
        "email": user["email"],
        "role": role(user["role"]),
        "language": "zh" if user.get("language") == "zh" else "en",
        "name": disp_name(store, user),
        "avatar": avatar(store, user),
        "gradeLevel": sp.get("gradeLevel") if sp else None,
        "system": sp.get("system") if sp else None,
        "accountName": sp.get("accountName") if sp else None,
        "teacherVerified": bool(user.get("teacherVerified")),
        "teacherProfileId": tp.get("id") if tp else None,
        "studentProfileId": sp.get("id") if sp else None,
    }


def fav_on(store, viewer, target_type, target_id):
    if not viewer:
        return False
    return any(
        f["userId"] == viewer["id"] and f["targetType"] == target_type and f["targetId"] == target_id
        for f in store["favorites"]
    )


def stars(store, target_type, target_id):
    return sum(1 for f in store["favorites"] if f["targetType"] == target_type and f["targetId"] == target_id)


def ratings(store, target_type, target_id):
    return [
        {
            "authorId": r.get("authorId"),
            "guestKey": r.get("guestKey"),
            "dimension": r["dimension"],
            "score": r["score"],
            "role": r["role"],
        }
        for r in store["ratings"]
        if r["targetType"] == target_type and r["targetId"] == target_id
    ]


def teacher_out(store, t, viewer):
    links = [l for l in store["teacher_courses"] if l["teacherId"] == t["id"]]
    courses = [c_by_id(store, l["courseId"]) for l in links]
    courses = [c for c in courses if c]
    return {
        "id": t["id"],
        "userId": t["userId"],
        "name": t.get("displayName", ""),
        "department": t.get("department", ""),
        "subjectArea": t.get("subjectArea", ""),
        "bio": t.get("bio", ""),
        "teachingStyle": t.get("teachingStyle", ""),
        "coursesTaught": [c["name"] for c in courses],
        "courseLinks": [{"id": c["id"], "slug": c["slug"], "label": f"{c['code']} · {c['name']}"} for c in courses],
        "avatar": t.get("avatarUrl") or fallback_avatar(t.get("displayName", "Teacher")),
        "stars": stars(store, "teacher", t["id"]),
        "ratings": ratings(store, "teacher", t["id"]),
        "isFavorite": fav_on(store, viewer, "teacher", t["id"]),
    }


def course_out(store, c, viewer):
    links = [l for l in store["teacher_courses"] if l["courseId"] == c["id"]]
    tids = [l["teacherId"] for l in links]
    tns = [tp_by_id(store, tid)["displayName"] for tid in tids if tp_by_id(store, tid)]
    return {
        "id": c["id"],
        "slug": c["slug"],
        "code": c["code"],
        "name": c["name"],
        "subject": c["subject"],
        "description": c.get("description", ""),
        "gradeLevels": c.get("gradeLevels", ["G11", "G12"]),
        "system": c.get("system", "AP"),
        "prerequisites": c.get("prerequisites"),
        "teacherIds": tids,
        "teacherNames": tns,
        "stars": stars(store, "course", c["id"]),
        "commentCount": sum(1 for x in store["comments"] if x["targetType"] == "course" and x["targetId"] == c["id"]),
        "questionCount": sum(1 for x in store["questions"] if x["targetType"] == "course" and x["targetId"] == c["id"]),
        "ratings": ratings(store, "course", c["id"]),
        "isFavorite": fav_on(store, viewer, "course", c["id"]),
    }

def target_meta(store, kind, target_type, target_id, item_id):
    if target_type == "teacher":
        t = tp_by_id(store, target_id)
        return f"/teachers/{target_id}#{kind}-{item_id}", t.get("displayName") if t else None
    c = c_by_id(store, target_id)
    if not c:
        return None, None
    return f"/courses/{c['slug']}#{kind}-{item_id}", c["name"]


def author_meta(store, author_id, guest_name):
    if author_id:
        u = u_by_id(store, author_id)
        if u:
            return u["id"], disp_name(store, u), role(u["role"]), False
    return None, (guest_name or "Guest"), "student", True


def comment_out(store, row, viewer, with_target=False):
    aid, an, ar, ig = author_meta(store, row.get("authorId"), row.get("guestName"))
    reps = [r for r in store["comment_replies"] if r["commentId"] == row["id"]]
    reps.sort(key=lambda x: x["createdAt"])
    mapped_reps = []
    for r in reps:
        ru = u_by_id(store, r["authorId"])
        if not ru:
            continue
        mapped_reps.append({
            "id": r["id"], "authorId": ru["id"], "authorName": disp_name(store, ru), "authorRole": role(ru["role"]),
            "body": r["body"], "createdAt": r["createdAt"], "likes": 0, "viewerHasLiked": False,
        })
    likes = sum(1 for l in store["comment_likes"] if l["commentId"] == row["id"])
    vhl = bool(viewer and any(l["commentId"] == row["id"] and l["userId"] == viewer["id"] for l in store["comment_likes"]))
    href, label = (None, None)
    if with_target:
        href, label = target_meta(store, "comment", row["targetType"], row["targetId"], row["id"])
    return {
        "id": row["id"], "targetType": row["targetType"], "targetId": row["targetId"], "targetHref": href, "targetLabel": label,
        "authorId": aid, "authorName": an, "authorRole": ar, "isGuest": ig, "title": row.get("title", ""), "body": row["body"],
        "visibility": row.get("visibility", "PUBLIC_ONLY"), "likes": likes, "createdAt": row["createdAt"], "replies": mapped_reps,
        "ratings": ratings(store, row["targetType"], row["targetId"]), "viewerHasLiked": vhl, "canReply": bool(viewer),
    }


def question_out(store, row, viewer, with_target=False):
    aid, an, ar, ig = author_meta(store, row.get("authorId"), row.get("guestName"))
    reps = [r for r in store["question_replies"] if r["questionId"] == row["id"]]
    reps.sort(key=lambda x: x["createdAt"])
    mapped_reps = []
    for r in reps:
        ru = u_by_id(store, r["authorId"])
        if not ru:
            continue
        mapped_reps.append({
            "id": r["id"], "authorId": ru["id"], "authorName": disp_name(store, ru), "authorRole": role(ru["role"]),
            "body": r["body"], "createdAt": r["createdAt"], "accepted": bool(r.get("accepted")), "likes": 0, "viewerHasLiked": False,
        })
    likes = sum(1 for l in store["question_likes"] if l["questionId"] == row["id"])
    vhl = bool(viewer and any(l["questionId"] == row["id"] and l["userId"] == viewer["id"] for l in store["question_likes"]))
    href, label = (None, None)
    if with_target:
        href, label = target_meta(store, "question", row["targetType"], row["targetId"], row["id"])
    return {
        "id": row["id"], "targetType": row["targetType"], "targetId": row["targetId"], "targetHref": href, "targetLabel": label,
        "authorId": aid, "authorName": an, "authorRole": ar, "isGuest": ig, "title": row["title"], "body": row["body"],
        "likes": likes, "answered": bool(row.get("answered")), "createdAt": row["createdAt"], "replies": mapped_reps,
        "viewerHasLiked": vhl, "canReply": bool(viewer),
    }


def notify(store, uid, title, body, href="/"):
    store["notifications"].append({"id": nid(), "userId": uid, "title": title, "body": body, "href": href, "read": False, "createdAt": now_iso()})


def ensure_target(store, ttype, tid):
    if ttype == "teacher" and not tp_by_id(store, tid):
        raise HTTPException(status_code=404, detail="Teacher target not found.")
    if ttype == "course" and not c_by_id(store, tid):
        raise HTTPException(status_code=404, detail="Course target not found.")


def seed():
    s = read_store()
    if s["users"]:
        return
    admin = {"id": nid(), "email": "admin@wlselect.edu", "passwordHash": hpw("Password123!"), "role": "admin", "language": "en", "teacherVerified": True, "createdAt": now_iso(), "updatedAt": now_iso()}
    stu = {"id": nid(), "email": "maya@wlselect.edu", "passwordHash": hpw("Password123!"), "role": "student", "language": "en", "teacherVerified": False, "createdAt": now_iso(), "updatedAt": now_iso()}
    tea_u = {"id": nid(), "email": "reyes@wlselect.edu", "passwordHash": hpw("Password123!"), "role": "teacher", "language": "en", "teacherVerified": True, "createdAt": now_iso(), "updatedAt": now_iso()}
    s["users"] += [admin, stu, tea_u]
    sp = {"id": nid(), "userId": stu["id"], "accountName": "MayaR", "gradeLevel": "G11", "system": "AP", "bio": "Interested in science and economics.", "avatarUrl": None, "courseHistory": {"G9": ["Pre-Algebra"], "G10": ["Chemistry"], "G11": ["AP Calculus AB", "AP Physics 1"], "G12": []}}
    tp = {"id": nid(), "userId": tea_u["id"], "displayName": "Elena Reyes", "department": "Sciences", "subjectArea": "Physics", "bio": "Physics teacher focused on conceptual understanding.", "teachingStyle": "Structured pacing and clear feedback.", "avatarUrl": "https://images.unsplash.com/photo-1573497019940-1c28c88b4f3e"}
    s["student_profiles"].append(sp)
    s["teacher_profiles"].append(tp)
    c1 = {"id": nid(), "slug": "ap-physics-1", "code": "PHY-AP1", "name": "AP Physics 1", "subject": "Physics", "description": "Algebra-based introduction to mechanics and core physics reasoning.", "gradeLevels": ["G11", "G12"], "system": "AP", "prerequisites": "Algebra II", "createdAt": now_iso(), "updatedAt": now_iso()}
    c2 = {"id": nid(), "slug": "ap-calculus-ab", "code": "MTH-APAB", "name": "AP Calculus AB", "subject": "Mathematics", "description": "Limits, derivatives, and integrals with AP exam alignment.", "gradeLevels": ["G11", "G12"], "system": "AP", "prerequisites": "Precalculus", "createdAt": now_iso(), "updatedAt": now_iso()}
    c3 = {"id": nid(), "slug": "al-economics", "code": "ECO-AL", "name": "AL Economics", "subject": "Economics", "description": "Micro and macro economics with case-based analysis.", "gradeLevels": ["G11", "G12"], "system": "AL", "prerequisites": None, "createdAt": now_iso(), "updatedAt": now_iso()}
    s["courses"] += [c1, c2, c3]
    s["teacher_courses"].append({"id": nid(), "teacherId": tp["id"], "courseId": c1["id"], "canEdit": True})
    cm1 = {"id": nid(), "authorId": stu["id"], "guestName": None, "guestKey": None, "targetType": "teacher", "targetId": tp["id"], "title": "Clear explanations", "body": "Classes are well-structured and examples are realistic.", "visibility": "PUBLIC_AND_TEACHER", "createdAt": now_iso(), "updatedAt": now_iso()}
    qm1 = {"id": nid(), "authorId": stu["id"], "guestName": None, "guestKey": None, "targetType": "teacher", "targetId": tp["id"], "title": "How intense are labs?", "body": "Do labs require extra after-school time every week?", "answered": True, "createdAt": now_iso(), "updatedAt": now_iso()}
    s["comments"].append(cm1)
    s["questions"].append(qm1)
    s["question_replies"].append({"id": nid(), "questionId": qm1["id"], "authorId": tea_u["id"], "body": "Mostly in class. Extra sessions happen before exams.", "accepted": True, "createdAt": now_iso()})
    for d, sc in [("clarity", 5), ("support", 4), ("fairness", 4)]:
        s["ratings"].append({"id": nid(), "authorId": stu["id"], "guestKey": None, "targetType": "teacher", "targetId": tp["id"], "dimension": d, "score": sc, "role": "student", "createdAt": now_iso()})
    for d, sc in [("workload", 3), ("grading", 4), ("recommendation", 5)]:
        s["ratings"].append({"id": nid(), "authorId": stu["id"], "guestKey": None, "targetType": "course", "targetId": c1["id"], "dimension": d, "score": sc, "role": "student", "createdAt": now_iso()})
    s["favorites"].append({"id": nid(), "userId": stu["id"], "targetType": "teacher", "targetId": tp["id"], "createdAt": now_iso()})
    s["favorites"].append({"id": nid(), "userId": stu["id"], "targetType": "course", "targetId": c1["id"], "createdAt": now_iso()})
    notify(s, tea_u["id"], "New student question", "A student asked a new question.", f"/teachers/{tp['id']}#question-{qm1['id']}")
    notify(s, stu["id"], "Teacher replied", "Your question has a new reply.", f"/teachers/{tp['id']}#question-{qm1['id']}")
    s["moderation_logs"].append({"id": nid(), "moderatorId": admin["id"], "action": "seed", "details": "Initial seed data created.", "createdAt": now_iso()})
    write_store(s)


def current_user(store, token):
    if not token:
        return None
    try:
        p = SER.loads(token, max_age=SESSION_MAX_AGE)
    except BadSignature:
        return None
    return u_by_id(store, p.get("uid"))


app = FastAPI(title="WLSelect FastAPI Backend", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=[FRONTEND_ORIGIN, "http://localhost:3000", "http://127.0.0.1:3000"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
def startup():
    seed()


@app.get("/api/health")
def health():
    return {"ok": True, "service": "wlselect-python-backend", "timestamp": now_iso()}


@app.post("/api/auth/login")
async def login(req: Request, resp: Response):
    b = await req.json(); email = (b.get("email") or "").strip().lower(); password = b.get("password") or ""; expected = b.get("expectedRole")
    s = read_store(); u = u_by_email(s, email)
    if not u or not cpw(password, u.get("passwordHash", "")):
        raise HTTPException(status_code=401, detail="Email, password, or account role is incorrect.")
    if expected and expected != role(u.get("role", "student")):
        raise HTTPException(status_code=401, detail="Email, password, or account role is incorrect.")
    t = SER.dumps({"uid": u["id"]})
    resp.set_cookie(SESSION_COOKIE_NAME, t, httponly=True, max_age=SESSION_MAX_AGE, samesite="lax", secure=False, path="/")
    return {"ok": True, "user": app_user(s, u)}


@app.post("/api/auth/logout")
def logout(resp: Response):
    resp.delete_cookie(SESSION_COOKIE_NAME, path="/")
    return {"ok": True}


@app.post("/api/signup")
async def signup(req: Request):
    b = await req.json(); s = read_store(); email = (b.get("email") or "").strip().lower()
    if not email or "@" not in email: raise HTTPException(status_code=400, detail="Invalid email.")
    if u_by_email(s, email): raise HTTPException(status_code=400, detail="Email already registered.")
    pwd = b.get("password") or ""
    if len(pwd) < 8: raise HTTPException(status_code=400, detail="Password is too short.")
    r = b.get("role")
    if r not in {"student", "teacher"}: raise HTTPException(status_code=400, detail="Invalid role.")
    u = {"id": nid(), "email": email, "passwordHash": hpw(pwd), "role": r, "language": "zh" if b.get("language") == "zh" else "en", "teacherVerified": False, "createdAt": now_iso(), "updatedAt": now_iso()}
    s["users"].append(u)
    if r == "student":
        base = "".join(ch for ch in (b.get("name") or "student") if ch.isalnum() or ch in {"_", "-"}) or "student"
        an = base; i = 1
        while any(x["accountName"] == an for x in s["student_profiles"]): an = f"{base}{i}"; i += 1
        s["student_profiles"].append({"id": nid(), "userId": u["id"], "accountName": an, "gradeLevel": b.get("gradeLevel") or "G11", "system": b.get("system") or "AP", "bio": "", "avatarUrl": None, "courseHistory": {"G9": [], "G10": [], "G11": [], "G12": []}})
    else:
        tp = {"id": nid(), "userId": u["id"], "displayName": b.get("name") or "Teacher", "department": b.get("department") or "", "subjectArea": b.get("subjectArea") or "", "bio": b.get("shortBio") or "", "teachingStyle": b.get("teachingStyle") or "", "avatarUrl": None}
        s["teacher_profiles"].append(tp)
        for cid in b.get("courseIds") or []:
            if c_by_id(s, cid): s["teacher_courses"].append({"id": nid(), "teacherId": tp["id"], "courseId": cid, "canEdit": True})
        notify(s, u["id"], "Teacher account created", "Your account is pending verification.", "/teacher/dashboard")
    write_store(s)
    return {"ok": True, "userId": u["id"]}

@app.get("/api/guest/display-name")
def guest_name():
    s = read_store()
    while True:
        g = f"Guest{random.randint(10000, 99999)}"
        if not any(x["accountName"] == g for x in s["student_profiles"]) and not any(x["displayName"] == g for x in s["teacher_profiles"]):
            return {"suggestion": g}


@app.post("/api/guest/display-name")
async def save_guest_name(req: Request):
    b = await req.json(); name = (b.get("name") or "").strip(); s = read_store()
    if len(name) < 2: raise HTTPException(status_code=400, detail="Guest name is too short.")
    if any(x["accountName"] == name for x in s["student_profiles"]) or any(x["displayName"] == name for x in s["teacher_profiles"]):
        raise HTTPException(status_code=400, detail="That guest name is unavailable.")
    return {"ok": True, "name": name}


@app.get("/api/bootstrap")
def bootstrap(wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session)
    teachers = [teacher_out(s, t, v) for t in s["teacher_profiles"]]
    courses = [course_out(s, c, v) for c in s["courses"]]
    notifications = []; student_profile = None
    if v:
        notifications = [{"id": n["id"], "title": n["title"], "body": n["body"], "href": n.get("href") or "/", "read": bool(n.get("read"))} for n in sorted([x for x in s["notifications"] if x["userId"] == v["id"]], key=lambda x: x["createdAt"], reverse=True)[:12]]
        if v["role"] == "student":
            sp = sp_by_uid(s, v["id"])
            if sp:
                st = [f["targetId"] for f in s["favorites"] if f["userId"] == v["id"] and f["targetType"] == "teacher"]
                sc = [f["targetId"] for f in s["favorites"] if f["userId"] == v["id"] and f["targetType"] == "course"]
                student_profile = {"userId": sp["userId"], "accountName": sp["accountName"], "gradeLevel": sp["gradeLevel"], "system": sp["system"], "bio": sp.get("bio", ""), "courseHistory": sp.get("courseHistory", {"G9": [], "G10": [], "G11": [], "G12": []}), "savedTeacherIds": st, "savedCourseIds": sc}
    feed = []
    for x in sorted(s["comments"], key=lambda y: y["createdAt"], reverse=True)[:12]: feed.append({"kind": "comment", "createdAt": x["createdAt"], "payload": comment_out(s, x, v, True)})
    for x in sorted(s["questions"], key=lambda y: y["createdAt"], reverse=True)[:12]: feed.append({"kind": "question", "createdAt": x["createdAt"], "payload": question_out(s, x, v, True)})
    feed.sort(key=lambda x: x["createdAt"], reverse=True)
    ftc = [comment_out(s, x, v) for x in sorted([x for x in s["comments"] if teachers and x["targetType"] == "teacher" and x["targetId"] == teachers[0]["id"]], key=lambda y: y["createdAt"], reverse=True)[:6]] if teachers else []
    fcc = [comment_out(s, x, v) for x in sorted([x for x in s["comments"] if courses and x["targetType"] == "course" and x["targetId"] == courses[0]["id"]], key=lambda y: y["createdAt"], reverse=True)[:6]] if courses else []
    return {"currentUser": app_user(s, v), "studentProfile": student_profile, "notifications": notifications, "teachers": teachers, "courses": courses, "feedItems": feed, "featuredTeacherComments": ftc, "featuredCourseComments": fcc}


@app.get("/api/teachers")
def teachers(subject: str | None = Query(default=None), system: str | None = Query(default=None), wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session); items = []
    for t in s["teacher_profiles"]:
        if subject and subject.lower() not in f"{t.get('subjectArea','')} {t.get('department','')}".lower():
            continue
        if system:
            links = [l for l in s["teacher_courses"] if l["teacherId"] == t["id"]]
            ids = [l["courseId"] for l in links]
            if not any(c_by_id(s, cid) and c_by_id(s, cid)["system"].upper() == system.upper() for cid in ids):
                continue
        items.append(teacher_out(s, t, v))
    return {"items": items}


@app.get("/api/teachers/{teacher_id}")
def teacher_detail(teacher_id: str, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session); t = tp_by_id(s, teacher_id)
    if not t: raise HTTPException(status_code=404, detail="Teacher not found.")
    cs = [comment_out(s, x, v) for x in sorted([x for x in s["comments"] if x["targetType"] == "teacher" and x["targetId"] == teacher_id], key=lambda y: y["createdAt"], reverse=True)]
    qs = [question_out(s, x, v) for x in sorted([x for x in s["questions"] if x["targetType"] == "teacher" and x["targetId"] == teacher_id], key=lambda y: y["createdAt"], reverse=True)]
    return {"viewer": app_user(s, v), "teacher": teacher_out(s, t, v), "comments": cs, "questions": qs}


@app.get("/api/courses")
def courses(grade: str | None = Query(default=None), system: str | None = Query(default=None), wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session); items = []
    for c in s["courses"]:
        if grade and grade not in c.get("gradeLevels", []): continue
        if system and c.get("system", "").upper() != system.upper(): continue
        items.append(course_out(s, c, v))
    return {"items": items}


@app.get("/api/courses/{slug}")
def course_detail(slug: str, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session); c = c_by_slug(s, slug)
    if not c: raise HTTPException(status_code=404, detail="Course not found.")
    cs = [comment_out(s, x, v) for x in sorted([x for x in s["comments"] if x["targetType"] == "course" and x["targetId"] == c["id"]], key=lambda y: y["createdAt"], reverse=True)]
    qs = [question_out(s, x, v) for x in sorted([x for x in s["questions"] if x["targetType"] == "course" and x["targetId"] == c["id"]], key=lambda y: y["createdAt"], reverse=True)]
    return {"viewer": app_user(s, v), "course": course_out(s, c, v), "comments": cs, "questions": qs}


@app.get("/api/search")
def search(q: str = Query(default=""), wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session); qn = q.strip().lower()
    if not qn: return {"teachers": [], "courses": [], "comments": [], "questions": []}
    ts = [teacher_out(s, t, v) for t in s["teacher_profiles"] if qn in f"{t.get('displayName','')} {t.get('subjectArea','')} {t.get('department','')}".lower()]
    cs = [course_out(s, c, v) for c in s["courses"] if qn in f"{c.get('name','')} {c.get('code','')} {c.get('subject','')} {c.get('description','')}".lower()]
    cms = [comment_out(s, x, v, True) for x in s["comments"] if qn in f"{x.get('title','')} {x.get('body','')}".lower()]
    qs = [question_out(s, x, v, True) for x in s["questions"] if qn in f"{x.get('title','')} {x.get('body','')}".lower()]
    return {"teachers": ts, "courses": cs, "comments": cms, "questions": qs}


@app.post("/api/comments")
async def create_comment(req: Request, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    b = await req.json(); s = read_store(); v = current_user(s, wlselect_session)
    tt, tid = b.get("targetType"), b.get("targetId"); ensure_target(s, tt, tid)
    if v and v["role"] == "admin": raise HTTPException(status_code=403, detail="Admins cannot create top-level comments.")
    aid = v["id"] if v else None; g = b.get("guest") or {}
    gname = g.get("guestName") if not v else None; gkey = g.get("guestKey") if not v else None
    if not aid and (not gname or not gkey): raise HTTPException(status_code=401, detail="Guest identity is required.")
    body = (b.get("body") or "").strip()
    if not body: raise HTTPException(status_code=400, detail="Body is required.")
    row = {"id": nid(), "authorId": aid, "guestName": gname, "guestKey": gkey, "targetType": tt, "targetId": tid, "title": (b.get("title") or "Untitled").strip(), "body": body, "visibility": b.get("visibility") or "PUBLIC_ONLY", "createdAt": now_iso(), "updatedAt": now_iso()}
    s["comments"].append(row)
    if tt == "teacher":
        t = tp_by_id(s, tid)
        if t and (not v or t["userId"] != v["id"]): notify(s, t["userId"], "New comment received", "A new comment was posted on your profile.", f"/teachers/{tid}#comment-{row['id']}")
    write_store(s)
    return comment_out(s, row, v)


@app.post("/api/comments/{comment_id}/like")
def like_comment(comment_id: str, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    if not any(x["id"] == comment_id for x in s["comments"]): raise HTTPException(status_code=404, detail="Comment not found.")
    ex = next((x for x in s["comment_likes"] if x["commentId"] == comment_id and x["userId"] == v["id"]), None)
    if ex: s["comment_likes"] = [x for x in s["comment_likes"] if not (x["commentId"] == comment_id and x["userId"] == v["id"])]; active = False
    else: s["comment_likes"].append({"id": nid(), "commentId": comment_id, "userId": v["id"], "createdAt": now_iso()}); active = True
    write_store(s); return {"active": active}


@app.post("/api/comments/{comment_id}/replies")
async def reply_comment(comment_id: str, req: Request, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    b = await req.json(); s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    c = next((x for x in s["comments"] if x["id"] == comment_id), None)
    if not c: raise HTTPException(status_code=404, detail="Comment not found.")
    body = (b.get("body") or "").strip()
    if not body: raise HTTPException(status_code=400, detail="Reply body is required.")
    rp = {"id": nid(), "commentId": comment_id, "authorId": v["id"], "body": body, "createdAt": now_iso()}
    s["comment_replies"].append(rp)
    if c.get("authorId") and c.get("authorId") != v["id"]:
        href, _ = target_meta(s, "comment", c["targetType"], c["targetId"], c["id"])
        notify(s, c["authorId"], "New reply", "Someone replied to your comment.", href or "/")
    write_store(s)
    return {"ok": True, "id": rp["id"]}

@app.post("/api/questions")
async def create_question(req: Request, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    b = await req.json(); s = read_store(); v = current_user(s, wlselect_session)
    tt, tid = b.get("targetType"), b.get("targetId"); ensure_target(s, tt, tid)
    if v and v["role"] in {"teacher", "admin"}: raise HTTPException(status_code=403, detail="Only students can create top-level questions.")
    aid = v["id"] if v else None; g = b.get("guest") or {}
    gname = g.get("guestName") if not v else None; gkey = g.get("guestKey") if not v else None
    if not aid and (not gname or not gkey): raise HTTPException(status_code=401, detail="Guest identity is required.")
    title = (b.get("title") or "").strip(); body = (b.get("body") or "").strip()
    if not title or not body: raise HTTPException(status_code=400, detail="Title and body are required.")
    q = {"id": nid(), "authorId": aid, "guestName": gname, "guestKey": gkey, "targetType": tt, "targetId": tid, "title": title, "body": body, "answered": False, "createdAt": now_iso(), "updatedAt": now_iso()}
    s["questions"].append(q)
    if tt == "teacher":
        t = tp_by_id(s, tid)
        if t and (not v or t["userId"] != v["id"]): notify(s, t["userId"], "New question", "A student asked a new question on your profile.", f"/teachers/{tid}#question-{q['id']}")
    write_store(s)
    return question_out(s, q, v)


@app.post("/api/questions/{question_id}/like")
def like_question(question_id: str, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    if not any(x["id"] == question_id for x in s["questions"]): raise HTTPException(status_code=404, detail="Question not found.")
    ex = next((x for x in s["question_likes"] if x["questionId"] == question_id and x["userId"] == v["id"]), None)
    if ex: s["question_likes"] = [x for x in s["question_likes"] if not (x["questionId"] == question_id and x["userId"] == v["id"])]; active = False
    else: s["question_likes"].append({"id": nid(), "questionId": question_id, "userId": v["id"], "createdAt": now_iso()}); active = True
    write_store(s); return {"active": active}


@app.post("/api/questions/{question_id}/replies")
async def reply_question(question_id: str, req: Request, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    b = await req.json(); s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    q = next((x for x in s["questions"] if x["id"] == question_id), None)
    if not q: raise HTTPException(status_code=404, detail="Question not found.")
    body = (b.get("body") or "").strip()
    if not body: raise HTTPException(status_code=400, detail="Reply body is required.")
    rp = {"id": nid(), "questionId": question_id, "authorId": v["id"], "body": body, "accepted": False, "createdAt": now_iso()}
    s["question_replies"].append(rp)
    if v["role"] == "teacher": q["answered"] = True
    if q.get("authorId") and q.get("authorId") != v["id"]:
        href, _ = target_meta(s, "question", q["targetType"], q["targetId"], q["id"])
        notify(s, q["authorId"], "Question update", "Your question has a new reply.", href or "/")
    write_store(s)
    return {"ok": True, "id": rp["id"]}


@app.post("/api/ratings")
async def rate(req: Request, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    b = await req.json(); s = read_store(); v = current_user(s, wlselect_session)
    tt, tid, dim, score = b.get("targetType"), b.get("targetId"), (b.get("dimension") or "").strip(), b.get("score")
    ensure_target(s, tt, tid)
    if not dim or not isinstance(score, int) or score < 1 or score > 5: raise HTTPException(status_code=400, detail="Invalid rating payload.")
    aid, gk, rr = None, None, "student"
    if v:
        if v["role"] == "admin": raise HTTPException(status_code=403, detail="Admin cannot rate.")
        aid = v["id"]; rr = "teacher-self" if v["role"] == "teacher" else "student"
    else:
        g = b.get("guest") or {}; gk = (g.get("guestKey") or "").strip()
        if tt != "course" or not gk: raise HTTPException(status_code=401, detail="Guest identity is required.")
    s["ratings"] = [x for x in s["ratings"] if not (((aid and x.get("authorId") == aid) or (gk and x.get("guestKey") == gk)) and x["targetType"] == tt and x["targetId"] == tid and x["dimension"] == dim and x["role"] == rr)]
    s["ratings"].append({"id": nid(), "authorId": aid, "guestKey": gk, "targetType": tt, "targetId": tid, "dimension": dim, "score": score, "role": rr, "createdAt": now_iso()})
    write_store(s)
    return {"ok": True}


@app.post("/api/favorites")
async def favorite(req: Request, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    b = await req.json(); s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    tt, tid = b.get("targetType"), b.get("targetId"); ensure_target(s, tt, tid)
    ex = next((x for x in s["favorites"] if x["userId"] == v["id"] and x["targetType"] == tt and x["targetId"] == tid), None)
    if ex: s["favorites"] = [x for x in s["favorites"] if not (x["userId"] == v["id"] and x["targetType"] == tt and x["targetId"] == tid)]; active = False
    else: s["favorites"].append({"id": nid(), "userId": v["id"], "targetType": tt, "targetId": tid, "createdAt": now_iso()}); active = True
    write_store(s)
    return {"active": active}


@app.get("/api/me")
def me(wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    sp = sp_by_uid(s, v["id"]); tp = tp_by_uid(s, v["id"]); profile = None
    if sp:
        st = [f["targetId"] for f in s["favorites"] if f["userId"] == v["id"] and f["targetType"] == "teacher"]
        sc = [f["targetId"] for f in s["favorites"] if f["userId"] == v["id"] and f["targetType"] == "course"]
        profile = {"userId": sp["userId"], "accountName": sp["accountName"], "gradeLevel": sp["gradeLevel"], "system": sp["system"], "bio": sp.get("bio", ""), "courseHistory": sp.get("courseHistory", {"G9": [], "G10": [], "G11": [], "G12": []}), "savedTeacherIds": st, "savedCourseIds": sc}
    teacher_profile = teacher_out(s, tp, v) if tp else None
    comments = [comment_out(s, x, v, True) for x in sorted([x for x in s["comments"] if x.get("authorId") == v["id"]], key=lambda y: y["createdAt"], reverse=True)]
    questions = [question_out(s, x, v, True) for x in sorted([x for x in s["questions"] if x.get("authorId") == v["id"]], key=lambda y: y["createdAt"], reverse=True)]
    return {"user": app_user(s, v), "profile": profile, "teacherProfile": teacher_profile, "comments": comments, "questions": questions}


@app.post("/api/me/profile")
async def me_profile(req: Request, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    b = await req.json(); s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    if b.get("role") != v["role"]: raise HTTPException(status_code=400, detail="Role mismatch.")
    if v["role"] == "student":
        sp = sp_by_uid(s, v["id"])
        if not sp: raise HTTPException(status_code=404, detail="Student profile missing.")
        if b.get("accountName"):
            base = "".join(ch for ch in str(b.get("accountName")) if ch.isalnum() or ch in {"_", "-"}) or "student"; an = base; i = 1
            while any(x["accountName"] == an and x["userId"] != v["id"] for x in s["student_profiles"]): an = f"{base}{i}"; i += 1
            sp["accountName"] = an
        if b.get("bio") is not None: sp["bio"] = b.get("bio")
        if b.get("gradeLevel"): sp["gradeLevel"] = b.get("gradeLevel")
        if b.get("system"): sp["system"] = b.get("system")
        if isinstance(b.get("coursesByGrade"), dict):
            cg = b["coursesByGrade"]; sp["courseHistory"] = {"G9": cg.get("G9", []), "G10": cg.get("G10", []), "G11": cg.get("G11", []), "G12": cg.get("G12", [])}
    else:
        tp = tp_by_uid(s, v["id"])
        if not tp: raise HTTPException(status_code=404, detail="Teacher profile missing.")
        if b.get("displayName"): tp["displayName"] = b.get("displayName")
        if b.get("department") is not None: tp["department"] = b.get("department")
        if b.get("subjectArea") is not None: tp["subjectArea"] = b.get("subjectArea")
        if b.get("shortBio") is not None: tp["bio"] = b.get("shortBio")
        if b.get("teachingStyle") is not None: tp["teachingStyle"] = b.get("teachingStyle")
    write_store(s)
    return {"ok": True}


@app.post("/api/preferences/language")
async def set_lang(req: Request, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    b = await req.json(); s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    v["language"] = "zh" if b.get("locale") == "zh" else "en"; v["updatedAt"] = now_iso(); write_store(s)
    return {"ok": True}

@app.get("/api/notifications")
def notifications(wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    rows = sorted([x for x in s["notifications"] if x["userId"] == v["id"]], key=lambda y: y["createdAt"], reverse=True)
    return {"items": [{"id": x["id"], "title": x["title"], "body": x["body"], "href": x.get("href") or "/", "read": bool(x.get("read"))} for x in rows], "unreadCount": sum(1 for x in rows if not x.get("read"))}


@app.post("/api/notifications")
def notif_read_all(wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    for x in s["notifications"]:
        if x["userId"] == v["id"]: x["read"] = True
    write_store(s)
    return {"ok": True}


@app.post("/api/notifications/{nid_}/read")
def notif_read_one(nid_: str, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    n = next((x for x in s["notifications"] if x["id"] == nid_ and x["userId"] == v["id"]), None)
    if not n: raise HTTPException(status_code=404, detail="Notification not found.")
    n["read"] = True; write_store(s)
    return {"ok": True}


@app.get("/api/teacher/dashboard")
def teacher_dashboard(wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    if v["role"] != "teacher": raise HTTPException(status_code=403, detail="Teacher access required.")
    tp = tp_by_uid(s, v["id"])
    if not tp: raise HTTPException(status_code=404, detail="Teacher profile not found.")
    qn = sum(1 for x in s["questions"] if x["targetType"] == "teacher" and x["targetId"] == tp["id"])
    cn = sum(1 for x in s["comments"] if x["targetType"] == "teacher" and x["targetId"] == tp["id"])
    pr = sum(1 for x in s["course_requests"] if x.get("status") == "PENDING" and (x.get("requesterUserId") == v["id"] or x.get("requesterEmail") == v["email"]))
    links = [l for l in s["teacher_courses"] if l["teacherId"] == tp["id"]]
    inc = []
    for l in links:
        c = c_by_id(s, l["courseId"])
        if c and (len((c.get("description") or "").strip()) < 10 or not (c.get("prerequisites") or "").strip()): inc.append({"courseId": c["id"], "courseName": c["name"], "slug": c["slug"]})
    rem = []
    if len((tp.get("bio") or "").strip()) < 10 or len((tp.get("teachingStyle") or "").strip()) < 10:
        rem.append({"id": nid(), "kind": "profile", "title": "Complete teacher profile", "description": "Add richer bio and teaching style details for students.", "href": "/me/profile"})
    for c in inc[:5]: rem.append({"id": nid(), "kind": "course-profile", "title": f"Complete {c['courseName']}", "description": "Add description and prerequisites.", "href": f"/courses/{c['slug']}#teacher-edit"})
    if pr > 0: rem.append({"id": nid(), "kind": "course-request", "title": "Pending course requests", "description": "Track the status of your submitted requests.", "href": "/teacher/dashboard"})
    return {"viewer": app_user(s, v), "dashboard": {"reminders": rem, "questionCount": qn, "commentCount": cn, "pendingCourseRequests": pr, "incompleteCourseProfiles": inc}}


@app.get("/api/admin/dashboard")
def admin_dashboard(wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    if v["role"] != "admin": raise HTTPException(status_code=403, detail="Admin access required.")
    ptu = [u for u in s["users"] if u["role"] == "teacher" and not u.get("teacherVerified")]
    teachers = [teacher_out(s, tp_by_uid(s, u["id"]), v) for u in ptu if tp_by_uid(s, u["id"])]
    logs = sorted(s["moderation_logs"], key=lambda x: x["createdAt"], reverse=True)[:10]
    return {"viewer": {"role": "admin"}, "dashboard": {"users": len(s["users"]), "pendingTeachers": len(ptu), "courseCount": len(s["courses"]), "recentLogs": [{"id": x["id"], "details": x.get("details", ""), "action": x.get("action", "") } for x in logs]}, "teachers": teachers}


@app.post("/api/admin/teachers/{teacher_id}/verify")
def admin_verify_teacher(teacher_id: str, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    if v["role"] != "admin": raise HTTPException(status_code=403, detail="Admin access required.")
    tp = tp_by_id(s, teacher_id)
    if not tp: raise HTTPException(status_code=404, detail="Teacher not found.")
    tu = u_by_id(s, tp["userId"])
    if not tu: raise HTTPException(status_code=404, detail="Teacher user not found.")
    tu["teacherVerified"] = True
    s["moderation_logs"].append({"id": nid(), "moderatorId": v["id"], "action": "VERIFY_TEACHER", "details": f"Verified teacher {tp.get('displayName','')}", "createdAt": now_iso()})
    notify(s, tu["id"], "Teacher verified", "Your teacher account has been verified.", "/teacher/dashboard")
    write_store(s)
    return {"ok": True}


@app.post("/api/admin/courses")
async def admin_create_course(req: Request, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    b = await req.json(); s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    if v["role"] != "admin": raise HTTPException(status_code=403, detail="Admin access required.")
    slug = (b.get("slug") or "").strip(); code = (b.get("code") or "").strip()
    if not slug or not code: raise HTTPException(status_code=400, detail="slug and code are required.")
    if any(c["slug"] == slug for c in s["courses"]): raise HTTPException(status_code=400, detail="Course slug already exists.")
    if any(c["code"] == code for c in s["courses"]): raise HTTPException(status_code=400, detail="Course code already exists.")
    c = {"id": nid(), "slug": slug, "code": code, "name": (b.get("name") or "").strip(), "subject": (b.get("subject") or "").strip(), "description": (b.get("description") or "").strip(), "prerequisites": (b.get("prerequisites") or "").strip() or None, "system": b.get("system") or "AP", "gradeLevels": b.get("gradeLevels") or ["G11", "G12"], "createdAt": now_iso(), "updatedAt": now_iso()}
    s["courses"].append(c)
    s["moderation_logs"].append({"id": nid(), "moderatorId": v["id"], "action": "CREATE_COURSE", "details": f"Created course {code}", "createdAt": now_iso()})
    write_store(s)
    return course_out(s, c, v)


@app.post("/api/course-management/{course_id}")
async def course_manage(course_id: str, req: Request, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    b = await req.json(); s = read_store(); v = current_user(s, wlselect_session)
    if not v: raise HTTPException(status_code=401, detail="Authentication required.")
    c = c_by_id(s, course_id)
    if not c: raise HTTPException(status_code=404, detail="Course not found.")
    if v["role"] == "teacher":
        tp = tp_by_uid(s, v["id"])
        if not tp: raise HTTPException(status_code=403, detail="Teacher profile missing.")
        if not any(l["teacherId"] == tp["id"] and l["courseId"] == course_id and l.get("canEdit", True) for l in s["teacher_courses"]):
            raise HTTPException(status_code=403, detail="You cannot edit this course.")
    elif v["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only teacher or admin can edit course.")
    c["name"] = (b.get("name") or c["name"]).strip(); c["code"] = (b.get("code") or c["code"]).strip(); c["subject"] = (b.get("subject") or c["subject"]).strip(); c["description"] = (b.get("description") or c.get("description", "")).strip(); c["prerequisites"] = ((b.get("prerequisites") or "").strip() or None); c["system"] = b.get("system") or c.get("system", "AP"); c["gradeLevels"] = b.get("gradeLevels") or c.get("gradeLevels", ["G11", "G12"]); c["updatedAt"] = now_iso()
    write_store(s)
    return course_out(s, c, v)


@app.post("/api/course-requests")
async def course_request(req: Request, wlselect_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME)):
    b = await req.json(); s = read_store(); v = current_user(s, wlselect_session)
    name = (b.get("name") or "").strip(); subject = (b.get("subject") or "").strip()
    if not name or not subject: raise HTTPException(status_code=400, detail="name and subject are required.")
    rem = (b.get("requesterEmail") or (v["email"] if v else None))
    if any(x["name"] == name and x["subject"] == subject and x.get("status") == "PENDING" and (x.get("requesterUserId") == (v["id"] if v else None) or x.get("requesterEmail") == rem) for x in s["course_requests"]):
        raise HTTPException(status_code=400, detail="A pending request already exists for this course.")
    r = {"id": nid(), "requesterUserId": v["id"] if v else None, "requesterName": b.get("requesterName"), "requesterEmail": rem, "name": name, "subject": subject, "system": b.get("system"), "gradeLevels": b.get("gradeLevels") or ["G11", "G12"], "notes": b.get("notes"), "status": "PENDING", "createdAt": now_iso(), "updatedAt": now_iso()}
    s["course_requests"].append(r)
    write_store(s)
    return {"ok": True, "id": r["id"], "status": r["status"]}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=4000, reload=True)

