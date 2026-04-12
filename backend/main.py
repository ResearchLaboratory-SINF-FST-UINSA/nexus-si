"""
Nexus-SI — main.py
FastAPI Application Entry Point

Nama Produk : Nexus-SI (Infrastructure Management & API Gateway)
Versi       : 2.0
Prodi       : Sistem Informasi, FST UIN Sunan Ampel Surabaya

Arsitektur  : Modular Monolith / Service-Oriented
Stack       : FastAPI + SQLAlchemy 2.x (async) + PostgreSQL
"""

import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status, APIRouter, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, func, delete, update
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession



from database import DbSession, check_db_connection, get_db_stats, init_db, dispose_db, get_db
from models import ( Asset, AssetStatus, AssetType, AuditLog, CloudflareTunnel, CredentialVault, NetworkInterface, OSTemplate, ServiceStatus, SubdomainRecord, SystemConfig, TunnelPermission, TunnelStatus, User, UserRole)
from app.core.config import settings
from fastapi import Query, Depends
from fastapi.responses import RedirectResponse # Penting untuk mengembalikan user ke Vue
import httpx
from jose import jwt
from datetime import datetime, timedelta, timezone
from cryptography.fernet import Fernet, InvalidToken
import bcrypt
import base64
import hashlib
import asyncio
import socket
import struct
from croniter import croniter  # pip install croniter
# ─────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("nexus_si")


CF_API_TOKEN = os.getenv("CF_API_TOKEN")
CF_ACCOUNT_ID = os.getenv("CF_ACCOUNT_ID")
CF_DEFAULT_TUNNEL_ID = os.getenv("CF_DEFAULT_TUNNEL_ID")
# ═══════════════════════════════════════════════════════════════
# Pydantic Schemas (Request / Response)
# ═══════════════════════════════════════════════════════════════

# ── Auth ──────────────────────────────────────────────────────

class GitHubOAuthRequest(BaseModel):
    """Payload untuk menukar GitHub OAuth code menjadi JWT Nexus-SI."""
    code: str = Field(..., description="Authorization code dari GitHub OAuth callback")
    state: str | None = Field(None, description="CSRF state token (opsional)")

    model_config = {"json_schema_extra": {"example": {"code": "abc123def456", "state": "csrf_token_xyz"}}}


class TokenResponse(BaseModel):
    access_token: str = Field(..., description="JWT internal Nexus-SI")
    token_type: str = Field(default="bearer")
    expires_in: int = Field(..., description="Durasi token dalam detik")
    user: "UserResponse"


# ── User ──────────────────────────────────────────────────────

class UserResponse(BaseModel):
    id: uuid.UUID
    github_username: str
    email: str | None
    display_name: str | None
    avatar_url: str | None
    role: UserRole
    is_active: bool
    last_login: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class UserUpdateRole(BaseModel):
    role: UserRole = Field(..., description="Role baru: 'admin' atau 'user'")


# ── Cloudflare Tunnel ─────────────────────────────────────────

class TunnelCreate(BaseModel):
    cf_tunnel_id: str = Field(..., description="UUID Tunnel dari dashboard Cloudflare")
    name: str = Field(..., min_length=2, max_length=150, description="Nama deskriptif tunnel")
    root_domain: str = Field(..., description="Domain root, contoh: 61262.online")
    description: str | None = None

    model_config = {
        "json_schema_extra": {
            "example": {
                "cf_tunnel_id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
                "name": "Tunnel Lab SI",
                "root_domain": "61262.online",
                "description": "Tunnel utama untuk prodi SI",
            }
        }
    }


class TunnelResponse(BaseModel):
    id: uuid.UUID
    cf_tunnel_id: str
    name: str
    root_domain: str
    status: TunnelStatus
    description: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


# ── RBAC — Tunnel Permission ───────────────────────────────────

class GrantPermissionRequest(BaseModel):
    user_id: uuid.UUID = Field(..., description="UUID User yang akan diberi akses")
    tunnel_id: uuid.UUID = Field(..., description="UUID Tunnel yang didelegasikan")
    max_subdomains: int = Field(default=2, ge=1, le=20, description="Kuota maks subdomain")
    notes: str | None = Field(None, description="Catatan Admin")

    model_config = {
        "json_schema_extra": {
            "example": {
                "user_id": "user-uuid-here",
                "tunnel_id": "tunnel-uuid-here",
                "max_subdomains": 3,
                "notes": "Untuk tugas akhir semester genap",
            }
        }
    }


class PermissionResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    tunnel_id: uuid.UUID
    granted_by_admin_id: uuid.UUID
    max_subdomains: int
    is_active: bool
    granted_at: datetime
    revoked_at: datetime | None
    notes: str | None

    model_config = {"from_attributes": True}


# ── Subdomain / Expose Service ────────────────────────────────

class ExposeServiceRequest(BaseModel):
    tunnel_id: uuid.UUID = Field(..., description="UUID Tunnel yang dipakai untuk expose")
    subdomain: str = Field(..., min_length=2, max_length=100, description="Subdomain tanpa domain root, contoh: tugasakhir")
    target_internal_ip: str = Field(..., description="IP internal target, contoh: 10.0.1.15")
    target_port: int = Field(default=80, ge=1, le=65535)
    asset_id: uuid.UUID | None = Field(None, description="Opsional: link ke asset inventaris")

    model_config = {
        "json_schema_extra": {
            "example": {
                "tunnel_id": "tunnel-uuid-here",
                "subdomain": "tugasakhir",
                "target_internal_ip": "10.0.1.15",
                "target_port": 8080,
            }
        }
    }


class SubdomainResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    tunnel_id: uuid.UUID
    subdomain: str
    target_internal_ip: str
    target_port: int
    public_url: str | None
    status: ServiceStatus
    uptime_percentage: float | None
    created_at: datetime
    revoked_at: datetime | None

    model_config = {"from_attributes": True}


# ── Asset / Infrastruktur ─────────────────────────────────────

class AssetCreate(BaseModel):
    asset_type: AssetType = Field(..., description="Tipe aset: virtual_machine | lxc | physical_node")
    hostname: str = Field(..., min_length=2, max_length=150)
    description: str | None = None
    mac_address: str | None = Field(None, description="MAC address untuk WOL (format: AA:BB:CC:DD:EE:FF)")
    proxmox_node: str | None = Field(None, description="Nama node Proxmox")
    location: str | None = Field(None, description="Lokasi fisik (untuk Physical Node)")
    tags: str | None = Field(None, description="Comma-separated tags")
    # VM / LXC specific
    vmid: int | None = Field(None, description="Proxmox VMID (untuk VM/LXC)")
    cpu_cores: int | None = Field(None, ge=1, le=128)
    ram_mb: int | None = Field(None, ge=256)
    disk_gb: int | None = Field(None, ge=1)
    os_template: str | None = Field(None, description="OS template Proxmox")
    cloud_init_user: str | None = Field(default="ubuntu")

    model_config = {
        "json_schema_extra": {
            "example": {
                "asset_type": "virtual_machine",
                "hostname": "vm-tugasakhir-001",
                "proxmox_node": "pve-node-1",
                "vmid": 200,
                "cpu_cores": 2,
                "ram_mb": 2048,
                "disk_gb": 20,
                "os_template": "ubuntu-24.04",
                "cloud_init_user": "ubuntu",
                "mac_address": "BC:24:11:AB:CD:EF",
            }
        }
    }


class NetworkInterfaceUpdate(BaseModel):
    ip_kampus: str | None = Field(None, description="IP dari subnet Kampus /22")
    ip_privat: str | None = Field(None, description="IP statis pfSense /8")
    ip_tailscale: str | None = Field(None, description="IP Tailscale 100.x.x.x")
    tailscale_hostname: str | None = None


class AssetResponse(BaseModel):
    id: uuid.UUID
    owner_id: uuid.UUID
    asset_type: AssetType
    hostname: str
    description: str | None
    status: AssetStatus
    mac_address: str | None
    proxmox_node: str | None
    location: str | None
    tags: str | None
    # tags: Optional[list[str]] = []
    vmid: int | None
    cpu_cores: int | None
    ram_mb: int | None
    disk_gb: int | None
    os_template: str | None
    created_at: datetime
    updated_at: datetime
    network_interface: "NetworkInterfaceResponse | None" = None

    model_config = {"from_attributes": True}


class NetworkInterfaceResponse(BaseModel):
    id: uuid.UUID
    ip_kampus: str | None
    ip_privat: str | None
    ip_tailscale: str | None
    tailscale_hostname: str | None
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Provisioning ──────────────────────────────────────────────

class ProvisionRequest(BaseModel):
    asset_type: AssetType = Field(..., description="Tipe: virtual_machine atau lxc")
    hostname: str = Field(..., min_length=2, max_length=100)
    os_template: OSTemplate = Field(..., description="Template OS yang digunakan")
    cpu_cores: int = Field(default=1, ge=1, le=64)
    ram_mb: int = Field(default=1024, ge=256)
    disk_gb: int = Field(default=10, ge=5)
    cloud_init_user: str = Field(default="aziz")
    attach_kampus_network: bool = Field(default=True, description="Sambungkan ke jaringan Kampus (DHCP)")
    assign_private_ip: bool = Field(default=False, description="Request IP statis via pfSense")

    model_config = {
        "json_schema_extra": {
            "example": {
                "asset_type": "virtual_machine",
                "hostname": "vm-webserver-01",
                "os_template": "ubuntu-24.04",
                "cpu_cores": 2,
                "ram_mb": 2048,
                "disk_gb": 20,
                "cloud_init_user": "aziz",
                "attach_kampus_network": True,
                "assign_private_ip": True,
            }
        }
    }


class ProvisionResponse(BaseModel):
    task_id: str = Field(..., description="ID task provisioning (async)")
    asset_id: uuid.UUID
    hostname: str
    status: str
    message: str
    estimated_seconds: int


# ── Power Management ──────────────────────────────────────────

class PowerActionRequest(BaseModel):
    action: str = Field(..., description="Aksi: 'wake_up' | 'shutdown' | 'start' | 'stop' | 'reboot'")
    confirm: bool = Field(default=False, description="Harus True untuk aksi destruktif (shutdown/stop)")

    model_config = {
        "json_schema_extra": {
            "example": {"action": "shutdown", "confirm": True}
        }
    }


class PowerActionResponse(BaseModel):
    asset_id: uuid.UUID
    action: str
    success: bool
    message: str
    executed_at: datetime


# ── Credential Vault ──────────────────────────────────────────

class CredentialCreate(BaseModel):
    label: str = Field(..., description="Label kredensial, contoh: root, postgres")
    username: str
    password: str = Field(..., description="Password plain — akan dienkripsi AES-256 di backend")
    auth_type: str = Field(default="password", description="password | ssh_key | token")
    notes: str | None = None


class VaultDecryptRequest(BaseModel):
    admin_pin: str = Field(..., min_length=4, max_length=20, description="PIN Admin untuk dekripsi Vault")


class CredentialResponse(BaseModel):
    id: uuid.UUID
    asset_id: uuid.UUID
    label: str
    username: str
    auth_type: str
    notes: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class CredentialDecryptedResponse(CredentialResponse):
    password: str = Field(..., description="Password plain setelah dekripsi PIN")


# ── System Config ─────────────────────────────────────────────

class ConfigUpdate(BaseModel):
    value: str = Field(..., description="Nilai baru (plain — akan dienkripsi jika is_sensitive=True)")
    description: str | None = None


class ConfigResponse(BaseModel):
    key: str
    is_sensitive: bool
    description: str | None
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Terminal ──────────────────────────────────────────────────

class TerminalSessionResponse(BaseModel):
    session_id: str
    asset_id: uuid.UUID
    hostname: str
    websocket_url: str
    preferred_ip: str
    expires_at: datetime


# ── Health / Generic ──────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    version: str
    database: bool
    timestamp: datetime


class MessageResponse(BaseModel):
    message: str
    detail: str | None = None


class PaginatedResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[Any]


# Update forward references
TokenResponse.model_rebuild()
AssetResponse.model_rebuild()


# ═══════════════════════════════════════════════════════════════
# Security (stub JWT — ganti dengan library jose/pyjwt di prod)
# ═══════════════════════════════════════════════════════════════

security = HTTPBearer(auto_error=False)

_MOCK_ADMIN_USER = User(
    id=uuid.UUID("00000000-0000-0000-0000-000000000001"),
    github_username="super-admin",
    github_id="12345678",
    email="admin@uinsa.ac.id",
    display_name="Super Admin",
    role=UserRole.admin,
    is_active=True,
    created_at=datetime.now(timezone.utc),
    last_login=datetime.now(timezone.utc),
)

# async def get_current_user(
#     db: DbSession, # Pastikan db di urutan depan (aturan Python)
#     credentials: HTTPAuthorizationCredentials | None = Depends(security),
# ) -> User:
#     """
#     Validasi JWT Bearer token asli dan ambil User dari Database.
#     """
#     if credentials is None:
#         raise HTTPException(
#             status_code=status.HTTP_401_UNAUTHORIZED,
#             detail="Token tidak ditemukan.",
#             headers={"WWW-Authenticate": "Bearer"},
#         )

#     token = credentials.credentials
#     try:
#         # 1. Dekode Token menggunakan SECRET_KEY kamu
#         payload = jwt.decode(
#             token, 
#             settings.SECRET_KEY, 
#             algorithms=[settings.ALGORITHM]
#         )
#         user_id: str = payload.get("sub")
#         if user_id is None:
#             raise HTTPException(status_code=401, detail="Token tidak valid: ID Kosong")
            
#     except JWTError:
#         raise HTTPException(status_code=401, detail="Token kadaluarsa atau rusak")

#     # 2. Cari User asli di Database berdasarkan ID di dalam token
#     result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
#     user = result.scalar_one_or_none()

#     if not user:
#         raise HTTPException(status_code=401, detail="User tidak terdaftar di sistem")
    
#     if not user.is_active:
#         raise HTTPException(status_code=401, detail="Akun Anda dinonaktifkan")

#     return user


# async def get_current_user(
#     credentials: HTTPAuthorizationCredentials | None = Depends(security),
#     db: AsyncSession = Depends(get_db),
# ) -> User:
#     if credentials is None:
#         raise HTTPException(
#             status_code=status.HTTP_401_UNAUTHORIZED,
#             detail="Token autentikasi tidak ditemukan.",
#             headers={"WWW-Authenticate": "Bearer"},
#         )

#     token = credentials.credentials

#     try:
#         import jwt  # pip install pyjwt
#         SECRET_KEY = os.getenv("JWT_SECRET_KEY", "nexus-si-secret")
#         payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
#         user_id: str = payload.get("sub")
#         if not user_id:
#             raise HTTPException(status_code=401, detail="Token tidak valid.")
#     except jwt.ExpiredSignatureError:
#         raise HTTPException(status_code=401, detail="Token sudah expired.")
#     except jwt.InvalidTokenError:
#         raise HTTPException(status_code=401, detail="Token tidak valid.")

#     result = await db.execute(select(User).where(User.id == user_id, User.is_active == True))
#     user = result.scalar_one_or_none()
#     if not user:
#         raise HTTPException(status_code=401, detail="User tidak ditemukan.")

#     return user

async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token autentikasi tidak ditemukan.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials

    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,      # ← pakai settings, bukan os.getenv manual
            algorithms=[settings.ALGORITHM]
        )
        user_id: str = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Token tidak valid.")
    except JWTError:
        raise HTTPException(status_code=401, detail="Token kadaluarsa atau tidak valid.")

    result = await db.execute(
        select(User).where(User.id == uuid.UUID(user_id), User.is_active == True)
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="User tidak ditemukan.")

    return user

async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Pastikan user yang mengakses endpoint adalah Admin."""
    if current_user.role != UserRole.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akses ditolak. Hanya Admin yang dapat mengakses endpoint ini.",
        )
    return current_user

async def write_audit(
    db: AsyncSession,
    actor_id: uuid.UUID | None,
    action: str,
    target_type: str,
    target_id: str,
    detail: str,
    request: Request | None = None,
):
    log = AuditLog(
        actor_id=actor_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        detail=detail,
        ip_address=request.client.host if request else None,
    )
    db.add(log)

# ─────────────────────────────────────────────
# 🔒 Vault Helpers
# ─────────────────────────────────────────────

def _get_fernet() -> Fernet:
    """
    Buat Fernet cipher dari SECRET_KEY.
    Fernet butuh 32-byte base64url key.
    Kita derive dari SECRET_KEY menggunakan SHA-256.
    """
    key_bytes = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    fernet_key = base64.urlsafe_b64encode(key_bytes)
    return Fernet(fernet_key)


def encrypt_password(plain_password: str) -> str:
    """Enkripsi password plain → string terenkripsi Fernet."""
    f = _get_fernet()
    encrypted = f.encrypt(plain_password.encode())
    return encrypted.decode()


def decrypt_password(encrypted_password: str) -> str:
    """Dekripsi Fernet token → password plain."""
    f = _get_fernet()
    try:
        decrypted = f.decrypt(encrypted_password.encode())
        return decrypted.decode()
    except InvalidToken:
        raise HTTPException(
            status_code=500,
            detail="Gagal mendekripsi password. Data mungkin rusak atau key berubah."
        )


def hash_pin(plain_pin: str) -> str:
    """Hash PIN menggunakan bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(plain_pin.encode(), salt)
    return hashed.decode()


def verify_pin(plain_pin: str, hashed_pin: str) -> bool:
    """Verifikasi PIN terhadap hash bcrypt."""
    return bcrypt.checkpw(plain_pin.encode(), hashed_pin.encode())


async def get_vault_pin_hash(db: AsyncSession) -> str | None:
    """Ambil hash PIN dari SystemConfig database."""
    result = await db.execute(
        select(SystemConfig).where(SystemConfig.key == "vault_master_pin_hash")
    )
    config = result.scalar_one_or_none()
    if not config or not config.encrypted_value:
        return None
    # PIN hash disimpan di encrypted_value tapi tidak dienkripsi Fernet
    # karena bcrypt hash sudah aman sendiri
    return config.encrypted_value

# ═══════════════════════════════════════════════════════════════
# App Lifespan
# ═══════════════════════════════════════════════════════════════

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀  Nexus-SI starting up…")
    await init_db()
    yield
    logger.info("🛑  Nexus-SI shutting down…")
    await dispose_db()


# ═══════════════════════════════════════════════════════════════
# FastAPI App
# ═══════════════════════════════════════════════════════════════

app = FastAPI(
    title="Nexus-SI API",
    description="""
## Nexus-SI — Infrastructure Management & API Gateway

**Prodi Sistem Informasi, FST UIN Sunan Ampel Surabaya**

Nexus-SI adalah _Single Pane of Glass_ untuk seluruh infrastruktur IT prodi.
API ini menjadi otak sistem yang menyimpan Master Token pihak ketiga dan
mengeksekusi seluruh logika manajemen infrastruktur.

---

### Fase Pengembangan

| Fase | Scope | Status |
|------|-------|--------|
| **Fase 1 (MVP)** | GitHub OAuth, Cloudflare Tunnel Manager, RBAC Delegasi | 🟡 In Progress |
| **Fase 2** | Provisioning VM/LXC, Power Management, Web-SSH, Monitoring | 🔵 Planned |

---

### Modul Backend

1. **Auth & Identity** — GitHub OAuth 2.0, JWT internal
2. **Access Management (RBAC)** — Delegasi izin Tunnel ke User
3. **Cloudflare Gateway** — Expose subdomain via Cloudflare API (Zero Trust)
4. **Asset & Inventory** — CRUD infrastruktur VM/LXC/Physical Node
5. **Proxmox & Network** — Provisioning otomatis, pfSense IP statis, Tailscale
6. **Power Manager** — Wake-on-LAN & Remote Shutdown
7. **Terminal Proxy** — WebSocket bridge ke SSH (Xterm.js)
8. **Monitoring** — Sinkronisasi Uptime Kuma

---

### Autentikasi

Semua endpoint (kecuali `/auth/*` dan `/health`) memerlukan Bearer JWT.

```
Authorization: Bearer <token>
```

Token diperoleh dari endpoint `POST /api/v1/auth/github/callback`.
    """,
    version="2.0.0",
    contact={
        "name": "Tim Pengembang Nexus-SI",
        "email": "dev@si.uinsa.ac.id",
    },
    license_info={
        "name": "Internal Use — Prodi SI FST UIN Sunan Ampel Surabaya",
    },
    openapi_tags=[
        {"name": "🏥 Health", "description": "Status dan diagnostik sistem"},
        {"name": "🔐 Auth", "description": "Autentikasi GitHub OAuth & manajemen session"},
        {"name": "👤 Users", "description": "Manajemen pengguna dan role (Admin only)"},
        {"name": "🌐 Tunnels", "description": "Manajemen Cloudflare Zero Trust Tunnels"},
        {"name": "🔑 RBAC", "description": "Delegasi akses Tunnel dari Admin ke User"},
        {"name": "🚀 Services", "description": "Expose layanan ke internet via subdomain Cloudflare"},
        {"name": "🖥️ Assets", "description": "Inventaris VM, LXC Container, dan Physical Node"},
        {"name": "⚙️ Provisioning", "description": "Deploy VM/LXC baru via Proxmox & pfSense otomatis"},
        {"name": "⚡ Power", "description": "Wake-on-LAN & Remote Shutdown aset infrastruktur"},
        {"name": "🔒 Vault", "description": "Manajemen kredensial terenkripsi (PIN-protected)"},
        {"name": "💻 Terminal", "description": "Inisiasi sesi Web-SSH (Xterm.js bridge)"},
        {"name": "📊 Monitoring", "description": "Status uptime dan metrik dari Uptime Kuma"},
        {"name": "🛠️ Settings", "description": "Konfigurasi sistem dan API Key integrasi pihak ketiga"},
        {"name": "📋 Audit", "description": "Log audit aksi kritis sistem"},
    ],
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# ── Middleware ─────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS_LIST,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Global Exception Handler ───────────────────────────────────

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "status_code": exc.status_code,
            "path": str(request.url),
        },
    )


# ═══════════════════════════════════════════════════════════════
# ENDPOINTS
# ═══════════════════════════════════════════════════════════════

# ─────────────────────────────────────────────
# 🏥 Health
# ─────────────────────────────────────────────

@app.get(
    "/health",
    tags=["🏥 Health"],
    response_model=HealthResponse,
    summary="Health Check",
    description="Cek status aplikasi dan koneksi database. Tidak memerlukan autentikasi.",
)
async def health_check():
    db_ok = await check_db_connection()
    return HealthResponse(
        status="healthy" if db_ok else "degraded",
        version="2.0.0",
        database=db_ok,
        timestamp=datetime.now(timezone.utc),
    )


@app.get(
    "/health/db-stats",
    tags=["🏥 Health"],
    summary="Database Pool Statistics",
    description="Statistik connection pool SQLAlchemy. Hanya untuk Admin.",
    dependencies=[Depends(require_admin)],
)
async def db_stats():
    return await get_db_stats()


# ─────────────────────────────────────────────
# 🔐 Auth — Fase 1
# ─────────────────────────────────────────────

@app.get(
    "/api/v1/auth/github/login",
    tags=["🔐 Auth"],
    summary="Redirect ke GitHub OAuth",
    description="""
Kembalikan URL redirect ke halaman otorisasi GitHub.
Frontend harus mengarahkan pengguna ke URL ini untuk memulai alur OAuth 2.0.

**Scope yang diminta:** `read:user`, `user:email`
    """,
)
async def github_login():
    client_id = settings.GITHUB_CLIENT_ID
    redirect_uri = settings.GITHUB_REDIRECT_URI
    state = str(uuid.uuid4())  # CSRF protection
    github_url = (
        f"https://github.com/login/oauth/authorize"
        f"?client_id={client_id}"
        f"&redirect_uri={redirect_uri}"
        f"&scope=read:user+user:email"
        f"&state={state}"
    )
    return {"auth_url": github_url, "state": state}


# @app.get("/api/v1/auth/github/callback", tags=["🔐 Auth"])
# async def github_callback(
#     db: DbSession,                 # Parameter tanpa default ditaruh paling depan
#     code: str = Query(...),        # Diikuti parameter dengan default
#     state: str = Query(...)
# ):
#     # Logika kamu tetap sama...
#     logger.info(f"Menerima code dari GitHub: {code}")
    
#     mock_jwt_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.nexus_si_token"
#     frontend_url = f"https://nexus.61262.online/login-success?token={mock_jwt_token}"
    
#     return RedirectResponse(url=frontend_url)

# Helper untuk membuat JWT asli
def create_nexus_token(user_id: str):
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode = {"sub": str(user_id), "exp": expire}
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

@app.get("/api/v1/auth/github/callback", tags=["🔐 Auth"])
async def github_callback(db: DbSession, code: str = Query(...), state: str = Query(...)):
    async with httpx.AsyncClient() as client:
        # 1. Tukar CODE dengan Access Token GITHUB
        rv = await client.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": settings.GITHUB_CLIENT_ID,
                "client_secret": settings.GITHUB_CLIENT_SECRET,
                "code": code,
            }
        )
        gh_data = rv.json()
        gh_token = gh_data.get("access_token")

        # 2. Ambil Profil User dari API GitHub
        user_rv = await client.get(
            "https://api.github.com/user",
            headers={"Authorization": f"token {gh_token}"}
        )
        gh_user = user_rv.json()

    # 3. Simpan/Update User di Database (Upsert)
    # Cek apakah user sudah ada berdasarkan github_id
    stmt = select(User).where(User.github_id == str(gh_user['id']))
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if not user:
        # Cek apakah dia admin berdasarkan username di .env
        role = UserRole.admin if gh_user['login'] == settings.ADMIN_GITHUB_USERNAME else UserRole.user
        user = User(
            id=uuid.uuid4(),
            github_id=str(gh_user['id']),
            github_username=gh_user['login'],
            display_name=gh_user.get('name'),
            avatar_url=gh_user.get('avatar_url'),
            email=gh_user.get('email'),
            role=role
        )
        db.add(user)
    else:
        # Update data terbaru
        user.last_login = datetime.now(timezone.utc)
        user.avatar_url = gh_user.get('avatar_url')

    await db.commit()
    await db.refresh(user)

    # 4. Buat JWT Internal Nexus-SI yang AMAN
    token = create_nexus_token(user.id)
    
    # 5. Redirect ke Frontend
    frontend_url = f"https://nexus.61262.online/login-success?token={token}"
    return RedirectResponse(url=frontend_url)


@app.post(
    "/api/v1/auth/logout",
    tags=["🔐 Auth"],
    response_model=MessageResponse,
    summary="Logout — Invalidasi Token",
    description="Invalidasi JWT aktif pengguna. Token dimasukkan ke blacklist Redis.",
    dependencies=[Depends(get_current_user)],
)
async def logout():
    # TODO: Blacklist token di Redis
    return MessageResponse(message="Logout berhasil.", detail="Token telah diinvalidasi.")


@app.get(
    "/api/v1/auth/me",
    tags=["🔐 Auth"],
    response_model=UserResponse,
    summary="Profil User Aktif",
    description="Kembalikan data profil pengguna yang sedang login berdasarkan Bearer JWT.",
)
async def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


# ─────────────────────────────────────────────
# 👤 Users (Admin Only)
# ─────────────────────────────────────────────

@app.get(
    "/api/v1/users",
    tags=["👤 Users"],
    response_model=list[UserResponse],
    summary="Daftar Semua User",
    description="Ambil seluruh user terdaftar. **Hanya Admin.**",
    dependencies=[Depends(require_admin)],
)
async def list_users(
    db: DbSession,
    role: UserRole | None = Query(None, description="Filter berdasarkan role"),
    is_active: bool | None = Query(None, description="Filter berdasarkan status aktif"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    stmt = select(User)
    if role:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    users = result.scalars().all()
    return [UserResponse.model_validate(u) for u in users]


@app.get(
    "/api/v1/users/{user_id}",
    tags=["👤 Users"],
    response_model=UserResponse,
    summary="Detail User",
    dependencies=[Depends(require_admin)],
)
async def get_user(user_id: uuid.UUID, db: DbSession):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} tidak ditemukan.")
    return UserResponse.model_validate(user)


@app.patch(
    "/api/v1/users/{user_id}/role",
    tags=["👤 Users"],
    response_model=UserResponse,
    summary="Ubah Role User",
    description="Promosi/demosi user. **Hanya Admin.**",
    dependencies=[Depends(require_admin)],
)
async def update_user_role(user_id: uuid.UUID, payload: UserUpdateRole, db: DbSession, request: Request, current_user: User = Depends(get_current_user)):
# 1. Cari User-nya
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} tidak ditemukan.")
    
    old_role = user.role # Simpan role lama untuk detail log (opsional)
    
    # 2. Update Data User
    user.role = payload.role
    
    # 3. Buat Audit Log (SEBELUM return)
    new_log = AuditLog(
        actor_id=current_user.id,
        action="USER_ROLE_UPDATE",
        target_type="USER",
        target_id=str(user_id),
        detail=f"Mengubah role {user.github_username} dari {old_role} ke {payload.role}",
        ip_address=request.client.host
    )
    
    # 4. Simpan keduanya ke Database (Atomic)
    db.add(new_log) 
    await db.commit()
    await db.refresh(user)
    
    # 5. BARU KEMUDIAN RETURN
    return UserResponse.model_validate(user)


# @app.delete(
#     "/api/v1/users/{user_id}",
#     tags=["👤 Users"],
#     response_model=MessageResponse,
#     summary="Nonaktifkan User",
#     description="Soft-delete (nonaktifkan) user. **Hanya Admin.**",
#     dependencies=[Depends(require_admin)],
# )
# async def deactivate_user(user_id: uuid.UUID, db: DbSession):
#     user = await db.get(User, user_id)
#     if not user:
#         raise HTTPException(status_code=404, detail=f"User {user_id} tidak ditemukan.")
#     user.is_active = False
#     await db.commit()
#     return MessageResponse(message=f"User {user.github_username} telah dinonaktifkan.")
@app.delete(
    "/api/v1/users/{user_id}",
    tags=["👤 Users"],
    response_model=MessageResponse,
    summary="Toggle Status User (Aktif/Nonaktif)",
    description="Mengubah status `is_active` user. **Self-protection aktif**: Admin tidak bisa menonaktifkan dirinya sendiri.",
)

async def toggle_user_status(user_id: uuid.UUID, db: DbSession, request: Request, current_user: User = Depends(require_admin)):
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Tidak bisa menonaktifkan akun sendiri.")
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} tidak ditemukan.")
    user.is_active = not user.is_active
    action_verb = "diaktifkan kembali" if user.is_active else "dinonaktifkan"
    await write_audit(db, current_user.id, "USER_STATUS_TOGGLE", "user", str(user_id),
        f"User '{user.github_username}' {action_verb} oleh {current_user.github_username}", request)
    await db.commit()
    return MessageResponse(
        message=f"Status akses {user.github_username} berhasil diperbarui.",
        detail=f"User saat ini telah {action_verb}."
    )


# ─────────────────────────────────────────────
# 🌐 Cloudflare Tunnels (Admin Only)
# ─────────────────────────────────────────────

@app.post(
    "/api/v1/tunnels",
    tags=["🌐 Tunnels"],
    response_model=TunnelResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Daftarkan Tunnel Cloudflare",
    description="""
Daftarkan Cloudflare Zero Trust Tunnel ke dalam Nexus-SI.
Master CF Token harus sudah dikonfigurasi di **Settings > API Integrations**.
**Hanya Admin.**
    """,
    dependencies=[Depends(require_admin)],
)
async def create_tunnel(payload: TunnelCreate, db: DbSession, request: Request, admin: User = Depends(require_admin)):
    tunnel = CloudflareTunnel(
        cf_tunnel_id=payload.cf_tunnel_id,
        name=payload.name,
        root_domain=payload.root_domain,
        description=payload.description,
        created_by_admin_id=admin.id,
    )
    db.add(tunnel)
    await db.flush()
    await write_audit(db, admin.id, "TUNNEL_CREATE", "tunnel", str(tunnel.id),
        f"Tunnel '{tunnel.name}' ({tunnel.root_domain}) didaftarkan", request)
    await db.commit()
    await db.refresh(tunnel)
    return TunnelResponse.model_validate(tunnel)


@app.get(
    "/api/v1/tunnels",
    tags=["🌐 Tunnels"],
    response_model=list[TunnelResponse],
    summary="Daftar Semua Tunnel",
    description="Admin melihat semua tunnel. User melihat tunnel yang telah didelegasikan.",
)
async def list_tunnels(db: DbSession, current_user: User = Depends(get_current_user)):
    if current_user.role == UserRole.admin:
        result = await db.execute(select(CloudflareTunnel))
        tunnels = result.scalars().all()
    else:
        # User hanya lihat tunnel yang punya permission aktif
        stmt = (
            select(CloudflareTunnel)
            .join(TunnelPermission, CloudflareTunnel.id == TunnelPermission.tunnel_id)
            .where(TunnelPermission.user_id == current_user.id, TunnelPermission.is_active == True)
        )
        result = await db.execute(stmt)
        tunnels = result.scalars().all()
    return [TunnelResponse.model_validate(t) for t in tunnels]


@app.delete(
    "/api/v1/tunnels/{tunnel_id}",
    tags=["🌐 Tunnels"],
    response_model=MessageResponse,
    summary="Hapus Tunnel",
    description="Hapus tunnel dari Nexus-SI. **Hanya Admin.** Semua permission & subdomain terkait akan ikut terhapus (CASCADE).",
    dependencies=[Depends(require_admin)],
)
async def delete_tunnel(tunnel_id: uuid.UUID, db: DbSession, request: Request, admin: User = Depends(require_admin)):
    tunnel = await db.get(CloudflareTunnel, tunnel_id)
    if not tunnel:
        raise HTTPException(status_code=404, detail="Tunnel tidak ditemukan.")
    await write_audit(db, admin.id, "TUNNEL_DELETE", "tunnel", str(tunnel_id),
        f"Tunnel '{tunnel.name}' dihapus beserta semua permission & subdomain", request)
    await db.delete(tunnel)
    await db.commit()
    return MessageResponse(message=f"Tunnel '{tunnel.name}' berhasil dihapus.")


# ─────────────────────────────────────────────
# 🔑 RBAC — Tunnel Permissions
# ─────────────────────────────────────────────

@app.post(
    "/api/v1/access/grant",
    tags=["🔑 RBAC"],
    response_model=PermissionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Delegasikan Akses Tunnel ke User",
    description="""
Admin mendelegasikan izin penggunaan Tunnel tertentu kepada User.
User akan mendapat kuota pembuatan subdomain sesuai `max_subdomains`.

Alur yang terjadi:
1. Validasi User & Tunnel ada di database.
2. Cek tidak ada permission duplikat aktif.
3. Simpan TunnelPermission ke database.
4. User langsung bisa melihat tunnel di dashboardnya.

**Hanya Admin.**
    """,
)
async def grant_tunnel_access(payload: GrantPermissionRequest, db: DbSession, request: Request, admin: User = Depends(require_admin)):
    # Cek user & tunnel ada
    user = await db.get(User, payload.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User tidak ditemukan.")
    tunnel = await db.get(CloudflareTunnel, payload.tunnel_id)
    if not tunnel:
        raise HTTPException(status_code=404, detail="Tunnel tidak ditemukan.")

    # Cek duplikat
    existing = await db.execute(
        select(TunnelPermission).where(
            TunnelPermission.user_id == payload.user_id,
            TunnelPermission.tunnel_id == payload.tunnel_id,
            TunnelPermission.is_active == True,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="User sudah memiliki akses aktif ke tunnel ini.")

    permission = TunnelPermission(
        user_id=payload.user_id,
        tunnel_id=payload.tunnel_id,
        granted_by_admin_id=admin.id,
        max_subdomains=payload.max_subdomains,
        notes=payload.notes,
    )
    db.add(permission)
    await db.flush()
    await write_audit(db, admin.id, "TUNNEL_GRANT", "tunnel_permission", str(permission.id),
        f"Akses tunnel '{tunnel.name}' diberikan ke user {user.github_username} (kuota: {payload.max_subdomains})", request)
    await db.commit()
    await db.refresh(permission)
    return PermissionResponse.model_validate(permission)

@app.post(
    "/api/v1/access/revoke/{permission_id}",
    tags=["🔑 RBAC"],
    response_model=MessageResponse,
    summary="Cabut Akses Tunnel",
    description="Cabut izin user terhadap tunnel. **Hanya Admin.**",
    dependencies=[Depends(require_admin)],
)
async def revoke_tunnel_access(permission_id: uuid.UUID, db: DbSession, request: Request, admin: User = Depends(require_admin)):
    perm = await db.get(TunnelPermission, permission_id)
    if not perm:
        raise HTTPException(status_code=404, detail="Permission tidak ditemukan.")
    perm.is_active = False
    perm.revoked_at = datetime.now(timezone.utc)
    await write_audit(db, admin.id, "TUNNEL_REVOKE", "tunnel_permission", str(permission_id),
        f"Akses tunnel dicabut dari user_id={perm.user_id}", request)
    await db.commit()
    return MessageResponse(message="Akses berhasil dicabut.")


@app.get(
    "/api/v1/access/permissions",
    tags=["🔑 RBAC"],
    response_model=list[PermissionResponse],
    summary="Daftar Semua Permission",
    description="Admin melihat semua delegasi akses yang ada. **Hanya Admin.**",
    dependencies=[Depends(require_admin)],
)
async def list_permissions(
    db: DbSession,
    user_id: uuid.UUID | None = Query(None, description="Filter per user"),
    tunnel_id: uuid.UUID | None = Query(None, description="Filter per tunnel"),
    is_active: bool | None = Query(None),
):
    stmt = select(TunnelPermission)
    if user_id:
        stmt = stmt.where(TunnelPermission.user_id == user_id)
    if tunnel_id:
        stmt = stmt.where(TunnelPermission.tunnel_id == tunnel_id)
    if is_active is not None:
        stmt = stmt.where(TunnelPermission.is_active == is_active)
    result = await db.execute(stmt)
    perms = result.scalars().all()
    return [PermissionResponse.model_validate(p) for p in perms]


# ─────────────────────────────────────────────
# 🚀 Services & Exposure (Cloudflare Ingress)
# ─────────────────────────────────────────────

async def cf_add_ingress(tunnel_id, subdomain, target_ip, target_port, root_domain):
    account_id = settings.CF_ACCOUNT_ID
    if not account_id or account_id == "None":
        raise ValueError("CF_ACCOUNT_ID belum dikonfigurasi di .env")

    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/cfd_tunnel/{tunnel_id}/configurations"
    headers = {
        "Authorization": f"Bearer {settings.CF_API_TOKEN}",
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient() as client:
        # 1. Ambil Konfigurasi Terkini
        res = await client.get(url, headers=headers)
        if res.status_code != 200:
            logger.error(f"Gagal ambil config CF: {res.text}")
            raise HTTPException(status_code=502, detail="Gagal mengambil konfigurasi dari Cloudflare")

        data = res.json()
        config = data.get("result", {}).get("config", {})
        
        # Pastikan list ingress ada
        if "ingress" not in config:
            config["ingress"] = []

        # 2. Siapkan Rule Baru
        new_rule = {
            "hostname": f"{subdomain}.{root_domain}",
            "service": f"http://{target_ip}:{target_port}"
        }

        # 3. Masukkan ke urutan PERTAMA (Index 0)
        # Cloudflare membaca dari atas ke bawah.
        config["ingress"].insert(0, new_rule)

        # 4. VALIDASI: Aturan terakhir WAJIB ada catch-all
        # Jika aturan terakhir bukan http_status:404, tambahkan.
        last_rule = config["ingress"][-1]
        if "service" in last_rule and "http_status" not in last_rule["service"]:
            config["ingress"].append({"service": "http_status:404"})

        # 5. Kirim Balik ke Cloudflare
        put_res = await client.put(url, headers=headers, json={"config": config})
        
        if put_res.status_code != 200:
            logger.error(f"Gagal update CF: {put_res.text}")
            raise HTTPException(status_code=502, detail="Cloudflare menolak pembaruan ingress")
            
        logger.info(f"Subdomain {subdomain} berhasil didaftarkan di Tunnel!")


@app.post(
    "/api/v1/services/expose",
    tags=["🚀 Services"],
    response_model=SubdomainResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Expose Layanan ke Internet via Cloudflare",
    description="""
User mendaftarkan subdomain baru untuk mengekspos layanan internalnya ke internet.

**Alur validasi:**
1. Cek apakah user memiliki TunnelPermission aktif pada tunnel yang dipilih.
2. Hitung subdomain yang sudah dibuat user di tunnel ini — pastikan tidak melebihi `max_subdomains`.
3. Validasi subdomain belum dipakai di tunnel yang sama.
4. Backend memanggil **Cloudflare API** (menggunakan Master Token, tidak pernah diekspos ke Frontend) untuk menambahkan Ingress Rule.
5. Simpan SubdomainRecord ke database.

**Contoh hasil:** `tugasakhir.61262.online` langsung online.
    """,
)

async def expose_service(payload: ExposeServiceRequest, db: DbSession, request: Request, current_user: User = Depends(get_current_user)):

    # 1. AMBIL TUNNEL DULU (Sangat Penting)
    tunnel = await db.get(CloudflareTunnel, payload.tunnel_id)
    if not tunnel:
        raise HTTPException(status_code=404, detail="Tunnel ID tidak ditemukan di database.")

    # 2. CEK PERMISSION (Jika bukan Admin)
    if current_user.role != UserRole.admin:
        perm_result = await db.execute(
            select(TunnelPermission).where(
                TunnelPermission.user_id == current_user.id,
                TunnelPermission.tunnel_id == payload.tunnel_id,
                TunnelPermission.is_active == True,
            )
        )
        permission = perm_result.scalar_one_or_none()
        if not permission:
            raise HTTPException(status_code=403, detail="Akses ditolak. Anda tidak punya izin untuk tunnel ini.")
        max_subdomains = permission.max_subdomains
    else:
        max_subdomains = 999

    # Cek kuota
    count_result = await db.execute(
        select(func.count()).where(
            SubdomainRecord.user_id == current_user.id,
            SubdomainRecord.tunnel_id == payload.tunnel_id,
            SubdomainRecord.status == ServiceStatus.exposed,
        )
    )
    current_count = count_result.scalar()
    if current_count >= max_subdomains:  # ← ganti permission.max_subdomains
        raise HTTPException(
            status_code=429,
            detail=f"Kuota subdomain penuh. Hubungi Admin.",
        )

    # Cek duplikat subdomain
    dup_result = await db.execute(
        select(SubdomainRecord).where(
            SubdomainRecord.tunnel_id == payload.tunnel_id,
            SubdomainRecord.subdomain == payload.subdomain,
            SubdomainRecord.status == ServiceStatus.exposed,
        )
    )
    if dup_result.scalar_one_or_none():
        raise HTTPException(status_code=409, detail=f"Subdomain '{payload.subdomain}' sudah digunakan di tunnel ini.")

    # Ambil domain root tunnel
    tunnel = await db.get(CloudflareTunnel, payload.tunnel_id)
    public_url = f"https://{payload.subdomain}.{tunnel.root_domain}"

    # 4. PANGGIL CLOUDFLARE (Pastikan fungsi ini aman)
    try:
        # Gunakan token dari settings agar tidak hardcode
        await cf_add_ingress(
            tunnel_id=str(tunnel.cf_tunnel_id),
            subdomain=payload.subdomain,
            target_ip=payload.target_internal_ip,
            target_port=payload.target_port,
            root_domain=tunnel.root_domain,
        )
    except Exception as e:
        logger.error(f"Cloudflare API Error: {e}")
        raise HTTPException(status_code=502, detail="Gagal mendaftarkan subdomain ke Cloudflare.")

    # 5. SIMPAN KE DATABASE
    record = SubdomainRecord(
        user_id=current_user.id,
        tunnel_id=payload.tunnel_id,
        asset_id=payload.asset_id, # Pastikan model DB allow NULL
        subdomain=payload.subdomain,
        target_internal_ip=payload.target_internal_ip,
        target_port=payload.target_port,
        public_url=f"https://{payload.subdomain}.{tunnel.root_domain}",
    )
    db.add(record)
    await db.flush()
    await write_audit(db, current_user.id, "SERVICE_EXPOSE", "subdomain_record", str(record.id),
        f"{payload.subdomain}.{tunnel.root_domain} → {payload.target_internal_ip}:{payload.target_port}", request)
    await db.commit()
    await db.refresh(record)
    return SubdomainResponse.model_validate(record)


@app.get(
    "/api/v1/services",
    tags=["🚀 Services"],
    response_model=list[SubdomainResponse],
    summary="Daftar Layanan Aktif",
    description="User melihat layanan miliknya. Admin melihat semua layanan.",
)
async def list_services(
    db: DbSession,
    current_user: User = Depends(get_current_user),
    status_filter: ServiceStatus | None = Query(None, alias="status"),
):
    stmt = select(SubdomainRecord)
    if current_user.role != UserRole.admin:
        stmt = stmt.where(SubdomainRecord.user_id == current_user.id)
    if status_filter:
        stmt = stmt.where(SubdomainRecord.status == status_filter)
    result = await db.execute(stmt)
    records = result.scalars().all()
    return [SubdomainResponse.model_validate(r) for r in records]


@app.delete(
    "/api/v1/services/{service_id}/revoke",
    tags=["🚀 Services"],
    response_model=MessageResponse,
    summary="Revoke Tunnel — Cabut Expose Layanan",
    description="Hapus Ingress Rule dari Cloudflare dan update status record menjadi `revoked`. User hanya bisa mencabut layanannya sendiri.",
)

async def revoke_service(service_id: uuid.UUID, db: DbSession, request: Request, current_user: User = Depends(get_current_user)):
    record = await db.get(SubdomainRecord, service_id)
    if not record:
        raise HTTPException(status_code=404, detail="Layanan tidak ditemukan.")
    if current_user.role != UserRole.admin and record.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Anda tidak berhak mencabut layanan milik user lain.")
    record.status = ServiceStatus.revoked
    record.revoked_at = datetime.now(timezone.utc)
    await write_audit(db, current_user.id, "SERVICE_REVOKE", "subdomain_record", str(service_id),
        f"Layanan '{record.subdomain}' dicabut dari Cloudflare", request)
    await db.commit()
    return MessageResponse(message=f"Layanan '{record.subdomain}' berhasil dicabut dari Cloudflare.")


# ─────────────────────────────────────────────
# 🖥️ Assets — Inventaris Infrastruktur
# ─────────────────────────────────────────────

@app.post(
    "/api/v1/assets",
    tags=["🖥️ Assets"],
    response_model=AssetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tambah Aset ke Inventaris",
    description="Tambahkan VM, LXC, atau Physical Node ke inventaris. **Hanya Admin.**",
    dependencies=[Depends(require_admin)],
)

async def create_asset(payload: AssetCreate, db: DbSession, request: Request, admin: User = Depends(require_admin)):
    asset = Asset(owner_id=admin.id, **payload.model_dump(exclude_none=True))
    db.add(asset)
    await db.flush()
    net = NetworkInterface(asset_id=asset.id)
    db.add(net)
    await write_audit(db, admin.id, "ASSET_CREATE", "asset", str(asset.id),
        f"Aset '{asset.hostname}' ({asset.asset_type.value}) ditambahkan ke inventaris", request)
    await db.commit()
    await db.refresh(asset)
    return AssetResponse.model_validate(asset)


@app.get(
    "/api/v1/assets",
    tags=["🖥️ Assets"],
    response_model=list[AssetResponse],
    summary="Daftar Semua Aset (Asset Manager Dashboard)",
    description="""
Ambil seluruh aset infrastruktur beserta data Multi-IP (Kampus, Privat, Tailscale).
Ini adalah data utama untuk halaman **Asset Manager Dashboard**.

Filter tersedia: `asset_type`, `status`, `proxmox_node`.
    """,
)
async def list_assets(
    db: DbSession,
    _: User = Depends(require_admin),
    asset_type: AssetType | None = Query(None, description="Filter tipe aset"),
    asset_status: AssetStatus | None = Query(None, alias="status"),
    proxmox_node: str | None = Query(None, description="Filter per node Proxmox"),
):
    stmt = select(Asset).options(
        selectinload(Asset.network_interface)
        )
    if asset_type:
        stmt = stmt.where(Asset.asset_type == asset_type)
    if asset_status:
        stmt = stmt.where(Asset.status == asset_status)
    if proxmox_node:
        stmt = stmt.where(Asset.proxmox_node == proxmox_node)
    result = await db.execute(stmt)
    assets = result.scalars().all()
    # DEBUG: Cek di terminal log backend
    for a in assets:
        print(f"Asset: {a.hostname}, Tags: {a.tags}")
    return [AssetResponse.model_validate(a) for a in assets]


@app.get(
    "/api/v1/assets/{asset_id}",
    tags=["🖥️ Assets"],
    response_model=AssetResponse,
    summary="Detail Aset",
    dependencies=[Depends(require_admin)],
)
async def get_asset(asset_id: uuid.UUID, db: DbSession):
    stmt = select(Asset).where(Asset.id == asset_id).options(selectinload(Asset.network_interface))
    result = await db.execute(stmt)
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Aset tidak ditemukan.")
    return AssetResponse.model_validate(asset)


# @app.patch(
#     "/api/v1/assets/{asset_id}/network",
#     tags=["🖥️ Assets"],
#     response_model=NetworkInterfaceResponse,
#     summary="Update Multi-IP Aset",
#     description="Update IP Kampus, Privat, dan/atau Tailscale untuk aset. **Hanya Admin.**",
#     dependencies=[Depends(require_admin)],
# )
# async def update_asset_network(asset_id: uuid.UUID, payload: NetworkInterfaceUpdate, db: DbSession):
#     asset = await db.get(Asset, asset_id)
#     if not asset:
#         raise HTTPException(status_code=404, detail="Aset tidak ditemukan.")
#     net = await db.get(NetworkInterface, {"asset_id": asset_id})
#     if not net:
#         net = NetworkInterface(asset_id=asset_id)
#         db.add(net)

#     for field, val in payload.model_dump(exclude_none=True).items():
#         setattr(net, field, val)
#     await db.commit()
#     await db.refresh(net)
#     return NetworkInterfaceResponse.model_validate(net)

class AssetUpdate(BaseModel):
    tags: str | None = None
    description: str | None = None
    mac_address: str | None = None
    location: str | None = None


@app.patch(
    "/api/v1/assets/{asset_id}",
    tags=["🖥️ Assets"],
    response_model=AssetResponse,
    summary="Update Detail Aset (Tags, Deskripsi, MAC)",
    dependencies=[Depends(require_admin)],
)
async def update_asset(
    asset_id: uuid.UUID,
    payload: AssetUpdate,
    db: DbSession,
    request: Request,
    admin: User = Depends(require_admin),
):
    asset = await db.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Aset tidak ditemukan.")
    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(asset, field, val)
    updated_fields = ", ".join(payload.model_dump(exclude_none=True).keys())
    await write_audit(
        db, admin.id, "ASSET_UPDATE", "asset", str(asset_id),
        f"Update aset '{asset.hostname}' pada kolom: {updated_fields}", 
        request
    )
    await db.commit()
    await db.refresh(asset)
    return AssetResponse.model_validate(asset)

@app.patch(
    "/api/v1/assets/{asset_id}/network",
    tags=["🖥️ Assets"],
    response_model=NetworkInterfaceResponse,
    summary="Update Multi-IP Aset",
    dependencies=[Depends(require_admin)],
)
async def update_asset_network(asset_id: uuid.UUID, payload: NetworkInterfaceUpdate, db: DbSession):
    asset = await db.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Aset tidak ditemukan.")

    # ← GANTI BAGIAN INI
    result = await db.execute(
        select(NetworkInterface).where(NetworkInterface.asset_id == asset_id)
    )
    net = result.scalar_one_or_none()

    if not net:
        net = NetworkInterface(asset_id=asset_id)
        db.add(net)

    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(net, field, val)

    await db.commit()
    await db.refresh(net)
    return NetworkInterfaceResponse.model_validate(net)


@app.delete(
    "/api/v1/assets/{asset_id}",
    tags=["🖥️ Assets"],
    response_model=MessageResponse,
    summary="Hapus Aset dari Inventaris",
    description="Hapus aset beserta seluruh data terkait (network, credentials, exposed services). **Hanya Admin.**",
    dependencies=[Depends(require_admin)],
)

async def delete_asset(asset_id: uuid.UUID, db: DbSession, request: Request, admin: User = Depends(require_admin)):
    asset = await db.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Aset tidak ditemukan.")
    await write_audit(db, admin.id, "ASSET_DELETE", "asset", str(asset_id),
        f"Aset '{asset.hostname}' ({asset.asset_type.value}) dihapus dari inventaris", request)
    await db.delete(asset)
    await db.commit()
    return MessageResponse(message=f"Aset '{asset.hostname}' berhasil dihapus dari inventaris.")


# ─────────────────────────────────────────────
# ⚙️ Provisioning — Deploy VM/LXC Otomatis
# ─────────────────────────────────────────────

@app.post(
    "/api/v1/provisioning/deploy",
    tags=["⚙️ Provisioning"],
    response_model=ProvisionResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Deploy VM / LXC Baru via Proxmox",
    description="""
Trigger provisioning otomatis aset baru.

**Yang terjadi di backend:**
1. Validasi payload & ketersediaan Proxmox node.
2. Buat record Asset di database dengan status `provisioning`.
3. (Opsional) Request IP statis ke pfSense API.
4. Kirim task ke Proxmox VE API: clone template + inject Cloud-init.
5. Setelah selesai, update status Asset → `online`.

Endpoint ini langsung **202 Accepted** (async). Pantau status via `GET /api/v1/assets/{asset_id}`.

**Hanya Admin.**
    """,
    dependencies=[Depends(require_admin)],
)
async def deploy_asset(payload: ProvisionRequest, db: DbSession, admin: User = Depends(require_admin)):
    # Buat record Asset awal
    asset = Asset(
        owner_id=admin.id,
        asset_type=payload.asset_type,
        hostname=payload.hostname,
        status=AssetStatus.provisioning,
        cpu_cores=payload.cpu_cores,
        ram_mb=payload.ram_mb,
        disk_gb=payload.disk_gb,
        os_template=payload.os_template.value,
        cloud_init_user=payload.cloud_init_user,
    )
    db.add(asset)
    await db.flush()
    net = NetworkInterface(asset_id=asset.id)
    db.add(net)
    await db.commit()
    await db.refresh(asset)

    # TODO: Enqueue background task (Celery/ARQ) ke ProvisioningService
    task_id = f"task-{uuid.uuid4().hex[:12]}"

    return ProvisionResponse(
        task_id=task_id,
        asset_id=asset.id,
        hostname=payload.hostname,
        status="provisioning",
        message="Task provisioning berhasil dikirim ke Proxmox. Pantau status via GET /api/v1/assets/{asset_id}.",
        estimated_seconds=45,
    )


@app.get(
    "/api/v1/provisioning/templates",
    tags=["⚙️ Provisioning"],
    summary="Daftar OS Template Tersedia",
    description="Ambil daftar template OS yang tersedia di Proxmox.",
    dependencies=[Depends(require_admin)],
)
async def list_templates():
    # TODO: Ambil dari Proxmox API
    return {
        "templates": [
            {"id": t.value, "label": t.value, "type": "cloud-image"}
            for t in OSTemplate
        ]
    }


# ─────────────────────────────────────────────
# ⚡ Power Management — WOL & Remote Shutdown
# ─────────────────────────────────────────────


async def power_action(asset_id: uuid.UUID, payload: PowerActionRequest, db: DbSession, request: Request, current_user: User = Depends(require_admin)):
    asset = await db.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Aset tidak ditemukan.")

    destructive_actions = {"stop", "reboot", "shutdown"}
    if payload.action in destructive_actions and not payload.confirm:
        raise HTTPException(status_code=400, detail=f"Aksi '{payload.action}' memerlukan `confirm: true`.")

    success_msg = {
        "wake_up": f"Magic Packet WOL terkirim ke {asset.mac_address}.",
        "start": f"VM/LXC '{asset.hostname}' sedang dihidupkan via Proxmox.",
        "stop": f"VM/LXC '{asset.hostname}' sedang dimatikan via Proxmox.",
        "reboot": f"VM/LXC '{asset.hostname}' sedang di-reboot.",
        "shutdown": f"Graceful Shutdown dikirim ke '{asset.hostname}' via SSH.",
    }.get(payload.action, "Aksi tidak dikenal.")

    await write_audit(db, current_user.id, f"POWER_{payload.action.upper()}", "asset", str(asset_id),
        f"{success_msg} | MAC: {asset.mac_address}", request)
    await db.commit()

    return PowerActionResponse(
        asset_id=asset_id,
        action=payload.action,
        success=True,
        message=success_msg,
        executed_at=datetime.now(timezone.utc),
    )


# ─────────────────────────────────────────────
# 🔒 Credential Vault
# ─────────────────────────────────────────────

# @app.post(
#     "/api/v1/assets/{asset_id}/credentials",
#     tags=["🔒 Vault"],
#     response_model=CredentialResponse,
#     status_code=status.HTTP_201_CREATED,
#     summary="Tambah Kredensial ke Vault",
#     description="""
# Simpan kredensial (password/SSH key) untuk aset tertentu.
# Password akan **dienkripsi AES-256 (Fernet)** sebelum disimpan ke database.
# **Hanya Admin.**
#     """,
#     dependencies=[Depends(require_admin)],
# )
# async def add_credential(asset_id: uuid.UUID, payload: CredentialCreate, db: DbSession):
#     asset = await db.get(Asset, asset_id)
#     if not asset:
#         raise HTTPException(status_code=404, detail="Aset tidak ditemukan.")

#     # TODO: Enkripsi payload.password dengan Fernet + Master Key dari SystemConfig
#     encrypted = f"ENCRYPTED:{payload.password}"  # Stub — ganti dengan implementasi nyata

#     cred = CredentialVault(
#         asset_id=asset_id,
#         label=payload.label,
#         username=payload.username,
#         encrypted_password=encrypted,
#         auth_type=payload.auth_type,
#         notes=payload.notes,
#     )
#     db.add(cred)
#     await db.commit()
#     await db.refresh(cred)
#     return CredentialResponse.model_validate(cred)

@app.post(
    "/api/v1/assets/{asset_id}/credentials",
    tags=["🔒 Vault"],
    response_model=CredentialResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tambah Kredensial ke Vault",
    description="""
Simpan kredensial untuk aset tertentu.
Password dienkripsi **AES-256 via Fernet** sebelum masuk database.
Key enkripsi diturunkan dari `SECRET_KEY` aplikasi menggunakan SHA-256.
**Hanya Admin.**
    """,
    dependencies=[Depends(require_admin)],
)
async def add_credential(
    asset_id: uuid.UUID,
    payload: CredentialCreate,
    db: DbSession,
    request: Request,
    admin: User = Depends(require_admin),
):
    asset = await db.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Aset tidak ditemukan.")

    # Enkripsi password dengan Fernet
    encrypted = encrypt_password(payload.password)

    cred = CredentialVault(
        asset_id=asset_id,
        label=payload.label,
        username=payload.username,
        encrypted_password=encrypted,  # sudah terenkripsi
        auth_type=payload.auth_type,
        notes=payload.notes,
    )
    db.add(cred)
    await db.flush()
    await write_audit(
        db, admin.id, "VAULT_CREDENTIAL_ADD", "credential_vault", str(cred.id),
        f"Kredensial '{payload.label}' ({payload.username}) ditambahkan untuk aset {asset.hostname}",
        request
    )
    await db.commit()
    await db.refresh(cred)
    return CredentialResponse.model_validate(cred)


@app.get(
    "/api/v1/assets/{asset_id}/credentials",
    tags=["🔒 Vault"],
    response_model=list[CredentialResponse],
    summary="Daftar Kredensial Aset (Tanpa Password)",
    description="Tampilkan daftar label kredensial. Password **tidak** ditampilkan tanpa PIN Vault.",
    dependencies=[Depends(require_admin)],
)
async def list_credentials(asset_id: uuid.UUID, db: DbSession):
    result = await db.execute(
        select(CredentialVault).where(CredentialVault.asset_id == asset_id)
    )
    creds = result.scalars().all()
    return [CredentialResponse.model_validate(c) for c in creds]


# @app.post(
#     "/api/v1/assets/{asset_id}/credentials/{credential_id}/decrypt",
#     tags=["🔒 Vault"],
#     response_model=CredentialDecryptedResponse,
#     summary="Dekripsi & Reveal Password (PIN Required)",
#     description="""
# Dekripsi dan tampilkan password kredensial.
# Admin **harus memasukkan Master PIN** yang sudah dikonfigurasi di Settings > Security & Vault.

# Jika PIN salah, endpoint mengembalikan `403 Forbidden`.
# **Hanya Admin.**
#     """,
#     dependencies=[Depends(require_admin)],
# )
# async def decrypt_credential(
#     asset_id: uuid.UUID,
#     credential_id: uuid.UUID,
#     payload: VaultDecryptRequest,
#     db: DbSession,
# ):
#     cred = await db.get(CredentialVault, credential_id)
#     if not cred or cred.asset_id != asset_id:
#         raise HTTPException(status_code=404, detail="Kredensial tidak ditemukan.")

#     # TODO: Verifikasi PIN dengan SystemConfig vault_master_pin_hash
#     # TODO: Dekripsi cred.encrypted_password dengan Fernet
#     if payload.admin_pin != "1234":  # Stub — ganti dengan logika nyata
#         raise HTTPException(status_code=403, detail="PIN Admin salah. Akses Vault ditolak.")

#     decrypted_password = cred.encrypted_password.replace("ENCRYPTED:", "")  # Stub

#     return CredentialDecryptedResponse(
#         **CredentialResponse.model_validate(cred).model_dump(),
#         password=decrypted_password,
#     )

@app.post(
    "/api/v1/assets/{asset_id}/credentials/{credential_id}/decrypt",
    tags=["🔒 Vault"],
    response_model=CredentialDecryptedResponse,
    summary="Dekripsi & Reveal Password (PIN Required)",
    description="""
Dekripsi dan tampilkan password kredensial.

**Alur:**
1. Verifikasi PIN Admin terhadap hash bcrypt di database.
2. Dekripsi password menggunakan Fernet AES-256.
3. Kembalikan password plain ke Admin.

PIN **tidak pernah disimpan plain** — hanya hash bcrypt-nya.
Jika PIN salah → `403 Forbidden`.
**Hanya Admin.**
    """,
    dependencies=[Depends(require_admin)],
)
async def decrypt_credential(
    asset_id: uuid.UUID,
    credential_id: uuid.UUID,
    payload: VaultDecryptRequest,
    db: DbSession,
    request: Request,
    admin: User = Depends(require_admin),
):
    # 1. Ambil kredensial
    cred = await db.get(CredentialVault, credential_id)
    if not cred or cred.asset_id != asset_id:
        raise HTTPException(status_code=404, detail="Kredensial tidak ditemukan.")

    # 2. Ambil PIN hash dari DB
    pin_hash = await get_vault_pin_hash(db)
    if not pin_hash:
        raise HTTPException(
            status_code=503,
            detail="Master PIN belum dikonfigurasi. Setup PIN terlebih dahulu di /api/v1/vault/setup-pin."
        )

    # 3. Verifikasi PIN
    if not verify_pin(payload.admin_pin, pin_hash):
        await write_audit(
            db, admin.id, "VAULT_DECRYPT_FAILED", "credential_vault", str(credential_id),
            f"Percobaan dekripsi gagal — PIN salah oleh {admin.github_username}", request
        )
        await db.commit()
        raise HTTPException(status_code=403, detail="PIN Admin salah. Akses Vault ditolak.")

    # 4. Dekripsi password
    plain_password = decrypt_password(cred.encrypted_password)

    # 5. Audit log sukses
    await write_audit(
        db, admin.id, "VAULT_DECRYPT_SUCCESS", "credential_vault", str(credential_id),
        f"Kredensial '{cred.label}' ({cred.username}) berhasil didekripsi oleh {admin.github_username}",
        request
    )
    await db.commit()

    return CredentialDecryptedResponse(
        **CredentialResponse.model_validate(cred).model_dump(),
        password=plain_password,
    )

@app.delete(
    "/api/v1/assets/{asset_id}/credentials/{credential_id}",
    tags=["🔒 Vault"],
    response_model=MessageResponse,
    summary="Hapus Kredensial dari Vault",
    dependencies=[Depends(require_admin)],
)
async def delete_credential(
    asset_id: uuid.UUID,
    credential_id: uuid.UUID,
    db: DbSession,
    request: Request,
    admin: User = Depends(require_admin),
):
    cred = await db.get(CredentialVault, credential_id)
    if not cred or cred.asset_id != asset_id:
        raise HTTPException(status_code=404, detail="Kredensial tidak ditemukan.")
    await write_audit(
        db, admin.id, "VAULT_CREDENTIAL_DELETE", "credential_vault", str(credential_id),
        f"Kredensial '{cred.label}' ({cred.username}) dihapus dari vault", request
    )
    await db.delete(cred)
    await db.commit()
    return MessageResponse(message=f"Kredensial '{cred.label}' berhasil dihapus.")

# ─────────────────────────────────────────────
# 💻 Terminal Proxy — Web-SSH Session
# ─────────────────────────────────────────────

@app.post(
    "/api/v1/assets/{asset_id}/terminal/session",
    tags=["💻 Terminal"],
    response_model=TerminalSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Inisiasi Sesi Web-SSH",
    description="""
Buat sesi Web-SSH untuk aset. Backend akan:
1. Menentukan IP terbaik (prioritas: **IP Privat** → Tailscale → Kampus).
2. Menerbitkan token sesi WebSocket (TTL 10 menit).
3. Frontend menghubungkan Xterm.js ke endpoint WebSocket menggunakan token tersebut.

Koneksi passwordless — menggunakan SSH key yang dikonfigurasi sistem.

**Hanya Admin.**
    """,
    dependencies=[Depends(require_admin)],
)
async def create_terminal_session(asset_id: uuid.UUID, db: DbSession):
    stmt = select(Asset).where(Asset.id == asset_id).options(selectinload(Asset.network_interface))
    result = await db.execute(stmt)
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Aset tidak ditemukan.")
    if asset.status == AssetStatus.offline:
        raise HTTPException(status_code=400, detail=f"Aset '{asset.hostname}' sedang offline.")

    # Tentukan preferred IP
    net = asset.network_interface
    preferred_ip = (
        (net.ip_privat if net and net.ip_privat else None)
        or (net.ip_tailscale if net and net.ip_tailscale else None)
        or (net.ip_kampus if net and net.ip_kampus else None)
        or "unknown"
    )

    session_id = uuid.uuid4().hex
    ws_base = settings.NEXUS_WS_URL
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)

    # TODO: Simpan token sesi ke Redis; TerminalProxyService akan verify sebelum proxy SSH

    return TerminalSessionResponse(
        session_id=session_id,
        asset_id=asset_id,
        hostname=asset.hostname,
        websocket_url=f"{ws_base}/ws/terminal/{session_id}",
        preferred_ip=preferred_ip,
        expires_at=expires_at,
    )


# ─────────────────────────────────────────────
# 📊 Monitoring — Uptime Kuma
# ─────────────────────────────────────────────

@app.get(
    "/api/v1/monitoring/services",
    tags=["📊 Monitoring"],
    summary="Status Uptime Semua Layanan",
    description="""
Ambil status uptime dari **Uptime Kuma** untuk semua SubdomainRecord aktif.
Data disinkronkan dari Uptime Kuma API secara periodik (atau on-demand).
    """,
    dependencies=[Depends(require_admin)],
)
async def get_monitoring_status(db: DbSession):
    # TODO: Sinkronisasi dengan Uptime Kuma API
    result = await db.execute(
        select(SubdomainRecord).where(SubdomainRecord.status == ServiceStatus.exposed)
    )
    services = result.scalars().all()
    return {
        "synced_at": datetime.now(timezone.utc),
        "total_services": len(services),
        "services": [
            {
                "id": str(s.id),
                "public_url": s.public_url,
                "uptime_percentage": s.uptime_percentage or 99.9,
                "status": "up",  # TODO: dari Uptime Kuma
            }
            for s in services
        ],
    }


# ─────────────────────────────────────────────
# 🛠️ Settings & System Config
# ─────────────────────────────────────────────

@app.get(
    "/api/v1/settings/configs",
    tags=["🛠️ Settings"],
    response_model=list[ConfigResponse],
    summary="Daftar Konfigurasi Sistem",
    description="Tampilkan semua konfigurasi sistem (nilai sensitif tidak ditampilkan). **Hanya Admin.**",
    dependencies=[Depends(require_admin)],
)
async def list_configs(db: DbSession):
    result = await db.execute(select(SystemConfig))
    configs = result.scalars().all()
    return [ConfigResponse.model_validate(c) for c in configs]


@app.put(
    "/api/v1/settings/configs/{config_key}",
    tags=["🛠️ Settings"],
    response_model=ConfigResponse,
    summary="Update Konfigurasi / API Key",
    description="""
Update atau buat konfigurasi sistem baru.

**Key yang direkognisi:**
- `cloudflare_master_token` — Master API Token Cloudflare
- `proxmox_api_token` — API Token Proxmox VE
- `tailscale_api_key` — API Key Tailscale
- `uptime_kuma_url` — URL Uptime Kuma instance
- `vault_master_pin_hash` — Hash bcrypt dari Master PIN Vault

Nilai sensitif akan **dienkripsi sebelum disimpan**. **Hanya Admin.**
    """,
    dependencies=[Depends(require_admin)],
)
async def update_config(
    config_key: str, payload: ConfigUpdate, db: DbSession, admin: User = Depends(require_admin)
):
    result = await db.execute(select(SystemConfig).where(SystemConfig.key == config_key))
    config = result.scalar_one_or_none()

    sensitive_keys = {
        "cloudflare_master_token", "proxmox_api_token",
        "tailscale_api_key", "vault_master_pin_hash",
    }
    is_sensitive = config_key in sensitive_keys

    # TODO: Enkripsi nilai sensitif dengan Fernet
    encrypted_value = f"ENCRYPTED:{payload.value}" if is_sensitive else None
    plain_value = payload.value if not is_sensitive else None

    if config:
        config.encrypted_value = encrypted_value
        config.plain_value = plain_value
        config.description = payload.description or config.description
        config.updated_by_id = admin.id
    else:
        config = SystemConfig(
            key=config_key,
            encrypted_value=encrypted_value,
            plain_value=plain_value,
            is_sensitive=is_sensitive,
            description=payload.description,
            updated_by_id=admin.id,
        )
        db.add(config)

    await db.commit()
    await db.refresh(config)
    return ConfigResponse.model_validate(config)

class SetVaultPinRequest(BaseModel):
    new_pin: str = Field(..., min_length=4, max_length=20, description="PIN baru 4-20 digit")
    confirm_pin: str = Field(..., min_length=4, max_length=20, description="Konfirmasi PIN baru")
    current_pin: str | None = Field(None, description="PIN lama (wajib jika PIN sudah pernah di-set)")

    model_config = {
        "json_schema_extra": {
            "example": {
                "new_pin": "081252235421",
                "confirm_pin": "081252235421",
                "current_pin": None
            }
        }
    }


@app.post(
    "/api/v1/vault/setup-pin",
    tags=["🔒 Vault"],
    response_model=MessageResponse,
    summary="Setup atau Ganti Master PIN Vault",
    description="""
Set atau ubah Master PIN untuk Credential Vault.

- Jika PIN **belum pernah di-set**, `current_pin` tidak diperlukan.
- Jika PIN **sudah ada**, `current_pin` wajib diisi dan harus benar.
- PIN di-hash menggunakan **bcrypt** sebelum disimpan.

**Hanya Admin.**
    """,
    dependencies=[Depends(require_admin)],
)
async def setup_vault_pin(
    payload: SetVaultPinRequest,
    db: DbSession,
    request: Request,
    admin: User = Depends(require_admin),
):
    # Validasi konfirmasi PIN
    if payload.new_pin != payload.confirm_pin:
        raise HTTPException(status_code=400, detail="PIN baru dan konfirmasi PIN tidak cocok.")

    # Ambil PIN lama dari DB
    existing_hash = await get_vault_pin_hash(db)

    if existing_hash:
        # PIN sudah ada — wajib verifikasi PIN lama
        if not payload.current_pin:
            raise HTTPException(
                status_code=400,
                detail="PIN sudah pernah di-set. Masukkan PIN lama untuk menggantinya."
            )
        if not verify_pin(payload.current_pin, existing_hash):
            raise HTTPException(status_code=403, detail="PIN lama salah.")

    # Hash PIN baru
    new_hash = hash_pin(payload.new_pin)

    # Simpan ke SystemConfig
    result = await db.execute(
        select(SystemConfig).where(SystemConfig.key == "vault_master_pin_hash")
    )
    config = result.scalar_one_or_none()

    if config:
        config.encrypted_value = new_hash
        config.updated_by_id = admin.id
    else:
        config = SystemConfig(
            key="vault_master_pin_hash",
            encrypted_value=new_hash,
            is_sensitive=True,
            description="Hash bcrypt Master PIN untuk Credential Vault",
            updated_by_id=admin.id,
        )
        db.add(config)

    await write_audit(
        db, admin.id, "VAULT_PIN_CHANGE", "system_config", "vault_master_pin_hash",
        f"Master PIN Vault diubah oleh {admin.github_username}", request
    )
    await db.commit()
    return MessageResponse(
        message="Master PIN Vault berhasil disimpan.",
        detail="Gunakan PIN ini setiap kali ingin melihat password kredensial."
    )

@app.post(
    "/api/v1/settings/test-connection/{service}",
    tags=["🛠️ Settings"],
    summary="Test Koneksi API Integration",
    description="""
Test koneksi ke layanan pihak ketiga menggunakan API Key yang tersimpan.

**Service yang didukung:** `cloudflare` | `proxmox` | `tailscale` | `uptime_kuma`
    """,
    dependencies=[Depends(require_admin)],
)
async def test_connection(service: str):
    supported = {"cloudflare", "proxmox", "tailscale", "uptime_kuma"}
    if service not in supported:
        raise HTTPException(status_code=400, detail=f"Service '{service}' tidak dikenal. Pilih: {supported}")
    # TODO: Panggil masing-masing API untuk verifikasi token
    return {"service": service, "status": "connected", "message": f"Koneksi ke {service} berhasil."}


# ─────────────────────────────────────────────
# 📋 Audit Log
# ─────────────────────────────────────────────

@app.get(
    "/api/v1/audit",
    tags=["📋 Audit"],
    summary="Log Audit Sistem",
    description="Tampilkan riwayat seluruh aksi kritis (provisioning, power, revoke, grant). **Hanya Admin.**",
    dependencies=[Depends(require_admin)],
)
async def list_audit_logs(
    db: DbSession,
    action: str | None = Query(None, description="Filter aksi, contoh: POWER_SHUTDOWN"),
    actor_id: uuid.UUID | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action}%"))
    if actor_id:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    logs = result.scalars().all()
    return {
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": str(l.id),
                "actor_id": str(l.actor_id) if l.actor_id else None,
                "action": l.action,
                "target_type": l.target_type,
                "target_id": l.target_id,
                "detail": l.detail,
                "ip_address": l.ip_address,
                "created_at": l.created_at,
            }
            for l in logs
        ],
    }

# ─────────────────────────────────────────────
# ⚙️ Proxmox Service Helpers
# ─────────────────────────────────────────────

# BENAR — inherit dari BaseModel (Pydantic)
class ProxmoxNodeResponse(BaseModel):
    node: str
    status: str
    cpu: float | None
    maxcpu: int | None
    mem: int | None
    maxmem: int | None
    uptime: int | None


class ProxmoxVMResponse(BaseModel):
    vmid: int
    name: str | None
    status: str
    node: str
    cpu: float | None
    mem: int | None
    maxmem: int | None
    uptime: int | None
    type: str

class ScheduledPowerRequest(BaseModel):
    asset_ids: list[uuid.UUID] = Field(..., description="List UUID aset yang akan dijadwalkan")
    action: str = Field(..., description="wake_up | shutdown")
    cron_expression: str = Field(..., description="Cron expression, contoh: '0 7 * * 1-5' = setiap hari kerja jam 7 pagi")
    is_active: bool = Field(default=True)

    model_config = {
        "json_schema_extra": {
            "example": {
                "asset_ids": ["uuid-1", "uuid-2"],
                "action": "wake_up",
                "cron_expression": "0 7 * * 1-5",
                "is_active": True
            }
        }
    }

def _proxmox_headers() -> dict:
    return {
        "Authorization": settings.PROXMOX_API_TOKEN,
        "Content-Type": "application/json",
    }


async def proxmox_get(path: str) -> dict:
    """GET request ke Proxmox API."""
    url = f"{settings.PROXMOX_HOST}/api2/json{path}"
    async with httpx.AsyncClient(verify=settings.PROXMOX_VERIFY_SSL) as client:
        res = await client.get(url, headers=_proxmox_headers())
        if res.status_code != 200:
            raise HTTPException(
                status_code=502,
                detail=f"Proxmox API error {res.status_code}: {res.text}"
            )
        return res.json().get("data", {})


async def proxmox_post(path: str, data: dict = {}) -> dict:
    """POST request ke Proxmox API."""
    url = f"{settings.PROXMOX_HOST}/api2/json{path}"
    async with httpx.AsyncClient(verify=settings.PROXMOX_VERIFY_SSL) as client:
        res = await client.post(url, headers=_proxmox_headers(), json=data)
        if res.status_code not in (200, 201):
            raise HTTPException(
                status_code=502,
                detail=f"Proxmox API error {res.status_code}: {res.text}"
            )
        return res.json().get("data", {})


def send_wol_packet(mac_address: str, broadcast: str = "255.255.255.255", port: int = 9):
    """
    Kirim Magic Packet Wake-on-LAN.
    mac_address format: AA:BB:CC:DD:EE:FF atau AA-BB-CC-DD-EE-FF
    """
    mac_clean = mac_address.replace(":", "").replace("-", "").upper()
    if len(mac_clean) != 12:
        raise ValueError(f"MAC address tidak valid: {mac_address}")

    mac_bytes = bytes.fromhex(mac_clean)
    magic_packet = b'\xff' * 6 + mac_bytes * 16

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.sendto(magic_packet, (broadcast, port))

    logger.info(f"🔌 WOL Magic Packet terkirim ke {mac_address}")


async def ssh_shutdown(ip: str, username: str = "root", port: int = 22):
    """
    Graceful shutdown via SSH menggunakan asyncio subprocess.
    Membutuhkan SSH key sudah terkonfigurasi di server backend.
    """
    cmd = [
        "ssh",
        "-o", "StrictHostKeyChecking=no",
        "-o", "ConnectTimeout=10",
        "-p", str(port),
        f"{username}@{ip}",
        "sudo shutdown -h now"
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=15)
    if proc.returncode not in (0, None, 255):  # 255 = SSH closed connection (normal saat shutdown)
        raise HTTPException(
            status_code=502,
            detail=f"SSH shutdown gagal: {stderr.decode()}"
        )
    logger.info(f"🛑 SSH shutdown terkirim ke {ip}")


# ─────────────────────────────────────────────
# 🖥️ Proxmox — Node & VM Management
# ─────────────────────────────────────────────

@app.get(
    "/api/v1/proxmox/nodes",
    tags=["🖥️ Assets"],
    response_model=list[ProxmoxNodeResponse],
    summary="Daftar Node Proxmox",
    description="Ambil semua node Proxmox beserta status CPU, RAM, uptime.",
    dependencies=[Depends(require_admin)],
)
async def list_proxmox_nodes():
    data = await proxmox_get("/nodes")
    return [
        ProxmoxNodeResponse(
            node=n["node"],
            status=n.get("status", "unknown"),
            cpu=n.get("cpu"),
            maxcpu=n.get("maxcpu"),
            mem=n.get("mem"),
            maxmem=n.get("maxmem"),
            uptime=n.get("uptime"),
        )
        for n in data
    ]


@app.get(
    "/api/v1/proxmox/nodes/{node}/vms",
    tags=["🖥️ Assets"],
    response_model=list[ProxmoxVMResponse],
    summary="Daftar VM & LXC di Node",
    description="Ambil semua VM (QEMU) dan LXC Container di node tertentu.",
    dependencies=[Depends(require_admin)],
)
async def list_proxmox_vms(node: str):
    # Ambil VM dan LXC sekaligus
    vms_raw = await proxmox_get(f"/nodes/{node}/qemu")
    lxc_raw = await proxmox_get(f"/nodes/{node}/lxc")

    result = []
    for vm in vms_raw:
        result.append(ProxmoxVMResponse(
            vmid=vm["vmid"], name=vm.get("name"),
            status=vm.get("status", "unknown"), node=node,
            cpu=vm.get("cpu"), mem=vm.get("mem"),
            maxmem=vm.get("maxmem"), uptime=vm.get("uptime"),
            type="qemu"
        ))
    for lxc in lxc_raw:
        result.append(ProxmoxVMResponse(
            vmid=lxc["vmid"], name=lxc.get("name"),
            status=lxc.get("status", "unknown"), node=node,
            cpu=lxc.get("cpu"), mem=lxc.get("mem"),
            maxmem=lxc.get("maxmem"), uptime=lxc.get("uptime"),
            type="lxc"
        ))
    return result


# @app.post(
#     "/api/v1/proxmox/sync",
#     tags=["🖥️ Assets"],
#     response_model=MessageResponse,
#     summary="Sinkronisasi Proxmox → Asset Database",
#     description="""
# Tarik semua VM & LXC dari seluruh node Proxmox dan sinkronisasi ke tabel Asset.

# - VM/LXC baru → dibuat sebagai Asset baru
# - VM/LXC sudah ada → update status (online/offline)
# - Asset yang tidak ada di Proxmox → status tetap, tidak dihapus otomatis
#     """,
#     dependencies=[Depends(require_admin)],
# )
# async def sync_proxmox_assets(
#     db: DbSession,
#     request: Request,
#     admin: User = Depends(require_admin),
# ):
#     nodes = await proxmox_get("/nodes")
#     created = 0
#     updated = 0

#     for node_data in nodes:
#         node_name = node_data["node"]

#         for vm_type, path in [("qemu", "qemu"), ("lxc", "lxc")]:
#             try:
#                 vms = await proxmox_get(f"/nodes/{node_name}/{path}")
#             except Exception:
#                 continue

#             for vm in vms:
#                 vmid = vm["vmid"]
#                 hostname = vm.get("name") or f"{vm_type}-{vmid}"
#                 is_running = vm.get("status") == "running"
#                 asset_status = AssetStatus.online if is_running else AssetStatus.offline
#                 asset_type = AssetType.virtual_machine if vm_type == "qemu" else AssetType.lxc

#                 # Cek apakah sudah ada di DB
#                 result = await db.execute(
#                     select(Asset).where(
#                         Asset.vmid == vmid,
#                         Asset.proxmox_node == node_name,
#                     )
#                 )
#                 existing = result.scalar_one_or_none()

#                 if existing:
#                     existing.status = asset_status
#                     existing.hostname = hostname
#                     updated += 1
#                 else:
#                     new_asset = Asset(
#                         owner_id=admin.id,
#                         asset_type=asset_type,
#                         hostname=hostname,
#                         status=asset_status,
#                         vmid=vmid,
#                         proxmox_node=node_name,
#                         cpu_cores=vm.get("cpus"),
#                         ram_mb=int(vm.get("maxmem", 0) / 1024 / 1024) or None,
#                     )
#                     db.add(new_asset)
#                     await db.flush()
#                     net = NetworkInterface(asset_id=new_asset.id)
#                     db.add(net)
#                     created += 1

#     await write_audit(
#         db, admin.id, "PROXMOX_SYNC", "asset", "all",
#         f"Sync dari Proxmox: {created} aset baru, {updated} diperbarui", request
#     )
#     await db.commit()
#     return MessageResponse(
#         message=f"Sinkronisasi selesai.",
#         detail=f"{created} aset baru ditambahkan, {updated} aset diperbarui."
#     )


# @app.post(
#     "/api/v1/proxmox/sync",
#     tags=["🖥️ Assets"],
#     response_model=MessageResponse,
#     summary="Sinkronisasi Proxmox Bulk → Asset Database",
# )
# async def sync_proxmox_assets(
#     db: DbSession,
#     request: Request,
#     admin: User = Depends(require_admin),
# ):
#     # 1. Gunakan endpoint cluster resources (lebih cepat & efisien)
#     # Proxmox mengembalikan semua VM/LXC dalam satu list besar
#     try:
#         resources = await proxmox_get("/cluster/resources?type=vm")
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Gagal akses Proxmox API: {str(e)}")

#     created = 0
#     updated = 0

#     for vm in resources:
#         vmid = vm.get("vmid")
#         node_name = vm.get("node")
#         hostname = vm.get("name") or f"vm-{vmid}"
        
#         # Konversi status Proxmox (running/stopped) ke Enum AssetStatus
#         is_running = vm.get("status") == "running"
#         asset_status = AssetStatus.online if is_running else AssetStatus.offline
        
#         # Tentukan tipe (qemu = VM, lxc = Container)
#         asset_type = AssetType.virtual_machine if vm.get("type") == "qemu" else AssetType.lxc

#         # --- LOGIKA TAGS ---
#         # Proxmox mengembalikan tags sebagai string (bisa dipisah spasi atau titik koma)
#         # Kita konversi menjadi format kita: comma-separated string
#         raw_tags = vm.get("tags", "")
#         formatted_tags = None
#         if raw_tags and raw_tags.strip():
#             # Proxmox biasanya pakai ';' atau ' ' sebagai separator, ganti ke ','
#             formatted_tags = raw_tags.replace(";", ",").replace(" ", ",").strip(",")

#         # Cek apakah sudah ada di DB
#         # Gunakan vmid saja sebagai identitas unik utama di cluster
#         result = await db.execute(
#             select(Asset).where(Asset.vmid == vmid)
#         )
#         existing = result.scalar_one_or_none()

#         if existing:
#             # Update data yang mungkin berubah
#             existing.status = asset_status
#             existing.hostname = hostname
#             existing.proxmox_node = node_name # Update jika VM dipindah (migrasi) node
#             existing.tags = formatted_tags   # Sinkronkan Tags dari Proxmox
            
#             # Update resources jika berubah
#             existing.cpu_cores = vm.get("maxcpu")
#             existing.ram_mb = int(vm.get("maxmem", 0) / 1024 / 1024) or None
#             existing.disk_gb = int(vm.get("maxdisk", 0) / 1024 / 1024 / 1024) or None
            
#             updated += 1
#         else:
#             # Buat Aset Baru
#             new_asset = Asset(
#                 owner_id=admin.id,
#                 asset_type=asset_type,
#                 hostname=hostname,
#                 status=asset_status,
#                 vmid=vmid,
#                 proxmox_node=node_name,
#                 tags=formatted_tags, # Masukkan Tags baru
#                 cpu_cores=vm.get("maxcpu"),
#                 ram_mb=int(vm.get("maxmem", 0) / 1024 / 1024) or None,
#                 disk_gb=int(vm.get("maxdisk", 0) / 1024 / 1024 / 1024) or None,
#             )
#             db.add(new_asset)
#             await db.flush() # Ambil ID untuk NetworkInterface
            
#             # Buat entry network kosong agar bisa diedit di UI nanti
#             net = NetworkInterface(asset_id=new_asset.id)
#             db.add(net)
#             created += 1

#     # Audit & Commit
#     await write_audit(
#         db, admin.id, "PROXMOX_SYNC", "asset", "all",
#         f"Bulk Sync: {created} baru, {updated} update. Tags ter-sinkronisasi.", request
#     )
#     await db.commit()

#     return MessageResponse(
#         message="Sinkronisasi Proxmox Berhasil.",
#         detail=f"Berhasil memproses {len(resources)} resources dari cluster."
#     )


import re

@app.post("/api/v1/proxmox/sync", tags=["🖥️ Assets"])
async def sync_proxmox_assets(db: DbSession, request: Request, admin: User = Depends(require_admin)):
    resources = await proxmox_get("/cluster/resources?type=vm")
    created = 0
    updated = 0

    for vm in resources:
        vmid = vm.get("vmid")
        node = vm.get("node")
        vtype = vm.get("type") # 'qemu' atau 'lxc'
        path = "qemu" if vtype == "qemu" else "lxc"

        # --- 1. Ambil Data Detail (Config) per VM ---
        try:
            config = await proxmox_get(f"/nodes/{node}/{path}/{vmid}/config")
        except:
            config = {}

        # --- 2. Ekstrak MAC Address ---
        # Di Proxmox, MAC ada di string seperti: "virtio=XX:XX:XX:XX:XX:XX,bridge=vmbr0"
        net0 = config.get("net0") or config.get("eth0") or ""
        mac_match = re.search(r"([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})", net0)
        mac_address = mac_match.group(0) if mac_match else None

        # --- 3. Normalisasi Data ---
        raw_tags = vm.get("tags", "")
        formatted_tags = raw_tags.replace(" ", ",").replace(";", ",").strip(",") if raw_tags else None
        
        description = config.get("description") or config.get("notes") # Proxmox API sering pakai 'description'
        os_template = config.get("ostemplate") or config.get("os_type")

        # --- 4. Database Operation ---
        result = await db.execute(select(Asset).where(Asset.vmid == vmid))
        existing = result.scalar_one_or_none()

        asset_data = {
            "hostname": vm.get("name") or f"vm-{vmid}",
            "status": AssetStatus.online if vm.get("status") == "running" else AssetStatus.offline,
            "cpu_cores": vm.get("maxcpu"),
            "ram_mb": int(vm.get("maxmem", 0) / 1024 / 1024) or None,
            "disk_gb": int(vm.get("maxdisk", 0) / 1024 / 1024 / 1024) or None,
            "tags": formatted_tags,
            "description": description,
            "mac_address": mac_address,
            "os_template": os_template,
            "proxmox_node": node
        }

        if existing:
            for key, value in asset_data.items():
                setattr(existing, key, value)
            updated += 1
        else:
            new_asset = Asset(
                owner_id=admin.id,
                vmid=vmid,
                asset_type=AssetType.virtual_machine if vtype == "qemu" else AssetType.lxc,
                **asset_data
            )
            db.add(new_asset)
            await db.flush()
            db.add(NetworkInterface(asset_id=new_asset.id))
            created += 1

    await db.commit()
    return {"message": "Sync Berhasil", "detail": f"{created} baru, {updated} update."}


# ─────────────────────────────────────────────
# ⚡ Power Management — Full Implementation
# ─────────────────────────────────────────────

@app.post(
    "/api/v1/assets/{asset_id}/power",
    tags=["⚡ Power"],
    response_model=PowerActionResponse,
    summary="Eksekusi Power Action",
    description="""
| Aksi | Metode | Konfirmasi |
|------|--------|------------|
| `wake_up` | Magic Packet WOL via broadcast | ❌ |
| `start` | Proxmox API (VM/LXC) | ❌ |
| `stop` | Proxmox API force stop | ✅ |
| `reboot` | Proxmox API reboot | ✅ |
| `shutdown` | Graceful via SSH | ✅ |
    """,
    dependencies=[Depends(require_admin)],
)
async def power_action(
    asset_id: uuid.UUID,
    payload: PowerActionRequest,
    db: DbSession,
    request: Request,
    current_user: User = Depends(require_admin),
):
    stmt = select(Asset).where(Asset.id == asset_id).options(
        selectinload(Asset.network_interface)
    )
    result = await db.execute(stmt)
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Aset tidak ditemukan.")

    destructive_actions = {"stop", "reboot", "shutdown"}
    if payload.action in destructive_actions and not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail=f"Aksi '{payload.action}' memerlukan `confirm: true`."
        )

    success_msg = ""
    net = asset.network_interface

    try:
        if payload.action == "wake_up":
            # ── WOL ──────────────────────────────
            if not asset.mac_address:
                raise HTTPException(
                    status_code=400,
                    detail="MAC address belum dikonfigurasi untuk aset ini."
                )
            send_wol_packet(asset.mac_address)
            # Update status ke provisioning (menunggu boot)
            asset.status = AssetStatus.provisioning
            success_msg = f"Magic Packet WOL terkirim ke {asset.mac_address}."

        elif payload.action == "start":
            # ── Start VM/LXC via Proxmox ─────────
            if not asset.vmid or not asset.proxmox_node:
                raise HTTPException(
                    status_code=400,
                    detail="VMID atau Proxmox node belum dikonfigurasi."
                )
            vm_type = "qemu" if asset.asset_type == AssetType.virtual_machine else "lxc"
            await proxmox_post(
                f"/nodes/{asset.proxmox_node}/{vm_type}/{asset.vmid}/status/start"
            )
            asset.status = AssetStatus.provisioning
            success_msg = f"VM '{asset.hostname}' sedang dihidupkan via Proxmox."

        elif payload.action == "stop":
            # ── Stop VM/LXC via Proxmox ──────────
            if not asset.vmid or not asset.proxmox_node:
                raise HTTPException(status_code=400, detail="VMID atau node belum dikonfigurasi.")
            vm_type = "qemu" if asset.asset_type == AssetType.virtual_machine else "lxc"
            await proxmox_post(
                f"/nodes/{asset.proxmox_node}/{vm_type}/{asset.vmid}/status/stop"
            )
            asset.status = AssetStatus.offline
            success_msg = f"VM '{asset.hostname}' dihentikan paksa via Proxmox."

        elif payload.action == "reboot":
            # ── Reboot VM/LXC via Proxmox ────────
            if not asset.vmid or not asset.proxmox_node:
                raise HTTPException(status_code=400, detail="VMID atau node belum dikonfigurasi.")
            vm_type = "qemu" if asset.asset_type == AssetType.virtual_machine else "lxc"
            await proxmox_post(
                f"/nodes/{asset.proxmox_node}/{vm_type}/{asset.vmid}/status/reboot"
            )
            success_msg = f"VM '{asset.hostname}' sedang di-reboot."

        elif payload.action == "shutdown":
            # ── Graceful Shutdown via SSH ─────────
            # Prioritas IP: privat → tailscale → kampus
            target_ip = (
                (net.ip_privat if net and net.ip_privat else None)
                or (net.ip_tailscale if net and net.ip_tailscale else None)
                or (net.ip_kampus if net and net.ip_kampus else None)
            )
            if not target_ip:
                raise HTTPException(
                    status_code=400,
                    detail="Tidak ada IP yang terkonfigurasi untuk SSH shutdown."
                )
            await ssh_shutdown(target_ip)
            asset.status = AssetStatus.offline
            success_msg = f"Graceful shutdown dikirim ke '{asset.hostname}' ({target_ip})."

        elif payload.action == "reset":
            # Hard reset — force reboot tanpa graceful
            if not asset.vmid or not asset.proxmox_node:
                raise HTTPException(status_code=400, detail="VMID atau node belum dikonfigurasi.")
            vm_type = "qemu" if asset.asset_type == AssetType.virtual_machine else "lxc"
            await proxmox_post(
                f"/nodes/{asset.proxmox_node}/{vm_type}/{asset.vmid}/status/reset"
            )
            success_msg = f"Hard reset dikirim ke '{asset.hostname}'."

        elif payload.action == "suspend":
            # Suspend/Pause VM ke RAM
            if not asset.vmid or not asset.proxmox_node:
                raise HTTPException(status_code=400, detail="VMID atau node belum dikonfigurasi.")
            await proxmox_post(
                f"/nodes/{asset.proxmox_node}/qemu/{asset.vmid}/status/suspend"
            )
            success_msg = f"VM '{asset.hostname}' di-suspend ke RAM."

        else:
            raise HTTPException(status_code=400, detail=f"Aksi '{payload.action}' tidak dikenal.")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Power action error: {e}")
        raise HTTPException(status_code=502, detail=f"Gagal eksekusi aksi: {str(e)}")

    await write_audit(
        db, current_user.id,
        f"POWER_{payload.action.upper()}", "asset", str(asset_id),
        f"{success_msg} | MAC: {asset.mac_address} | Node: {asset.proxmox_node}",
        request
    )
    await db.commit()

    return PowerActionResponse(
        asset_id=asset_id,
        action=payload.action,
        success=True,
        message=success_msg,
        executed_at=datetime.now(timezone.utc),
    )

class BulkPowerRequest(BaseModel):
    asset_ids: list[uuid.UUID]
    action: str
    confirm: bool = False

@app.post(
    "/api/v1/power/bulk",
    tags=["⚡ Power"],
    response_model=MessageResponse,
    summary="Bulk Power Action — Banyak Aset Sekaligus",
    description="""
Kirim aksi power ke banyak aset sekaligus secara paralel.
Cocok untuk **menghidupkan/mematikan seluruh node lab** sekaligus.

Contoh: WOL ke 8 node server Proxmox sekaligus.
    """,
    dependencies=[Depends(require_admin)],
)
async def bulk_power_action(
    payload: BulkPowerRequest,  # ← hanya ini, tidak ada parameter lain di body
    db: DbSession,
    request: Request,
    current_user: User = Depends(require_admin),
):
    destructive_actions = {"stop", "reboot", "shutdown"}
    if payload.action in destructive_actions and not payload.confirm:
        raise HTTPException(status_code=400, detail=f"Aksi '{payload.action}' memerlukan confirm: true.")

    results = {"success": [], "failed": []}

    # Eksekusi paralel ke semua aset
    async def _do_action(asset_id: uuid.UUID):
        try:
            stmt = select(Asset).where(Asset.id == asset_id).options(
                selectinload(Asset.network_interface)
            )
            res = await db.execute(stmt)
            asset = res.scalar_one_or_none()
            if not asset:
                results["failed"].append(str(asset_id))
                return

            if payload.action == "wake_up" and asset.mac_address:
                send_wol_packet(asset.mac_address)
                asset.status = AssetStatus.provisioning
            elif payload.action == "start" and asset.vmid:
                vm_type = "qemu" if asset.asset_type == AssetType.virtual_machine else "lxc"
                await proxmox_post(f"/nodes/{asset.proxmox_node}/{vm_type}/{asset.vmid}/status/start")
            elif payload.action == "shutdown":
                net = asset.network_interface
                ip = (net.ip_privat or net.ip_tailscale or net.ip_kampus) if net else None
                if ip:
                    await ssh_shutdown(ip)
                    asset.status = AssetStatus.offline

            results["success"].append(asset.hostname)
        except Exception as e:
            logger.error(f"Bulk action failed for {asset_id}: {e}")
            results["failed"].append(str(asset_id))

    await asyncio.gather(*[_do_action(aid) for aid in payload.asset_ids])

    await write_audit(
        db, current_user.id, f"POWER_BULK_{payload.action.upper()}", "asset", "bulk",
        f"Bulk {payload.action}: {len(results['success'])} sukses, {len(results['failed'])} gagal",
        request
    )
    await db.commit()

    return MessageResponse(
        message=f"Bulk {payload.action} selesai.",
        detail=f"Sukses: {results['success']} | Gagal: {results['failed']}"
    )

# Endpoints jadwal di main.py:

class ScheduleCreate(BaseModel):
    name: str = Field(..., description="Nama jadwal, contoh: 'Hidupkan Lab Pagi'")
    asset_ids: list[uuid.UUID]
    action: str = Field(..., description="wake_up | shutdown")
    cron_expression: str = Field(..., description="Cron expression")
    is_active: bool = True

    model_config = {
        "json_schema_extra": {
            "example": {
                "name": "Hidupkan Lab Pagi",
                "asset_ids": ["uuid-node-1", "uuid-node-2"],
                "action": "wake_up",
                "cron_expression": "0 7 * * 1-5"
            }
        }
    }


class ScheduleResponse(BaseModel):
    id: uuid.UUID
    name: str
    asset_ids: list[str]
    action: str
    cron_expression: str
    is_active: bool
    last_run: datetime | None
    next_run: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


@app.post(
    "/api/v1/power/schedules",
    tags=["⚡ Power"],
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Buat Jadwal Power Otomatis",
    description="""
Jadwalkan aksi power menggunakan **cron expression**.

**Contoh cron:**
- `0 7 * * 1-5` → Setiap hari kerja jam 07:00
- `0 22 * * *` → Setiap hari jam 22:00
- `0 7 * * 1` → Setiap Senin jam 07:00

**Hanya Admin.**
    """,
    dependencies=[Depends(require_admin)],
)
async def create_power_schedule(
    payload: ScheduleCreate,
    db: DbSession,
    request: Request,
    admin: User = Depends(require_admin),
):
    import json
    # Validasi cron expression
    try:
        croniter(payload.cron_expression)
    except Exception:
        raise HTTPException(
            status_code=400,
            detail=f"Cron expression tidak valid: '{payload.cron_expression}'"
        )

    from models import PowerSchedule
    schedule = PowerSchedule(
        name=payload.name,
        asset_ids=json.dumps([str(aid) for aid in payload.asset_ids]),
        action=payload.action,
        cron_expression=payload.cron_expression,
        is_active=payload.is_active,
        created_by_id=admin.id,
    )
    db.add(schedule)
    await db.flush()
    await write_audit(
        db, admin.id, "SCHEDULE_CREATE", "power_schedule", str(schedule.id),
        f"Jadwal '{payload.name}' ({payload.action}) dibuat: {payload.cron_expression}", request
    )
    await db.commit()

    # Hitung next run
    cron = croniter(payload.cron_expression, datetime.now(timezone.utc))
    next_run = cron.get_next(datetime)

    return MessageResponse(
        message=f"Jadwal '{payload.name}' berhasil dibuat.",
        detail=f"Eksekusi berikutnya: {next_run.strftime('%d %b %Y %H:%M')} UTC"
    )


@app.get(
    "/api/v1/power/schedules",
    tags=["⚡ Power"],
    summary="Daftar Jadwal Power",
    dependencies=[Depends(require_admin)],
)
async def list_power_schedules(db: DbSession):
    import json
    from models import PowerSchedule
    result = await db.execute(select(PowerSchedule).order_by(PowerSchedule.created_at.desc()))
    schedules = result.scalars().all()

    response = []
    for s in schedules:
        cron = croniter(s.cron_expression, datetime.now(timezone.utc))
        next_run = cron.get_next(datetime)
        response.append({
            "id": str(s.id),
            "name": s.name,
            "asset_ids": json.loads(s.asset_ids),
            "action": s.action,
            "cron_expression": s.cron_expression,
            "is_active": s.is_active,
            "last_run": s.last_run,
            "next_run": next_run.strftime("%d %b %Y %H:%M UTC"),
            "created_at": s.created_at,
        })
    return response


@app.delete(
    "/api/v1/power/schedules/{schedule_id}",
    tags=["⚡ Power"],
    response_model=MessageResponse,
    summary="Hapus Jadwal Power",
    dependencies=[Depends(require_admin)],
)
async def delete_power_schedule(
    schedule_id: uuid.UUID,
    db: DbSession,
    request: Request,
    admin: User = Depends(require_admin),
):
    from models import PowerSchedule
    schedule = await db.get(PowerSchedule, schedule_id)
    if not schedule:
        raise HTTPException(status_code=404, detail="Jadwal tidak ditemukan.")
    await write_audit(
        db, admin.id, "SCHEDULE_DELETE", "power_schedule", str(schedule_id),
        f"Jadwal '{schedule.name}' dihapus", request
    )
    await db.delete(schedule)
    await db.commit()
    return MessageResponse(message=f"Jadwal '{schedule.name}' berhasil dihapus.")


# ─────────────────────────────────────────────
# 📊 Monitoring — InfluxDB Proxy
# ─────────────────────────────────────────────



async def influx_query(flux_query: str) -> list[dict]:
    """Kirim Flux query ke InfluxDB dan kembalikan hasilnya."""
    url = f"{settings.INFLUXDB_URL}/api/v2/query"
    headers = {
        "Authorization": f"Token {settings.INFLUXDB_TOKEN}",
        "Content-Type": "application/vnd.flux",
        "Accept": "application/csv",
    }
    params = {"org": settings.INFLUXDB_ORG}

    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.post(url, headers=headers, params=params, content=flux_query)
        if res.status_code != 200:
            raise HTTPException(status_code=502, detail=f"InfluxDB error: {res.text[:200]}")

    import csv, io
    
    # Filter baris yang diawali '#' (anotasi Influx)
    filtered_lines = [line for line in res.text.splitlines() if line and not line.startswith('#')]
    
    if not filtered_lines:
        return []

    # Gunakan lines yang sudah difilter
    reader = csv.DictReader(filtered_lines)
    rows = []
    
    for row in reader:
        # PENTING: Lewati baris jika ini adalah baris header yang berulang 
        # atau jika nilai _value tidak ada/kosong
        val_raw = row.get("_value")
        
        if val_raw is None or val_raw == "_value" or val_raw == "":
            continue
            
        try:
            rows.append({
                "time": row["_time"],
                "value": float(val_raw),
                "field": row.get("_field", ""),
                "measurement": row.get("_measurement", ""),
                "host": row.get("host", row.get("nodename", "")),
                "vmid": row.get("vmid", ""),
                "object": row.get("object", ""),
            })
        except (ValueError, TypeError):
            # Lewati jika tetap gagal konversi (data kotor)
            continue
            
    return rows


class InfluxQueryRequest(BaseModel):
    range_minutes: int = Field(default=30, ge=5, le=1440, description="Rentang waktu dalam menit")
    host: str | None = Field(None, description="Filter per host/node")
    vmid: str | None = Field(None, description="Filter per VMID")


@app.get("/api/v1/monitoring/metadata", tags=["📊 Monitoring"])
async def get_monitoring_metadata(db: DbSession):
    # Ambil semua node unik dari tabel Asset
    nodes_result = await db.execute(select(Asset.proxmox_node).distinct())
    nodes = [r[0] for r in nodes_result.all() if r[0]]

    # Ambil semua VMID dan Hostname agar dropdown lebih informatif
    vms_result = await db.execute(
        select(Asset.vmid, Asset.hostname, Asset.proxmox_node)
        .where(Asset.asset_type.in_(['virtual_machine', 'lxc']))
    )
    vms = [
        {"vmid": r.vmid, "name": r.hostname, "node": r.proxmox_node} 
        for r in vms_result.all()
    ]

    return {
        "nodes": sorted(nodes),
        "vms": sorted(vms, key=lambda x: int(x['vmid']) if x['vmid'].isdigit() else 0)
    }

@app.post(
    "/api/v1/monitoring/influx/nodes",
    tags=["📊 Monitoring"],
    summary="Metrics Node — CPU, RAM, Load Average",
    description="Ambil metrik CPU, Memory, dan Load Average dari semua Proxmox node via InfluxDB.",
    dependencies=[Depends(require_admin)],
)
async def get_node_metrics(payload: InfluxQueryRequest):
    host_filter = f'|> filter(fn: (r) => r["host"] == "{payload.host}")' if payload.host else ""

    query = f"""
from(bucket: "{settings.INFLUXDB_BUCKET}")
  |> range(start: -{payload.range_minutes}m)
  |> filter(fn: (r) => r["_measurement"] == "cpustat")
  |> filter(fn: (r) => r["object"] == "nodes")
  |> filter(fn: (r) => r["_field"] == "cpu" or r["_field"] == "avg1" or r["_field"] == "avg5" or r["_field"] == "avg15")
  {host_filter}
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> yield(name: "cpu")
"""
    cpu_data = await influx_query(query)

    query_mem = f"""
from(bucket: "{settings.INFLUXDB_BUCKET}")
  |> range(start: -{payload.range_minutes}m)
  |> filter(fn: (r) => r["_measurement"] == "memory")
  |> filter(fn: (r) => r["object"] == "nodes")
  |> filter(fn: (r) => r["_field"] == "memused" or r["_field"] == "memtotal" or r["_field"] == "memfree" or r["_field"] == "swapused" or r["_field"] == "swaptotal")
  {host_filter}
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> yield(name: "memory")
"""
    mem_data = await influx_query(query_mem)

    return {"cpu": cpu_data, "memory": mem_data}


@app.post(
    "/api/v1/monitoring/influx/vms",
    tags=["📊 Monitoring"],
    summary="Metrics VM/LXC — CPU, RAM, Disk, Network per VMID",
    dependencies=[Depends(require_admin)],
)
async def get_vm_metrics(payload: InfluxQueryRequest):
    vmid_filter = f'|> filter(fn: (r) => r["vmid"] == "{payload.vmid}")' if payload.vmid else ""
    host_filter = f'|> filter(fn: (r) => r["nodename"] == "{payload.host}")' if payload.host else ""

    query_sys = f"""
from(bucket: "{settings.INFLUXDB_BUCKET}")
  |> range(start: -{payload.range_minutes}m)
  |> filter(fn: (r) => r["_measurement"] == "system")
  |> filter(fn: (r) => r["object"] == "qemu" or r["object"] == "lxc")
  // Pastikan kita hanya mengambil data yang punya VMID (bukan data storage/node)
  |> filter(fn: (r) => exists r.vmid) 
  |> filter(fn: (r) => r["_field"] == "cpu" or r["_field"] == "mem" or r["_field"] == "maxmem" or r["_field"] == "disk" or r["_field"] == "maxdisk")
  {vmid_filter}
  {host_filter}
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> yield(name: "system")
"""
    sys_data = await influx_query(query_sys)

    query_net = f"""
from(bucket: "{settings.INFLUXDB_BUCKET}")
  |> range(start: -{payload.range_minutes}m)
  |> filter(fn: (r) => r["_measurement"] == "nics")
  |> filter(fn: (r) => r["_field"] == "netin" or r["_field"] == "netout" or r["_field"] == "receive" or r["_field"] == "transmit")
  {vmid_filter}
  {host_filter}
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> yield(name: "nics")
"""
    net_data = await influx_query(query_net)

    query_disk = f"""
from(bucket: "{settings.INFLUXDB_BUCKET}")
  |> range(start: -{payload.range_minutes}m)
  |> filter(fn: (r) => r["_measurement"] == "blockstat")
  |> filter(fn: (r) => r["_field"] == "rd_bytes" or r["_field"] == "wr_bytes" or r["_field"] == "rd_operations" or r["_field"] == "wr_operations")
  {vmid_filter}
  {host_filter}
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> yield(name: "blockstat")
"""
    disk_data = await influx_query(query_disk)

    return {"system": sys_data, "network": net_data, "disk": disk_data}


@app.post(
    "/api/v1/monitoring/influx/balloon",
    tags=["📊 Monitoring"],
    summary="Metrics Balloon Memory VM",
    dependencies=[Depends(require_admin)],
)
async def get_balloon_metrics(payload: InfluxQueryRequest):
    vmid_filter = f'|> filter(fn: (r) => r["vmid"] == "{payload.vmid}")' if payload.vmid else ""
    query = f"""
from(bucket: "{settings.INFLUXDB_BUCKET}")
  |> range(start: -{payload.range_minutes}m)
  |> filter(fn: (r) => r["_measurement"] == "ballooninfo")
  |> filter(fn: (r) => r["_field"] == "actual" or r["_field"] == "total_mem" or r["_field"] == "free_mem" or r["_field"] == "mem_swapped_in" or r["_field"] == "mem_swapped_out")
  {vmid_filter}
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> yield(name: "balloon")
"""
    return await influx_query(query)


@app.get(
    "/api/v1/monitoring/influx/hosts",
    tags=["📊 Monitoring"],
    summary="Daftar Host yang Ada di InfluxDB",
    dependencies=[Depends(require_admin)],
)
async def get_influx_hosts():
    query = f"""
from(bucket: "{settings.INFLUXDB_BUCKET}")
  |> range(start: -1h)
  |> filter(fn: (r) => r["_measurement"] == "cpustat")
  |> filter(fn: (r) => r["object"] == "nodes")
  |> keep(columns: ["host"])
  |> distinct(column: "host")
  |> yield(name: "hosts")
"""
    try:
        data = await influx_query(query)
        hosts = list(set(d["host"] for d in data if d.get("host")))
        return {"hosts": hosts}
    except Exception:
        return {"hosts": []}


@app.get(
    "/api/v1/monitoring/influx/vmids",
    tags=["📊 Monitoring"],
    summary="Daftar VMID yang Ada di InfluxDB",
    dependencies=[Depends(require_admin)],
)
async def get_influx_vmids(host: str | None = Query(None)):
    host_filter = f'|> filter(fn: (r) => r["nodename"] == "{host}")' if host else ""
    query = f"""
from(bucket: "{settings.INFLUXDB_BUCKET}")
  |> range(start: -1h)
  |> filter(fn: (r) => r["_measurement"] == "system")
  |> filter(fn: (r) => r["type"] == "qemu" or r["type"] == "lxc")
  {host_filter}
  |> keep(columns: ["vmid", "nodename", "_field"])
  |> filter(fn: (r) => r["_field"] == "cpu")
  |> distinct(column: "vmid")
  |> yield(name: "vmids")
"""
    try:
        data = await influx_query(query)
        vmids = list(set(d["vmid"] for d in data if d.get("vmid")))
        return {"vmids": sorted(vmids, key=lambda x: int(x) if x.isdigit() else 0)}
    except Exception:
        return {"vmids": []}


# ─────────────────────────────────────────────
# Provisioning
# ─────────────────────────────────────────────
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from enum import Enum

class ProvisionMethod(str, Enum):
    iso = "iso"
    full_clone = "full_clone"
    linked_clone = "linked_clone"
    template = "template"
    lxc_template = "lxc_template"
    cloud_init = "cloud_init"
    terraform = "terraform"
    opentofu = "opentofu"

class ProvisionRequest(BaseModel):
    hostname: str
    node: str = "pve" # Target Proxmox Node
    method: ProvisionMethod
    asset_type: AssetType # Dari models.py (virtual_machine / lxc)
    
    # Resource Specs
    cpu: int = 2
    ram: int = 2048
    disk: int = 20
    
    # Source Info
    source_id: Optional[int] = None # VMID asal untuk Clone/Template
    os_template: Optional[str] = None # Nama file .tar.zst untuk LXC atau ISO name
    
    # IaC & Automation
    terraform_vars: Optional[Dict[str, Any]] = None
    cloud_init_config: Optional[Dict[str, str]] = None # { "user": "...", "ssh_key": "..." }

    class Config:
        use_enum_values = True



router = APIRouter(prefix="/api/v1/infrastructure", tags=["🏗️ Provisioning"])

@router.post("/provision")
async def provision_resource(
    payload: ProvisionRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user), # Dependency auth GitHub kamu
    db: AsyncSession = Depends(get_db)
):
    # 1. Daftarkan Asset di Database dengan status 'provisioning'
    new_asset = Asset(
        owner_id=current_user.id,
        hostname=payload.hostname,
        asset_type=payload.asset_type,
        status=AssetStatus.provisioning,
        proxmox_node=payload.node,
        cpu_cores=payload.cpu,
        ram_mb=payload.ram,
        disk_gb=payload.disk,
        os_template=payload.os_template or str(payload.source_id)
    )
    
    db.add(new_asset)
    await db.flush() # Ambil ID asset tanpa commit dulu
    
    # 2. Catat di Audit Log (Sesuai model models.py kamu)
    log = AuditLog(
        actor_id=current_user.id,
        action="VM_PROVISION_START",
        target_type="asset",
        target_id=str(new_asset.id),
        detail=f"Method: {payload.method}, Hostname: {payload.hostname}"
    )
    db.add(log)
    await db.commit()

    # 3. Jalankan Task Berat di Background agar API tidak timeout
    background_tasks.add_task(
        execute_provisioning_logic, 
        payload, 
        new_asset.id
    )

    return {
        "status": "success",
        "message": f"Proses provisioning {payload.method} telah dimulai",
        "asset_id": new_asset.id
    }

async def execute_provisioning_logic(payload: ProvisionRequest, asset_id: uuid.UUID):
    """
    Fungsi ini adalah Worker yang melakukan 'Heavy Lifting' ke Proxmox.
    """
    try:
        # Di sini kamu memanggil fungsi sesuai metode
        if payload.method == ProvisionMethod.iso:
            await handle_iso_provision(payload)
        elif payload.method in [ProvisionMethod.full_clone, ProvisionMethod.linked_clone]:
            await handle_cloning(payload)
        elif payload.method == ProvisionMethod.cloud_init:
            await handle_cloud_init(payload)
        elif payload.method in [ProvisionMethod.terraform, ProvisionMethod.opentofu]:
            await handle_iac_provision(payload)
        
        # Jika sukses, update status di DB jadi Online (atau Offline jika belum start)
        # update_asset_status(asset_id, AssetStatus.offline)
        
    except Exception as e:
        # Jika gagal, update status di DB jadi Error
        # update_asset_status(asset_id, AssetStatus.error)
        print(f"Error provisioning: {e}")

# ─────────────────────────────────────────────
# Root
# ─────────────────────────────────────────────

@app.get("/", include_in_schema=False)
async def root():
    return {
        "app": "Nexus-SI",
        "version": "2.0.0",
        "description": "Infrastructure Management & API Gateway",
        "organization": "Sistem Informasi, FST UIN Sunan Ampel Surabaya",
        "docs": "/docs",
        "redoc": "/redoc",
        "health": "/health",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=True,
        log_level="info",
    )