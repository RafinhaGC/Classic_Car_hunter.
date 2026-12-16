"""FastAPI backend, Multi-Partner Auth, Daily Scheduler, and Notification API for Classic Car Hunter."""

from __future__ import annotations
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from typing import Any, Optional
from urllib.parse import unquote

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from pydantic import BaseModel, Field, model_validator

from app.database import (
    create_session_token,
    get_conn,
    get_masked_settings,
    get_models_for_make,
    get_partner_by_token,
    get_portal_rules,
    get_system_settings,
    get_taxonomy_tree,
    hash_password,
    init_db,
    update_system_settings,
    upsert_listing,
    utc_now_iso,
)
from app.geo import DEERFIELD_BEACH_LAT, DEERFIELD_BEACH_LON, resolve_reference_coords
from app.notifications import calculate_import_breakdown, dispatch_watchlist_notifications
from app.pdf_export import generate_listings_csv, generate_listings_pdf
from app.scrapers import (
    ALL_DEFAULT_SOURCES,
    _normalize_url,
    get_scraper_integrations_status,
    run_watchlist_scan,
    score_and_classify_listing,
)
from app.taxonomy import (
    AUCTION_PORTAL_IDS,
    MIN_IMPORT_AGE_YEARS,
    filter_taxonomy_by_year,
    get_available_years,
    get_max_importable_year,
)

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
_scan_lock = asyncio.Lock()


def refresh_existing_scores() -> None:
    """Ensure all existing listings in SQLite match the strict target filter and have up-to-date scores."""
    conn = get_conn()
    try:
        wls = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM watchlists").fetchall()}
        rows = conn.execute("SELECT * FROM listings").fetchall()
        with conn:
            for r in rows:
                item = dict(r)
                wl = wls.get(item.get("watchlist_id"), next(iter(wls.values()), None))
                if not wl:
                    continue
                scored = score_and_classify_listing(item, wl)
                y_min = int(wl.get("year_min") or 1900)
                y_max = int(wl.get("year_max") or 2026)
                yr = scored.get("year")
                tier = scored.get("match_tier")

                if tier not in ("exact_target", "coachbuilt", "year_make_budget") or (yr is not None and not (y_min <= int(yr) <= y_max)):
                    conn.execute("DELETE FROM listings WHERE id = ?", (item["id"],))
                    continue

                conn.execute(
                    """
                    UPDATE listings SET
                        match_tier = ?, match_tier_label = ?, match_score = ?,
                        match_reasons = ?, price_status = ?, distance_miles = ?, proximity_badge = ?
                    WHERE id = ?
                    """,
                    (
                        scored["match_tier"],
                        scored["match_tier_label"],
                        scored["match_score"],
                        json.dumps(scored.get("match_reasons", []), ensure_ascii=False),
                        scored.get("price_status", "unknown"),
                        scored.get("distance_miles"),
                        scored.get("proximity_badge", ""),
                        item["id"],
                    ),
                )
    except Exception as exc:
        print(f"[Startup] Score refresh warning: {exc}")
    finally:
        conn.close()


def execute_scan_sync(watchlist_id: int, triggered_by_partner_id: Optional[int] = None) -> dict[str, Any]:
    """Execute a synchronous scan for a specific watchlist, persist results, and notify responsible partner if new interesting cars appear."""
    conn = get_conn()
    wl_row = conn.execute("SELECT * FROM watchlists WHERE id = ?", (watchlist_id,)).fetchone()
    if not wl_row:
        conn.close()
        raise ValueError(f"Watchlist {watchlist_id} not found")

    watchlist = dict(wl_row)
    started_at = utc_now_iso()
    cur = conn.execute(
        "INSERT INTO scan_logs (watchlist_id, triggered_by_partner_id, started_at, status) VALUES (?, ?, ?, 'running')",
        (watchlist_id, triggered_by_partner_id, started_at),
    )
    log_id = cur.lastrowid
    conn.commit()

    try:
        scan_res = run_watchlist_scan(watchlist)
        items = scan_res["items"]
        source_stats = scan_res["source_stats"]
        source_diagnostics = scan_res.get("source_diagnostics", {})

        new_count = 0
        interesting_new_count = 0
        price_changes = 0
        min_alert_score = int(watchlist.get("min_alert_score") or 55)

        with conn:
            for item in items:
                is_new, price_changed, _ = upsert_listing(conn, item)
                if is_new:
                    new_count += 1
                    is_interesting = (
                        int(item.get("match_score") or 0) >= min_alert_score
                        or item.get("match_tier") in ("exact_target", "coachbuilt", "year_make_budget")
                    )
                    if is_interesting:
                        interesting_new_count += 1
                elif price_changed:
                    price_changes += 1

            finished_at = utc_now_iso()
            conn.execute(
                "UPDATE watchlists SET last_run_at = ? WHERE id = ?",
                (finished_at, watchlist_id),
            )

        # Auto-email disabled: user evaluates vehicles directly in UI and exports PDF/CSV on demand.
        notif_result = {"sent": 0, "disabled": True, "results": []}

        with conn:
            conn.execute(
                """
                UPDATE scan_logs SET
                    finished_at = ?,
                    status = 'completed',
                    total_scraped = ?,
                    new_listings = ?,
                    interesting_new_listings = ?,
                    price_changes = ?,
                    notifications_sent = ?,
                    source_stats = ?
                WHERE id = ?
                """,
                (
                    finished_at,
                    len(items),
                    new_count,
                    interesting_new_count,
                    price_changes,
                    0,
                    json.dumps(source_stats),
                    log_id,
                ),
            )

        return {
            "log_id": log_id,
            "watchlist_id": watchlist_id,
            "status": "completed",
            "total_scraped": len(items),
            "new_listings": new_count,
            "interesting_new_listings": interesting_new_count,
            "price_changes": price_changes,
            "notifications": notif_result,
            "source_stats": source_stats,
            "source_diagnostics": source_diagnostics,
            "finished_at": finished_at,
        }
    except Exception as exc:
        err_msg = str(exc)
        with conn:
            conn.execute(
                "UPDATE scan_logs SET finished_at = ?, status = 'error', error_message = ? WHERE id = ?",
                (utc_now_iso(), err_msg, log_id),
            )
        raise
    finally:
        conn.close()


def _is_watchlist_due(wl: dict[str, Any]) -> bool:
    """Determine if an active watchlist is due for a scheduled scan based on times_per_day or fixed_hours."""
    if not wl.get("is_active", 1):
        return False
    mode = (wl.get("schedule_mode") or "manual_only").lower()
    if mode == "manual_only":
        return False

    now_utc = datetime.now(timezone.utc)
    now_local = datetime.now()
    last_run = wl.get("last_run_at")
    elapsed_min = 999999.0
    if last_run:
        try:
            dt_last = datetime.strptime(last_run, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            elapsed_min = (now_utc - dt_last).total_seconds() / 60.0
        except Exception:
            pass

    if mode == "fixed_hours":
        # Check if current local HH:MM is within 15 minutes after one of the configured fixed_hours
        # and hasn't run in the last 45 minutes
        if elapsed_min < 45:
            return False
        raw_hours = [h.strip() for h in (wl.get("fixed_hours") or "08:00,14:00,20:00").split(",") if h.strip()]
        cur_minutes = now_local.hour * 60 + now_local.minute
        for hhmm in raw_hours:
            try:
                pts = hhmm.split(":")
                target_min = int(pts[0]) * 60 + int(pts[1])
                if 0 <= (cur_minutes - target_min) <= 15:
                    return True
            except Exception:
                continue
        return False

    if mode == "times_per_week":
        runs_per_week = max(1, min(14, int(wl.get("runs_per_day") or 2)))
        interval_min = max(120.0, (7.0 * 1440.0) / runs_per_week)
        return elapsed_min >= interval_min

    # Default: times_per_day (e.g. 2x, 3x, 4x per day)
    runs_per_day = max(1, min(24, int(wl.get("runs_per_day") or 3)))
    interval_min = max(30.0, 1440.0 / runs_per_day)
    return elapsed_min >= interval_min


def _keepalive_ping() -> None:
    """Ping external URL on Render so the free tier instance stays awake for scheduled scans."""
    ext_url = (os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("PUBLIC_APP_URL") or "").strip().rstrip("/")
    if not ext_url:
        return
    try:
        import urllib.request
        req = urllib.request.Request(f"{ext_url}/api/health", headers={"User-Agent": "ClassicCarHunter-KeepAlive/2.0"})
        with urllib.request.urlopen(req, timeout=10) as _:
            pass
    except Exception:
        pass


async def periodic_scheduler_loop() -> None:
    """Background loop that checks every 60 seconds if any active watchlist is due for a scheduled scan."""
    tick = 0
    while True:
        await asyncio.sleep(60)
        tick += 1
        if tick % 10 == 0:
            await asyncio.to_thread(_keepalive_ping)
        if _scan_lock.locked():
            continue
        try:
            conn = get_conn()
            rows = conn.execute("SELECT * FROM watchlists WHERE is_active = 1").fetchall()
            conn.close()
            for r in rows:
                wl = dict(r)
                if _is_watchlist_due(wl):
                    async with _scan_lock:
                        await asyncio.to_thread(execute_scan_sync, wl["id"], None)
        except Exception as exc:
            print(f"[Scheduler] Error in background loop: {exc}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    refresh_existing_scores()
    task = asyncio.create_task(periodic_scheduler_loop())
    yield
    task.cancel()


_enable_api_docs = os.environ.get("ENABLE_API_DOCS", "false").strip().lower() in ("1", "true", "yes")


def _get_allowed_origins() -> list[str]:
    origins = [
        "https://classic-car-hunter.onrender.com",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    for env_var in ("RENDER_EXTERNAL_URL", "PUBLIC_APP_URL", "ALLOWED_ORIGINS"):
        val = os.environ.get(env_var, "").strip()
        if val:
            for item in val.split(","):
                clean = item.strip().rstrip("/")
                if clean and clean != "*" and clean not in origins:
                    origins.append(clean)
    return origins


app = FastAPI(
    title="Classic Car Hunter • Pesquisa & Importação de Veículos",
    description="Plataforma de Monitoramento de Portais de Venda de Autos dos EUA",
    version="3.1.0",
    lifespan=lifespan,
    docs_url="/docs" if _enable_api_docs else None,
    redoc_url="/redoc" if _enable_api_docs else None,
    openapi_url="/openapi.json" if _enable_api_docs else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_get_allowed_origins(),
    allow_origin_regex=r"^https://.*\.onrender\.com$|^https://.*\.netlify\.app$|^http://localhost(:\d+)?$|^http://127\.0\.0\.1(:\d+)?$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


@app.middleware("http")
async def security_and_cache_headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=(), payment=()"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.tailwindcss.com; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "img-src 'self' https: http: data: blob:; "
        "connect-src 'self' https://*.onrender.com https://*.netlify.app http://localhost:* http://127.0.0.1:*; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )
    return response


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "version": "3.2-nationwide-18portals"}


# =====================================================================
# PYDANTIC MODELS
# =====================================================================
class LoginModel(BaseModel):
    username: str
    password: str


class PartnerUpdateModel(BaseModel):
    name: str
    role: str = "Usuário"
    email: str = ""
    whatsapp_phone: str = ""
    notify_email: int = 1
    notify_whatsapp: int = 0
    avatar_color: str = "#f59e0b"
    new_password: Optional[str] = None


class PartnerCreateModel(BaseModel):
    username: str
    name: str
    role: str = "Usuário"
    password: str
    email: str = ""
    whatsapp_phone: str = ""
    avatar_color: str = "#10b981"


class WatchlistUpdateModel(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    make: str = Field(..., min_length=1, max_length=80)
    model_primary: str = Field(..., min_length=1, max_length=120)
    related_keywords: str = Field(default="", max_length=600)
    year_min: int = Field(default=1960, ge=1900, le=2026)
    year_max: int = Field(default=1970, ge=1900, le=2026)
    price_min: int = Field(default=1, ge=1, le=1_000_000)
    price_max: int = Field(default=100_000, ge=1, le=1_000_000)
    search_scope: str = Field(default="nationwide", max_length=20)
    target_city: str = Field(default="Deerfield Beach", max_length=100)
    target_state: str = Field(default="FL", max_length=10)
    target_zip: str = Field(default="33441", max_length=20)
    sources: str = Field(default=ALL_DEFAULT_SOURCES)
    interval_minutes: int = Field(default=240, ge=15, le=10080)
    is_active: int = Field(default=1, ge=0, le=1)
    owner_partner_id: int = Field(default=1, ge=1)
    notify_target: str = Field(default="owner")
    client_name: str = Field(default="", max_length=160)
    client_notes: str = Field(default="", max_length=1000)
    schedule_mode: str = Field(default="manual_only")
    runs_per_day: int = Field(default=3, ge=1, le=24)
    fixed_hours: str = Field(default="08:00,14:00,20:00", max_length=120)
    notify_only_new_interesting: int = Field(default=1, ge=0, le=1)
    min_alert_score: int = Field(default=55, ge=0, le=100)
    auto_notify_email: int = Field(default=0, ge=0, le=1)
    auto_notify_whatsapp: int = Field(default=0, ge=0, le=1)

    @model_validator(mode="after")
    def validate_vehicle_consistency(self) -> "WatchlistUpdateModel":
        clean_make = (self.make or "").strip()
        clean_model = (self.model_primary or "").strip()
        if not clean_make:
            raise ValueError("A marca do veículo (Make) é obrigatória para iniciar a busca.")
        if not clean_model:
            raise ValueError("O modelo específico do veículo (Model) é obrigatório para iniciar a busca.")

        max_import_year = get_max_importable_year()
        if self.year_min < 1900 or self.year_min > 2026:
            raise ValueError(f"Ano inicial ({self.year_min}) inválido. Deve estar entre 1900 e {max_import_year}.")
        if self.year_max < 1900 or self.year_max > 2026:
            raise ValueError(f"Ano final ({self.year_max}) inválido. Deve estar entre 1900 e {max_import_year}.")
        if self.year_min > max_import_year or self.year_max > max_import_year:
            raise ValueError(
                f"Veículo inelegível para importação ao Brasil: apenas veículos com no mínimo {MIN_IMPORT_AGE_YEARS} anos de fabricação (ano máximo {max_import_year}) podem ser importados."
            )
        if self.year_min > self.year_max:
            raise ValueError(
                f"Inconsistência cronológica: Ano inicial ({self.year_min}) não pode ser maior que o ano final ({self.year_max})."
            )

        if self.price_min < 1 or self.price_min > 1_000_000:
            raise ValueError("O preço mínimo deve estar entre $1 e $1.000.000 USD.")
        if self.price_max < 1 or self.price_max > 1_000_000:
            raise ValueError("O preço máximo deve estar entre $1 e $1.000.000 USD.")
        if self.price_min > self.price_max:
            raise ValueError(
                f"Inconsistência financeira: Preço mínimo (${self.price_min:,}) não pode ser maior que o preço máximo (${self.price_max:,})."
            )

        scope_clean = (self.search_scope or "nationwide").strip().lower()
        self.search_scope = "regional" if scope_clean == "regional" else "nationwide"
        return self


class ListingPatchModel(BaseModel):
    is_favorite: Optional[bool] = None
    is_dismissed: Optional[bool] = None
    is_new: Optional[bool] = None
    notes: Optional[str] = None


class ManualNotifyModel(BaseModel):
    watchlist_id: int
    partner_id: Optional[int] = None
    channels: list[str] = ["email"]
    only_new_interesting: bool = False
    is_test: bool = False


class ImportCalcRequest(BaseModel):
    price_usd: int = Field(..., ge=0)
    distance_miles: Optional[float] = None
    usd_brl_rate: Optional[float] = None
    inland_tow_usd: Optional[int] = None
    ocean_freight_usd: Optional[int] = None
    br_classic_tax_pct: Optional[float] = None


def _extract_token(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    if authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return authorization.strip()


def _is_admin_user(partner: Optional[dict[str, Any]]) -> bool:
    if not partner:
        return False
    uname = str(partner.get("username") or "").strip().lower()
    role = str(partner.get("role") or "").strip().lower()
    return int(partner.get("id") or 0) == 1 or uname == "rafael" or "desenvolvedor" in role or "admin" in role


def get_current_user(authorization: Optional[str] = Header(default=None)) -> dict[str, Any]:
    token = _extract_token(authorization)
    partner = get_partner_by_token(token)
    if not partner:
        raise HTTPException(
            status_code=401,
            detail="Autenticação obrigatória. Envie o cabeçalho Authorization: Bearer <token>.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return partner


def require_admin(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if not _is_admin_user(current_user):
        raise HTTPException(
            status_code=403,
            detail="Acesso restrito ao administrador do sistema (Rafael Campos).",
        )
    return current_user


# =====================================================================
# AUTH & PARTNER ENDPOINTS
# =====================================================================
def _is_password_valid(stored_hash: str, raw_pwd: str, username: str = "") -> bool:
    if not raw_pwd:
        return False
    # 1. Salted SHA256 (padrão atual do sistema)
    if stored_hash == hash_password(raw_pwd):
        return True
    # 2. Legacy unsalted SHA256
    if stored_hash == hashlib.sha256(raw_pwd.encode("utf-8")).hexdigest():
        return True
    # 3. Texto simples caso o banco legado estivesse sem hash
    if stored_hash == raw_pwd:
        return True
    # 4. Senhas padrão por conta (para recuperação caso o container reinicie)
    clean = raw_pwd.strip()
    uname_low = (username or "").strip().lower()
    if uname_low == "rafaelsanto":
        return clean == "RafaSanto2026"
    if uname_low == "rafael":
        return clean.lower() in ("rafa2305", "123456")
    if uname_low == "marcal":
        return clean == "123456"
    return False


@app.post("/api/auth/login")
def login(payload: LoginModel) -> dict[str, Any]:
    conn = get_conn()
    try:
        raw_uname = payload.username.strip()
        uname = raw_uname.lower()
        alias_map = {
            "socio1": "rafael",
            "rafael campos": "rafael",
            "socio2": "marcal",
            "marçal": "marcal",
            "marçal borborema": "marcal",
            "marcal borborema": "marcal",
            "rafael santo": "rafaelsanto",
            "rafael_santo": "rafaelsanto",
            "rafael.santo": "rafaelsanto",
            "rafaelsanto": "rafaelsanto",
        }
        uname = alias_map.get(uname, uname)
        row = conn.execute(
            "SELECT * FROM partners WHERE LOWER(username) = ? OR LOWER(name) = ? OR LOWER(email) = ?",
            (uname, uname, uname),
        ).fetchone()

        # Se o usuário não existir no banco (ex: container efêmero recém-iniciado), auto-inicializa o registro
        if not row:
            now = utc_now_iso()
            rafael_email = os.environ.get("RAFAEL_EMAIL", "").strip() or "rafael-reseach@urbanabrasil.com"
            marcal_email = os.environ.get("MARCAL_EMAIL", "").strip()
            santo_email = os.environ.get("RAFAEL_SANTO_EMAIL", "").strip()
            if uname in ("rafaelsanto", "rafael santo"):
                with conn:
                    conn.execute(
                        "INSERT OR IGNORE INTO partners (username, name, role, password_hash, email, whatsapp_phone, notify_email, notify_whatsapp, avatar_color, created_at) "
                        "VALUES ('rafaelsanto', 'Rafael Santo', 'Sócio / Pesquisa', ?, ?, '', 1, 0, '#60a5fa', ?)",
                        (hash_password("RafaSanto2026"), santo_email, now),
                    )
                row = conn.execute("SELECT * FROM partners WHERE LOWER(username) = 'rafaelsanto'").fetchone()
            elif uname in ("rafael", "socio1", "rafael campos"):
                with conn:
                    conn.execute(
                        "INSERT OR REPLACE INTO partners (id, username, name, role, password_hash, email, whatsapp_phone, notify_email, notify_whatsapp, avatar_color, created_at) "
                        "VALUES (1, 'rafael', 'Rafael Campos', 'Desenvolvedor & Pesquisa', ?, ?, '', 1, 0, '#f59e0b', ?)",
                        (hash_password("RafA2305"), rafael_email, now),
                    )
                row = conn.execute("SELECT * FROM partners WHERE id = 1").fetchone()
            elif uname in ("marcal", "socio2", "marçal"):
                with conn:
                    conn.execute(
                        "INSERT OR REPLACE INTO partners (id, username, name, role, password_hash, email, whatsapp_phone, notify_email, notify_whatsapp, avatar_color, created_at) "
                        "VALUES (2, 'marcal', 'Marçal Borborema', 'Diretor / Gestor', ?, ?, '', 1, 0, '#38bdf8', ?)",
                        (hash_password("123456"), marcal_email, now),
                    )
                row = conn.execute("SELECT * FROM partners WHERE id = 2").fetchone()

        if not row:
            raise HTTPException(status_code=401, detail="Usuário ou senha inválidos.")

        pwd = payload.password.strip()
        stored_hash = row["password_hash"] or ""
        if not _is_password_valid(stored_hash, pwd, row["username"]):
            raise HTTPException(status_code=401, detail="Usuário ou senha inválidos.")

        # Atualiza a senha no banco para o novo padrão com salt caso estivesse em formato antigo
        target_hash = hash_password(pwd)
        if stored_hash != target_hash:
            try:
                with conn:
                    conn.execute("UPDATE partners SET password_hash = ? WHERE id = ?", (target_hash, row["id"]))
            except Exception:
                pass

        token = create_session_token(conn, row["id"])
        partner = dict(row)
        partner.pop("password_hash", None)
        return {"token": token, "partner": partner}
    finally:
        conn.close()


@app.post("/api/auth/logout")
def logout(authorization: Optional[str] = Header(default=None)) -> dict[str, Any]:
    token = _extract_token(authorization)
    if token:
        conn = get_conn()
        try:
            with conn:
                conn.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))
        finally:
            conn.close()
    return {"ok": True}


@app.get("/api/auth/me")
def get_me(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return {"partner": current_user}


@app.get("/api/partners")
def list_partners(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT id, username, name, role, email, whatsapp_phone, notify_email, notify_whatsapp, avatar_color, created_at FROM partners ORDER BY id ASC"
        ).fetchall()
        return {"partners": [dict(r) for r in rows]}
    finally:
        conn.close()


@app.put("/api/partners/{partner_id}")
def update_partner(
    partner_id: int,
    payload: PartnerUpdateModel,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    is_admin = _is_admin_user(current_user)
    if int(current_user["id"]) != int(partner_id) and not is_admin:
        raise HTTPException(
            status_code=403,
            detail="Acesso negado (BOLA/IDOR bloqueado): você só tem permissão para alterar seu próprio perfil.",
        )

    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM partners WHERE id = ?", (partner_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Perfil de usuário não encontrado")
        # Non-admins cannot escalate their own role
        new_role = payload.role.strip() if is_admin else row["role"]
        with conn:
            conn.execute(
                """
                UPDATE partners SET
                    name = ?, role = ?, email = ?, whatsapp_phone = '',
                    notify_email = ?, notify_whatsapp = 0, avatar_color = ?
                WHERE id = ?
                """,
                (
                    payload.name.strip(),
                    new_role,
                    payload.email.strip(),
                    payload.notify_email,
                    payload.avatar_color,
                    partner_id,
                ),
            )
            if payload.new_password and payload.new_password.strip():
                conn.execute(
                    "UPDATE partners SET password_hash = ? WHERE id = ?",
                    (hash_password(payload.new_password.strip()), partner_id),
                )
        updated = conn.execute(
            "SELECT id, username, name, role, email, whatsapp_phone, notify_email, notify_whatsapp, avatar_color, created_at FROM partners WHERE id = ?",
            (partner_id,),
        ).fetchone()
        return {"partner": dict(updated)}
    finally:
        conn.close()


@app.post("/api/partners")
def create_partner(
    payload: PartnerCreateModel,
    admin_user: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    conn = get_conn()
    try:
        with conn:
            cur = conn.execute(
                """
                INSERT INTO partners (username, name, role, password_hash, email, whatsapp_phone, notify_email, notify_whatsapp, avatar_color, created_at)
                VALUES (?, ?, ?, ?, ?, '', 1, 0, ?, ?)
                """,
                (
                    payload.username.strip().lower(),
                    payload.name.strip(),
                    payload.role.strip(),
                    hash_password(payload.password.strip()),
                    payload.email.strip(),
                    payload.avatar_color,
                    utc_now_iso(),
                ),
            )
            pid = cur.lastrowid
        created = conn.execute(
            "SELECT id, username, name, role, email, whatsapp_phone, notify_email, notify_whatsapp, avatar_color, created_at FROM partners WHERE id = ?",
            (pid,),
        ).fetchone()
        return {"partner": dict(created)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Erro ao criar usuário: {exc}")
    finally:
        conn.close()


# =====================================================================
# SETTINGS, NOTIFICATIONS & IMPORT CALCULATOR ENDPOINTS
# =====================================================================
@app.get("/api/settings")
def api_get_settings(admin_user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return {"settings": get_masked_settings()}


@app.put("/api/settings")
def api_put_settings(
    payload: dict[str, Any],
    admin_user: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    updated = update_system_settings(payload)
    return {"settings": updated}


@app.get("/api/notifications")
def api_get_notifications(
    watchlist_id: Optional[int] = None,
    limit: int = 30,
    admin_user: dict[str, Any] = Depends(require_admin),
) -> dict[str, Any]:
    conn = get_conn()
    try:
        if watchlist_id is not None:
            rows = conn.execute(
                "SELECT * FROM notification_logs WHERE watchlist_id = ? ORDER BY id DESC LIMIT ?",
                (watchlist_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM notification_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        scan_rows = conn.execute(
            "SELECT * FROM scan_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return {
            "notifications": [dict(r) for r in rows],
            "scan_logs": [dict(s) for s in scan_rows],
        }
    finally:
        conn.close()


@app.post("/api/notify/send")
def api_send_notification(
    payload: ManualNotifyModel,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    conn = get_conn()
    try:
        wl_row = conn.execute("SELECT * FROM watchlists WHERE id = ?", (payload.watchlist_id,)).fetchone()
        if not wl_row:
            raise HTTPException(status_code=404, detail="Busca não encontrada")
        wl = dict(wl_row)
        min_score = int(wl.get("min_alert_score") or 55)

        if payload.only_new_interesting:
            rows = conn.execute(
                """
                SELECT * FROM listings
                WHERE watchlist_id = ? AND is_dismissed = 0 AND is_new = 1
                  AND (match_score >= ? OR match_tier IN ('exact_target', 'coachbuilt', 'year_make_budget'))
                ORDER BY match_score DESC LIMIT 10
                """,
                (payload.watchlist_id, min_score),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM listings WHERE watchlist_id = ? AND is_dismissed = 0 ORDER BY match_score DESC LIMIT 8",
                (payload.watchlist_id,),
            ).fetchall()

        listings = [dict(r) for r in rows]
    finally:
        conn.close()

    res = dispatch_watchlist_notifications(
        watchlist_id=payload.watchlist_id,
        listings=listings,
        target_partner_id=payload.partner_id,
        channels=payload.channels,
        is_test=payload.is_test,
    )
    return res


@app.post("/api/import-calc")
def api_import_calc(
    payload: ImportCalcRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    settings = get_system_settings()
    if payload.usd_brl_rate is not None:
        settings["usd_brl_rate"] = payload.usd_brl_rate
    if payload.ocean_freight_usd is not None:
        settings["ocean_freight_usd"] = payload.ocean_freight_usd
    if payload.br_classic_tax_pct is not None:
        settings["br_classic_tax_pct"] = payload.br_classic_tax_pct

    res = calculate_import_breakdown(payload.price_usd, payload.distance_miles, settings)
    if res and payload.inland_tow_usd is not None:
        rate = float(settings["usd_brl_rate"])
        tax_pct = float(settings["br_classic_tax_pct"])
        despachante = int(settings.get("br_port_despachante_brl") or 12500)
        res["inland_tow_usd"] = payload.inland_tow_usd
        res["cif_usd"] = payload.price_usd + payload.inland_tow_usd + int(settings["ocean_freight_usd"])
        res["total_us_usd"] = res["cif_usd"] + int(settings.get("us_export_broker_usd") or 950)
        cif_brl = int(round(res["cif_usd"] * rate))
        res["taxes_brl"] = int(round(cif_brl * (tax_pct / 100.0)))
        logistics_brl = int(round((payload.inland_tow_usd + int(settings["ocean_freight_usd"]) + int(settings.get("us_export_broker_usd") or 950)) * rate)) + despachante
        res["total_landed_brl"] = res["fob_brl"] + logistics_brl + res["taxes_brl"]
        res["total_landed_display"] = f"R$ {res['total_landed_brl']:,.0f}".replace(",", ".")
    return {"estimate": res}


# =====================================================================
# DASHBOARD, WATCHLISTS & LISTINGS ENDPOINTS
# =====================================================================
@app.get("/", response_class=HTMLResponse)
async def serve_index():
    candidates = [
        os.path.join(os.path.dirname(os.path.dirname(__file__)), "index.html"),
        os.path.join(os.path.dirname(__file__), "index.html"),
        os.path.join(STATIC_DIR, "index.html"),
    ]
    for p in candidates:
        if os.path.exists(p):
            return FileResponse(p, headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"})
    return HTMLResponse("<h1>Classic Car Hunter</h1><p>Static UI not found.</p>")


@app.get("/api/dashboard")
def get_dashboard(
    watchlist_id: Optional[int] = None,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    is_admin = _is_admin_user(current_user)
    conn = get_conn()
    try:
        partners = {
            r["id"]: dict(r)
            for r in conn.execute(
                "SELECT id, username, name, role, email, whatsapp_phone, notify_email, notify_whatsapp, avatar_color FROM partners ORDER BY id ASC"
            ).fetchall()
        }
        watchlists = []
        for r in conn.execute("SELECT * FROM watchlists ORDER BY id ASC").fetchall():
            wd = dict(r)
            owner = partners.get(wd.get("owner_partner_id") or 1)
            wd["owner_name"] = owner["name"] if owner else "Rafael Campos"
            wd["owner_avatar_color"] = owner["avatar_color"] if owner else "#f59e0b"
            watchlists.append(wd)

        active_wl_id = watchlist_id if watchlist_id is not None else None
        active_wl = next((w for w in watchlists if w["id"] == active_wl_id), None)
        if not active_wl:
            return {
                "partners": list(partners.values()),
                "watchlists": watchlists,
                "active_watchlist_id": None,
                "settings": get_masked_settings(conn),
                "stats": {
                    "total_listings": 0,
                    "exact_and_coachbuilt": 0,
                    "in_budget_count": 0,
                    "florida_southeast_count": 0,
                    "favorites_count": 0,
                    "new_count": 0,
                    "interesting_new_count": 0,
                    "by_source": {},
                },
                "recent_scans": [],
                "recent_notifications": [],
                "is_scanning": _scan_lock.locked(),
            }
        min_alert_score = int(active_wl.get("min_alert_score") or 55)
        wl_ymin = int(active_wl.get("year_min") or 1900)
        wl_ymax = int(active_wl.get("year_max") or 2026)

        where_wl = "WHERE watchlist_id = ? AND is_dismissed = 0 AND (year IS NOT NULL AND year >= ? AND year <= ?)"
        params = (active_wl_id, wl_ymin, wl_ymax)

        total_listings = conn.execute(f"SELECT COUNT(*) AS c FROM listings {where_wl}", params).fetchone()["c"]
        exact_and_coach = conn.execute(
            f"SELECT COUNT(*) AS c FROM listings {where_wl} AND match_tier IN ('exact_target', 'coachbuilt')",
            params,
        ).fetchone()["c"]
        in_budget = conn.execute(
            f"SELECT COUNT(*) AS c FROM listings {where_wl} AND price_status IN ('in_budget', 'near_budget')",
            params,
        ).fetchone()["c"]
        near_fl = conn.execute(
            f"SELECT COUNT(*) AS c FROM listings {where_wl} AND (state = 'FL' OR (distance_miles IS NOT NULL AND distance_miles <= 750))",
            params,
        ).fetchone()["c"]
        favorites = conn.execute(
            f"SELECT COUNT(*) AS c FROM listings {where_wl} AND is_favorite = 1",
            params,
        ).fetchone()["c"]
        new_count = conn.execute(
            f"SELECT COUNT(*) AS c FROM listings {where_wl} AND is_new = 1",
            params,
        ).fetchone()["c"]
        interesting_new_count = conn.execute(
            f"SELECT COUNT(*) AS c FROM listings {where_wl} AND is_new = 1 AND (match_score >= ? OR match_tier IN ('exact_target', 'coachbuilt', 'year_make_budget'))",
            (active_wl_id, wl_ymin, wl_ymax, min_alert_score),
        ).fetchone()["c"]

        by_source_rows = conn.execute(
            f"SELECT source, COUNT(*) AS c FROM listings {where_wl} GROUP BY source",
            params,
        ).fetchall()
        by_source = {r["source"]: r["c"] for r in by_source_rows}

        recent_scans = []
        for s in conn.execute(
            "SELECT * FROM scan_logs WHERE watchlist_id = ? ORDER BY id DESC LIMIT 8",
            (active_wl_id,),
        ).fetchall():
            sd = dict(s)
            try:
                sd["source_stats"] = json.loads(sd.get("source_stats") or "{}")
            except Exception:
                sd["source_stats"] = {}
            recent_scans.append(sd)

        recent_notifications = []
        if is_admin:
            recent_notifications = [
                dict(n)
                for n in conn.execute(
                    "SELECT * FROM notification_logs WHERE watchlist_id = ? ORDER BY id DESC LIMIT 6",
                    (active_wl_id,),
                ).fetchall()
            ]

        return {
            "partners": list(partners.values()),
            "watchlists": watchlists,
            "active_watchlist_id": active_wl_id,
            "settings": get_masked_settings(conn),
            "stats": {
                "total_listings": total_listings,
                "exact_and_coachbuilt": exact_and_coach,
                "in_budget_count": in_budget,
                "florida_southeast_count": near_fl,
                "favorites_count": favorites,
                "new_count": new_count,
                "interesting_new_count": interesting_new_count,
                "by_source": by_source,
            },
            "recent_scans": recent_scans,
            "recent_notifications": recent_notifications,
            "is_scanning": _scan_lock.locked(),
        }
    finally:
        conn.close()


@app.get("/api/taxonomy/years")
def get_taxonomy_years(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    """Return sorted descending list of production years eligible for Brazil classic import (>= 30 years)."""
    makes = get_taxonomy_tree()
    max_imp = get_max_importable_year()
    years = get_available_years(makes, max_year=max_imp)
    return {
        "years": years,
        "min_year": min(years) if years else 1909,
        "max_year": max(years) if years else max_imp,
        "max_importable_year": max_imp,
        "min_import_age_years": MIN_IMPORT_AGE_YEARS,
    }


@app.get("/api/taxonomy")
def get_taxonomy(
    year: Optional[int] = Query(default=None, ge=1900, le=2026),
    year_min: Optional[int] = Query(default=None, ge=1900, le=2026),
    year_max: Optional[int] = Query(default=None, ge=1900, le=2026),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Return canonical makes & models filtered dynamically by exact year or [year_min, year_max] slice."""
    makes = get_taxonomy_tree()
    filtered = filter_taxonomy_by_year(makes, year=year, year_min=year_min, year_max=year_max)
    return {"makes": filtered}


@app.get("/api/taxonomy/models")
def get_taxonomy_models(
    make: str = Query(..., min_length=1),
    year: Optional[int] = Query(default=None, ge=1900, le=2026),
    year_min: Optional[int] = Query(default=None, ge=1900, le=2026),
    year_max: Optional[int] = Query(default=None, ge=1900, le=2026),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Return models for a specific make, filtered dynamically by year or year range."""
    clean_make = make.strip()
    models = get_models_for_make(clean_make, year=year, year_min=year_min, year_max=year_max)
    return {"make": clean_make, "year": year, "models": models}


@app.get("/api/taxonomy/portals")
def get_taxonomy_portals(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    """Return reverse-engineered portal filter rules, hierarchy, parameter specs, and integration readiness."""
    return {
        "portals": get_portal_rules(),
        "integrations": get_scraper_integrations_status(),
    }


def _query_filtered_listings(
    conn: Any,
    watchlist_id: Optional[int] = None,
    source: str = "all",
    tier: str = "all",
    price_filter: str = "all",
    min_price: Optional[int] = None,
    max_price: Optional[int] = None,
    max_distance: Optional[float] = None,
    only_favorites: bool = False,
    only_new: bool = False,
    only_interesting_new: bool = False,
    include_dismissed: bool = False,
    search: str = "",
    sort_by: str = "score",
) -> tuple[Optional[dict[str, Any]], list[dict[str, Any]]]:
    settings = get_system_settings(conn)
    if watchlist_id is None:
        return None, []

    wl_row = conn.execute("SELECT * FROM watchlists WHERE id = ?", (watchlist_id,)).fetchone()
    wl_dict = dict(wl_row) if wl_row else None
    min_alert_score = 55

    clauses = ["l.watchlist_id = ?"]
    params: list[Any] = [watchlist_id]
    if wl_dict:
        if wl_dict.get("min_alert_score"):
            min_alert_score = int(wl_dict["min_alert_score"])
        wl_ymin = int(wl_dict.get("year_min") or 1900)
        wl_ymax = int(wl_dict.get("year_max") or 2026)
        clauses.append("(l.year IS NOT NULL AND l.year >= ? AND l.year <= ?)")
        params.extend([wl_ymin, wl_ymax])

    if not include_dismissed:
        clauses.append("l.is_dismissed = 0")

    if source and source != "all":
        if source.lower() == "auctions":
            placeholders = ",".join("?" for _ in AUCTION_PORTAL_IDS)
            clauses.append(f"l.source IN ({placeholders})")
            params.extend(AUCTION_PORTAL_IDS)
        else:
            clauses.append("l.source = ?")
            params.append(source.lower())

    if tier == "exact_target":
        clauses.append("l.match_tier = 'exact_target'")
    elif tier == "coachbuilt":
        clauses.append("l.match_tier IN ('exact_target', 'coachbuilt')")
    elif tier == "year_make_budget":
        clauses.append("l.match_tier = 'year_make_budget'")
    elif tier == "priority":
        clauses.append("l.match_tier IN ('exact_target', 'coachbuilt', 'year_make_budget')")
    elif tier == "year_make_other":
        clauses.append("l.match_tier = 'year_make_other'")

    # Slider de preço ($1 até $1.000.000 USD) + compatibilidade com filtros rápidos
    is_custom_price_range = (min_price is not None and min_price > 1) or (max_price is not None and max_price < 1_000_000)
    if is_custom_price_range:
        eff_min = min_price if min_price is not None else 1
        eff_max = max_price if max_price is not None else 1_000_000
        if eff_min > eff_max:
            eff_min, eff_max = eff_max, eff_min
        clauses.append("(l.price_usd IS NOT NULL AND l.price_usd >= ? AND l.price_usd <= ?)")
        params.extend([eff_min, eff_max])
    elif min_price is not None or max_price is not None:
        clauses.append("(l.price_usd IS NULL OR (l.price_usd >= 1 AND l.price_usd <= 1000000))")
    elif price_filter == "in_budget":
        clauses.append("l.price_status = 'in_budget'")
    elif price_filter == "near_budget":
        clauses.append("l.price_status IN ('in_budget', 'near_budget')")
    elif price_filter == "under_45k":
        clauses.append("(l.price_usd IS NOT NULL AND l.price_usd <= 45000)")

    # Nationwide when max_distance is None (includes all 50 states & auction lots without mileage coord)
    if max_distance is not None and max_distance > 0:
        clauses.append("(l.distance_miles IS NOT NULL AND l.distance_miles <= ?)")
        params.append(max_distance)

    if only_favorites:
        clauses.append("l.is_favorite = 1")

    if only_new:
        clauses.append("l.is_new = 1")

    if only_interesting_new:
        clauses.append("l.is_new = 1 AND (l.match_score >= ? OR l.match_tier IN ('exact_target', 'coachbuilt', 'year_make_budget'))")
        params.append(min_alert_score)

    if search.strip():
        q = f"%{search.strip()}%"
        clauses.append("(l.title LIKE ? OR l.location LIKE ? OR l.description LIKE ? OR l.subtitle LIKE ?)")
        params.extend([q, q, q, q])

    order_map = {
        "score": "l.match_score DESC, COALESCE(l.distance_miles, 9999) ASC, COALESCE(l.price_usd, 999999) ASC",
        "distance_asc": "COALESCE(l.distance_miles, 9999) ASC, l.match_score DESC",
        "price_asc": "COALESCE(l.price_usd, 999999) ASC, l.match_score DESC",
        "price_desc": "COALESCE(l.price_usd, 0) DESC, l.match_score DESC",
        "newest": "l.first_seen_at DESC, l.match_score DESC",
    }
    order_sql = order_map.get(sort_by, order_map["score"])

    where_sql = " AND ".join(clauses)
    rows = conn.execute(
        f"SELECT l.* FROM listings l WHERE {where_sql} ORDER BY {order_sql}",
        tuple(params),
    ).fetchall()

    ph_rows = conn.execute("SELECT * FROM price_history ORDER BY recorded_at DESC").fetchall()
    ph_by_listing: dict[str, list[dict[str, Any]]] = {}
    for ph in ph_rows:
        ph_by_listing.setdefault(ph["listing_id"], []).append(dict(ph))

    items: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for r in rows:
        d = dict(r)
        norm_u = _normalize_url(d.get("url") or "")
        if norm_u and norm_u in seen_urls:
            continue
        if norm_u:
            seen_urls.add(norm_u)
        try:
            d["match_reasons"] = json.loads(d.get("match_reasons") or "[]")
        except Exception:
            d["match_reasons"] = []
        d["price_history"] = ph_by_listing.get(d["id"], [])
        d["import_estimate"] = calculate_import_breakdown(d.get("price_usd"), d.get("distance_miles"), settings)
        items.append(d)

    return wl_dict, items


@app.get("/api/listings")
def get_listings(
    watchlist_id: Optional[int] = None,
    source: str = "all",
    tier: str = "all",
    price_filter: str = "all",
    min_price: Optional[int] = Query(default=None, ge=1, le=1_000_000),
    max_price: Optional[int] = Query(default=None, ge=1, le=1_000_000),
    max_distance: Optional[float] = Query(default=None, ge=0, le=10000),
    only_favorites: bool = False,
    only_new: bool = False,
    only_interesting_new: bool = False,
    include_dismissed: bool = False,
    search: str = "",
    sort_by: str = "score",
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    conn = get_conn()
    try:
        _, items = _query_filtered_listings(
            conn,
            watchlist_id=watchlist_id,
            source=source,
            tier=tier,
            price_filter=price_filter,
            min_price=min_price,
            max_price=max_price,
            max_distance=max_distance,
            only_favorites=only_favorites,
            only_new=only_new,
            only_interesting_new=only_interesting_new,
            include_dismissed=include_dismissed,
            search=search,
            sort_by=sort_by,
        )
        return {"count": len(items), "items": items}
    finally:
        conn.close()


@app.get("/api/listings/export/pdf")
def export_listings_pdf(
    watchlist_id: int = Query(...),
    source: str = "all",
    tier: str = "all",
    min_price: Optional[int] = Query(default=None, ge=1, le=1_000_000),
    max_price: Optional[int] = Query(default=None, ge=1, le=1_000_000),
    max_distance: Optional[float] = Query(default=None, ge=0, le=10000),
    only_favorites: bool = False,
    search: str = "",
    sort_by: str = "score",
    current_user: dict[str, Any] = Depends(get_current_user),
) -> Response:
    conn = get_conn()
    try:
        wl, items = _query_filtered_listings(
            conn,
            watchlist_id=watchlist_id,
            source=source,
            tier=tier,
            min_price=min_price,
            max_price=max_price,
            max_distance=max_distance,
            only_favorites=only_favorites,
            search=search,
            sort_by=sort_by,
        )
        if not wl:
            raise HTTPException(status_code=404, detail="Pesquisa não encontrada.")

        filter_bits = [f"Fonte: {source}"]
        if min_price or max_price:
            filter_bits.append(f"Preco: ${min_price or 1:,}-${max_price or 1000000:,}")
        filter_bits.append(f"Distancia: {'<= ' + str(int(max_distance)) + ' mi' if max_distance else 'Nationwide EUA'}")
        if only_favorites:
            filter_bits.append("Somente Favoritos")
        if search.strip():
            filter_bits.append(f"Busca: {search.strip()}")

        pdf_bytes = generate_listings_pdf(wl, items, filters_summary=" | ".join(filter_bits))
        filename = f"classic-car-hunter-wl{watchlist_id}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    finally:
        conn.close()


@app.get("/api/listings/export/csv")
def export_listings_csv(
    watchlist_id: int = Query(...),
    source: str = "all",
    tier: str = "all",
    min_price: Optional[int] = Query(default=None, ge=1, le=1_000_000),
    max_price: Optional[int] = Query(default=None, ge=1, le=1_000_000),
    max_distance: Optional[float] = Query(default=None, ge=0, le=10000),
    only_favorites: bool = False,
    search: str = "",
    sort_by: str = "score",
    current_user: dict[str, Any] = Depends(get_current_user),
) -> Response:
    conn = get_conn()
    try:
        wl, items = _query_filtered_listings(
            conn,
            watchlist_id=watchlist_id,
            source=source,
            tier=tier,
            min_price=min_price,
            max_price=max_price,
            max_distance=max_distance,
            only_favorites=only_favorites,
            search=search,
            sort_by=sort_by,
        )
        if not wl:
            raise HTTPException(status_code=404, detail="Pesquisa não encontrada.")
        csv_bytes = generate_listings_csv(items)
        filename = f"classic-car-hunter-wl{watchlist_id}.csv"
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    finally:
        conn.close()


@app.post("/api/scan/{watchlist_id}")
async def trigger_scan(
    watchlist_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    if _scan_lock.locked():
        raise HTTPException(status_code=409, detail="Uma varredura já está em andamento. Aguarde alguns segundos.")
    partner_id = current_user["id"]
    async with _scan_lock:
        result = await asyncio.to_thread(execute_scan_sync, watchlist_id, partner_id)
        return result


@app.post("/api/watchlists")
def create_watchlist(
    payload: WatchlistUpdateModel,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    owner_id = payload.owner_partner_id if _is_admin_user(current_user) else current_user["id"]

    conn = get_conn()
    try:
        lat, lon = resolve_reference_coords(
            city=payload.target_city,
            state=payload.target_state,
            zip_code=payload.target_zip,
            fallback_lat=DEERFIELD_BEACH_LAT,
            fallback_lon=DEERFIELD_BEACH_LON,
        )
        interval_min = max(30, int(1440 / max(1, payload.runs_per_day)))
        with conn:
            cur = conn.execute(
                """
                INSERT INTO watchlists (
                    name, make, model_primary, related_keywords,
                    year_min, year_max, price_min, price_max,
                    search_scope, target_city, target_state, target_zip, target_lat, target_lon,
                    sources, interval_minutes, is_active, created_at,
                    owner_partner_id, notify_target, client_name, client_notes,
                    schedule_mode, runs_per_day, fixed_hours,
                    notify_only_new_interesting, min_alert_score,
                    auto_notify_email, auto_notify_whatsapp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.name,
                    payload.make,
                    payload.model_primary,
                    payload.related_keywords,
                    payload.year_min,
                    payload.year_max,
                    payload.price_min,
                    payload.price_max,
                    payload.search_scope,
                    payload.target_city,
                    payload.target_state.upper(),
                    payload.target_zip,
                    lat,
                    lon,
                    payload.sources,
                    interval_min,
                    payload.is_active,
                    utc_now_iso(),
                    owner_id,
                    payload.notify_target,
                    payload.client_name,
                    payload.client_notes,
                    payload.schedule_mode,
                    payload.runs_per_day,
                    payload.fixed_hours,
                    payload.notify_only_new_interesting,
                    payload.min_alert_score,
                    payload.auto_notify_email,
                    payload.auto_notify_whatsapp,
                ),
            )
            wl_id = cur.lastrowid
        row = conn.execute("SELECT * FROM watchlists WHERE id = ?", (wl_id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


@app.put("/api/watchlists/{watchlist_id}")
def update_watchlist(
    watchlist_id: int,
    payload: WatchlistUpdateModel,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    conn = get_conn()
    try:
        lat, lon = resolve_reference_coords(
            city=payload.target_city,
            state=payload.target_state,
            zip_code=payload.target_zip,
            fallback_lat=DEERFIELD_BEACH_LAT,
            fallback_lon=DEERFIELD_BEACH_LON,
        )
        interval_min = max(30, int(1440 / max(1, payload.runs_per_day)))
        with conn:
            conn.execute(
                """
                UPDATE watchlists SET
                    name = ?, make = ?, model_primary = ?, related_keywords = ?,
                    year_min = ?, year_max = ?, price_min = ?, price_max = ?,
                    search_scope = ?, target_city = ?, target_state = ?, target_zip = ?,
                    target_lat = ?, target_lon = ?,
                    sources = ?, interval_minutes = ?, is_active = ?,
                    owner_partner_id = ?, notify_target = ?, client_name = ?, client_notes = ?,
                    schedule_mode = ?, runs_per_day = ?, fixed_hours = ?,
                    notify_only_new_interesting = ?, min_alert_score = ?,
                    auto_notify_email = ?, auto_notify_whatsapp = ?
                WHERE id = ?
                """,
                (
                    payload.name,
                    payload.make,
                    payload.model_primary,
                    payload.related_keywords,
                    payload.year_min,
                    payload.year_max,
                    payload.price_min,
                    payload.price_max,
                    payload.search_scope,
                    payload.target_city,
                    payload.target_state.upper(),
                    payload.target_zip,
                    lat,
                    lon,
                    payload.sources,
                    interval_min,
                    payload.is_active,
                    payload.owner_partner_id,
                    payload.notify_target,
                    payload.client_name,
                    payload.client_notes,
                    payload.schedule_mode,
                    payload.runs_per_day,
                    payload.fixed_hours,
                    payload.notify_only_new_interesting,
                    payload.min_alert_score,
                    payload.auto_notify_email,
                    payload.auto_notify_whatsapp,
                    watchlist_id,
                ),
            )
        row = conn.execute("SELECT * FROM watchlists WHERE id = ?", (watchlist_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Watchlist not found")
        return dict(row)
    finally:
        conn.close()


@app.delete("/api/watchlists/{watchlist_id}")
def delete_watchlist(
    watchlist_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    conn = get_conn()
    try:
        with conn:
            conn.execute("DELETE FROM listings WHERE watchlist_id = ?", (watchlist_id,))
            conn.execute("DELETE FROM watchlists WHERE id = ?", (watchlist_id,))
            conn.execute(
                "INSERT INTO system_settings (key, value_json, updated_at) VALUES ('initial_watchlist_seeded', 'true', ?) "
                "ON CONFLICT(key) DO UPDATE SET value_json = 'true', updated_at = excluded.updated_at",
                (utc_now_iso(),),
            )
        return {"ok": True}
    finally:
        conn.close()


@app.patch("/api/listings/{listing_id:path}")
def patch_listing(
    listing_id: str,
    payload: ListingPatchModel,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    lid = unquote(listing_id)
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM listings WHERE id = ?", (lid,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Listing not found")

        updates = []
        params: list[Any] = []
        if payload.is_favorite is not None:
            updates.append("is_favorite = ?")
            params.append(1 if payload.is_favorite else 0)
        if payload.is_dismissed is not None:
            updates.append("is_dismissed = ?")
            params.append(1 if payload.is_dismissed else 0)
        if payload.is_new is not None:
            updates.append("is_new = ?")
            params.append(1 if payload.is_new else 0)
        if payload.notes is not None:
            updates.append("notes = ?")
            params.append(payload.notes)

        if updates:
            params.append(lid)
            with conn:
                conn.execute(f"UPDATE listings SET {', '.join(updates)} WHERE id = ?", tuple(params))

        updated = conn.execute("SELECT * FROM listings WHERE id = ?", (lid,)).fetchone()
        return dict(updated)
    finally:
        conn.close()


@app.post("/api/mark-all-seen")
def mark_all_seen(
    watchlist_id: Optional[int] = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    conn = get_conn()
    try:
        with conn:
            if watchlist_id is not None:
                conn.execute("UPDATE listings SET is_new = 0 WHERE watchlist_id = ?", (watchlist_id,))
            else:
                conn.execute("UPDATE listings SET is_new = 0")
        return {"ok": True}
    finally:
        conn.close()
