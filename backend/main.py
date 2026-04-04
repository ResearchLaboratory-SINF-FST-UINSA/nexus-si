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

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, func, delete, update
from sqlalchemy.orm import selectinload

from database import DbSession, check_db_connection, get_db_stats, init_db, dispose_db
from models import (
    Asset,
    AssetStatus,
    AssetType,
    AuditLog,
    CloudflareTunnel,
    CredentialVault,
    NetworkInterface,
    OSTemplate,
    ServiceStatus,
    SubdomainRecord,
    SystemConfig,
    TunnelPermission,
    TunnelStatus,
    User,
    UserRole,
)
from app.core.config import settings
# ─────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("nexus_si")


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
    admin_pin: str = Field(..., min_length=4, max_length=8, description="PIN Admin untuk dekripsi Vault")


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
)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: DbSession = None,  # Menggunakan DbSession yang sudah di-import
) -> User:
    """
    Validasi JWT Bearer token dan kembalikan User aktif.

    **Production:** Verifikasi signature JWT, cek expiry, load User dari DB.
    **Development (stub):** Selalu kembalikan admin user.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token autentikasi tidak ditemukan. Silakan login via GitHub OAuth.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    # TODO: Decode + verify JWT, load user from DB
    return _MOCK_ADMIN_USER


async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Pastikan user yang mengakses endpoint adalah Admin."""
    if current_user.role != UserRole.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akses ditolak. Hanya Admin yang dapat mengakses endpoint ini.",
        )
    return current_user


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


@app.post(
    "/api/v1/auth/github/callback",
    tags=["🔐 Auth"],
    response_model=TokenResponse,
    summary="Tukar GitHub Code → JWT Nexus-SI",
    description="""
Endpoint yang dipanggil setelah GitHub mengarahkan kembali ke aplikasi.
Backend akan:
1. Menukar `code` dengan GitHub Access Token.
2. Mengambil data profil user dari GitHub API.
3. Membuat/memperbarui record User di database.
4. Menerbitkan JWT internal Nexus-SI.

**Tidak memerlukan autentikasi** — ini adalah entry point sistem.
    """,
    status_code=status.HTTP_200_OK,
)
async def github_callback(payload: GitHubOAuthRequest, db: DbSession):
    # TODO: Exchange code with GitHub API, upsert User, generate JWT
    # Stub response untuk development
    mock_user = UserResponse(
        id=uuid.uuid4(),
        github_username="mahasiswa-a",
        email="mahasiswa@student.uinsa.ac.id",
        display_name="Mahasiswa A",
        avatar_url="https://avatars.githubusercontent.com/u/257044295?v=4&size=64",
        role=UserRole.user,
        is_active=True,
        last_login=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
    )
    return TokenResponse(
        access_token="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.stub",
        token_type="bearer",
        expires_in=86400,
        user=mock_user,
    )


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
async def update_user_role(user_id: uuid.UUID, payload: UserUpdateRole, db: DbSession):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} tidak ditemukan.")
    user.role = payload.role
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@app.delete(
    "/api/v1/users/{user_id}",
    tags=["👤 Users"],
    response_model=MessageResponse,
    summary="Nonaktifkan User",
    description="Soft-delete (nonaktifkan) user. **Hanya Admin.**",
    dependencies=[Depends(require_admin)],
)
async def deactivate_user(user_id: uuid.UUID, db: DbSession):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} tidak ditemukan.")
    user.is_active = False
    await db.commit()
    return MessageResponse(message=f"User {user.github_username} telah dinonaktifkan.")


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
async def create_tunnel(payload: TunnelCreate, db: DbSession, admin: User = Depends(require_admin)):
    tunnel = CloudflareTunnel(
        cf_tunnel_id=payload.cf_tunnel_id,
        name=payload.name,
        root_domain=payload.root_domain,
        description=payload.description,
        created_by_admin_id=admin.id,
    )
    db.add(tunnel)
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
async def delete_tunnel(tunnel_id: uuid.UUID, db: DbSession):
    tunnel = await db.get(CloudflareTunnel, tunnel_id)
    if not tunnel:
        raise HTTPException(status_code=404, detail="Tunnel tidak ditemukan.")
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
async def grant_tunnel_access(
    payload: GrantPermissionRequest,
    db: DbSession,
    admin: User = Depends(require_admin),
):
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
async def revoke_tunnel_access(permission_id: uuid.UUID, db: DbSession):
    perm = await db.get(TunnelPermission, permission_id)
    if not perm:
        raise HTTPException(status_code=404, detail="Permission tidak ditemukan.")
    perm.is_active = False
    perm.revoked_at = datetime.now(timezone.utc)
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
async def expose_service(
    payload: ExposeServiceRequest,
    db: DbSession,
    current_user: User = Depends(get_current_user),
):
    # Cek permission aktif
    perm_result = await db.execute(
        select(TunnelPermission).where(
            TunnelPermission.user_id == current_user.id,
            TunnelPermission.tunnel_id == payload.tunnel_id,
            TunnelPermission.is_active == True,
        )
    )
    permission = perm_result.scalar_one_or_none()
    if not permission:
        raise HTTPException(
            status_code=403,
            detail="Anda tidak memiliki izin aktif untuk tunnel ini. Hubungi Admin.",
        )

    # Cek kuota
    count_result = await db.execute(
        select(func.count()).where(
            SubdomainRecord.user_id == current_user.id,
            SubdomainRecord.tunnel_id == payload.tunnel_id,
            SubdomainRecord.status == ServiceStatus.exposed,
        )
    )
    current_count = count_result.scalar()
    if current_count >= permission.max_subdomains:
        raise HTTPException(
            status_code=429,
            detail=f"Kuota subdomain Anda penuh ({permission.max_subdomains} maks). Hubungi Admin untuk menambah kuota.",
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

    # TODO: Panggil CloudflareGatewayService.addIngressRule(...)

    record = SubdomainRecord(
        user_id=current_user.id,
        tunnel_id=payload.tunnel_id,
        asset_id=payload.asset_id,
        subdomain=payload.subdomain,
        target_internal_ip=payload.target_internal_ip,
        target_port=payload.target_port,
        public_url=public_url,
    )
    db.add(record)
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
async def revoke_service(
    service_id: uuid.UUID,
    db: DbSession,
    current_user: User = Depends(get_current_user),
):
    record = await db.get(SubdomainRecord, service_id)
    if not record:
        raise HTTPException(status_code=404, detail="Layanan tidak ditemukan.")
    if current_user.role != UserRole.admin and record.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Anda tidak berhak mencabut layanan milik user lain.")

    # TODO: Panggil CloudflareGatewayService.removeIngressRule(...)
    record.status = ServiceStatus.revoked
    record.revoked_at = datetime.now(timezone.utc)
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
async def create_asset(payload: AssetCreate, db: DbSession, admin: User = Depends(require_admin)):
    asset = Asset(
        owner_id=admin.id,
        **payload.model_dump(exclude_none=True),
    )
    db.add(asset)
    await db.flush()

    # Buat NetworkInterface kosong untuk aset baru
    net = NetworkInterface(asset_id=asset.id)
    db.add(net)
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
    stmt = select(Asset).options(selectinload(Asset.network_interface))
    if asset_type:
        stmt = stmt.where(Asset.asset_type == asset_type)
    if asset_status:
        stmt = stmt.where(Asset.status == asset_status)
    if proxmox_node:
        stmt = stmt.where(Asset.proxmox_node == proxmox_node)
    result = await db.execute(stmt)
    assets = result.scalars().all()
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


@app.patch(
    "/api/v1/assets/{asset_id}/network",
    tags=["🖥️ Assets"],
    response_model=NetworkInterfaceResponse,
    summary="Update Multi-IP Aset",
    description="Update IP Kampus, Privat, dan/atau Tailscale untuk aset. **Hanya Admin.**",
    dependencies=[Depends(require_admin)],
)
async def update_asset_network(asset_id: uuid.UUID, payload: NetworkInterfaceUpdate, db: DbSession):
    asset = await db.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Aset tidak ditemukan.")
    net = await db.get(NetworkInterface, {"asset_id": asset_id})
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
async def delete_asset(asset_id: uuid.UUID, db: DbSession):
    asset = await db.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Aset tidak ditemukan.")
    hostname = asset.hostname
    await db.delete(asset)
    await db.commit()
    return MessageResponse(message=f"Aset '{hostname}' berhasil dihapus dari inventaris.")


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

@app.post(
    "/api/v1/assets/{asset_id}/power",
    tags=["⚡ Power"],
    response_model=PowerActionResponse,
    summary="Eksekusi Power Action",
    description="""
Kendalikan status daya aset infrastruktur dari jarak jauh.

| Aksi | Deskripsi | Konfirmasi diperlukan |
|------|-----------|----------------------|
| `wake_up` | Kirim Magic Packet WOL ke MAC Address | ❌ |
| `start` | Start VM/LXC via Proxmox API | ❌ |
| `stop` | Stop VM/LXC via Proxmox API | ✅ |
| `reboot` | Reboot VM/LXC via Proxmox API | ✅ |
| `shutdown` | Graceful Shutdown via Remote SSH | ✅ |

> ⚠️ Aksi `stop`, `reboot`, `shutdown` memerlukan `confirm: true` di payload.

**Hanya Admin.**
    """,
    dependencies=[Depends(require_admin)],
)
async def power_action(asset_id: uuid.UUID, payload: PowerActionRequest, db: DbSession):
    asset = await db.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Aset tidak ditemukan.")

    destructive_actions = {"stop", "reboot", "shutdown"}
    if payload.action in destructive_actions and not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail=f"Aksi '{payload.action}' memerlukan `confirm: true`. Pastikan Anda yakin sebelum melanjutkan.",
        )

    # TODO: Route ke PowerManagementService
    # - wake_up → sendMagicPacket(asset.mac_address)
    # - start/stop/reboot → Proxmox API
    # - shutdown → executeSSHShutdown(asset.network_interface.ip_privat or ip_tailscale)

    success_msg = {
        "wake_up": f"Magic Packet WOL terkirim ke {asset.mac_address}.",
        "start": f"VM/LXC '{asset.hostname}' sedang dihidupkan via Proxmox.",
        "stop": f"VM/LXC '{asset.hostname}' sedang dimatikan via Proxmox.",
        "reboot": f"VM/LXC '{asset.hostname}' sedang di-reboot.",
        "shutdown": f"Graceful Shutdown dikirim ke '{asset.hostname}' via SSH.",
    }.get(payload.action, "Aksi tidak dikenal.")

    # Log audit
    log = AuditLog(
        actor_id=None,  # TODO: isi dari current_user
        action=f"POWER_{payload.action.upper()}",
        target_type="asset",
        target_id=str(asset_id),
        detail=f"Action: {payload.action} | Asset: {asset.hostname}",
    )
    db.add(log)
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

@app.post(
    "/api/v1/assets/{asset_id}/credentials",
    tags=["🔒 Vault"],
    response_model=CredentialResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tambah Kredensial ke Vault",
    description="""
Simpan kredensial (password/SSH key) untuk aset tertentu.
Password akan **dienkripsi AES-256 (Fernet)** sebelum disimpan ke database.
**Hanya Admin.**
    """,
    dependencies=[Depends(require_admin)],
)
async def add_credential(asset_id: uuid.UUID, payload: CredentialCreate, db: DbSession):
    asset = await db.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Aset tidak ditemukan.")

    # TODO: Enkripsi payload.password dengan Fernet + Master Key dari SystemConfig
    encrypted = f"ENCRYPTED:{payload.password}"  # Stub — ganti dengan implementasi nyata

    cred = CredentialVault(
        asset_id=asset_id,
        label=payload.label,
        username=payload.username,
        encrypted_password=encrypted,
        auth_type=payload.auth_type,
        notes=payload.notes,
    )
    db.add(cred)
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


@app.post(
    "/api/v1/assets/{asset_id}/credentials/{credential_id}/decrypt",
    tags=["🔒 Vault"],
    response_model=CredentialDecryptedResponse,
    summary="Dekripsi & Reveal Password (PIN Required)",
    description="""
Dekripsi dan tampilkan password kredensial.
Admin **harus memasukkan Master PIN** yang sudah dikonfigurasi di Settings > Security & Vault.

Jika PIN salah, endpoint mengembalikan `403 Forbidden`.
**Hanya Admin.**
    """,
    dependencies=[Depends(require_admin)],
)
async def decrypt_credential(
    asset_id: uuid.UUID,
    credential_id: uuid.UUID,
    payload: VaultDecryptRequest,
    db: DbSession,
):
    cred = await db.get(CredentialVault, credential_id)
    if not cred or cred.asset_id != asset_id:
        raise HTTPException(status_code=404, detail="Kredensial tidak ditemukan.")

    # TODO: Verifikasi PIN dengan SystemConfig vault_master_pin_hash
    # TODO: Dekripsi cred.encrypted_password dengan Fernet
    if payload.admin_pin != "1234":  # Stub — ganti dengan logika nyata
        raise HTTPException(status_code=403, detail="PIN Admin salah. Akses Vault ditolak.")

    decrypted_password = cred.encrypted_password.replace("ENCRYPTED:", "")  # Stub

    return CredentialDecryptedResponse(
        **CredentialResponse.model_validate(cred).model_dump(),
        password=decrypted_password,
    )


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