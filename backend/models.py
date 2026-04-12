"""
Nexus-SI - Infrastructure Management & API Gateway
models.py — SQLAlchemy ORM Models

Fase 1: Identity & Gateway (Tunnel Manager)
Fase 2: Infrastructure & Asset Management

Arsitektur: Modular Monolith | Database: PostgreSQL
Prodi Sistem Informasi, FST UIN Sunan Ampel Surabaya
"""

import uuid
from datetime import datetime, timezone
from enum import Enum as PyEnum
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, relationship, Mapped, mapped_column


# ─────────────────────────────────────────────
# Base
# ─────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ─────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────

class UserRole(str, PyEnum):
    admin = "admin"
    user = "user"


class AssetType(str, PyEnum):
    virtual_machine = "virtual_machine"
    lxc = "lxc"
    physical_node = "physical_node"


class AssetStatus(str, PyEnum):
    online = "online"
    offline = "offline"
    provisioning = "provisioning"
    error = "error"


class TunnelStatus(str, PyEnum):
    active = "active"
    inactive = "inactive"
    degraded = "degraded"


class ServiceStatus(str, PyEnum):
    exposed = "exposed"
    revoked = "revoked"


class OSTemplate(str, PyEnum):
    ubuntu_2404 = "ubuntu-24.04"
    ubuntu_2204 = "ubuntu-22.04"
    debian_12 = "debian-12"
    debian_11 = "debian-11"
    alpine_319 = "alpine-3.19"


# ═══════════════════════════════════════════════════════════════
# FASE 1 — IDENTITY & GATEWAY
# ═══════════════════════════════════════════════════════════════

class User(Base):
    """
    Pengguna sistem Nexus-SI. Autentikasi via GitHub OAuth 2.0.
    Role 'admin' memiliki kendali penuh; 'user' hanya dapat berinteraksi
    dengan resource yang telah didelegasikan Admin.
    """
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    github_username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    github_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    display_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    # role: Mapped[UserRole] = mapped_column(Enum(UserRole), nullable=False, default=UserRole.user)
    # is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # last_login: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    # created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    # updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)
    # created_at = Column(DateTime(timezone=True), server_default=func.now())
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), nullable=False, default=UserRole.user)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    
    # Audit Timestamps - Modern Style
    last_login: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # server_default memastikan database mengisi nilainya otomatis
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        server_default=func.now(), 
        nullable=False
    )
    
    # onupdate memastikan setiap ada perubahan data, waktu akan diperbarui
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        server_default=func.now(), 
        onupdate=func.now(), 
        nullable=False
    )


    # Relasi Fase 1
    tunnel_permissions: Mapped[list["TunnelPermission"]] = relationship(
        "TunnelPermission",
        foreign_keys="TunnelPermission.user_id",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    granted_permissions: Mapped[list["TunnelPermission"]] = relationship(
        "TunnelPermission",
        foreign_keys="TunnelPermission.granted_by_admin_id",
        back_populates="granted_by",
    )
    subdomain_records: Mapped[list["SubdomainRecord"]] = relationship(
        "SubdomainRecord", back_populates="user", cascade="all, delete-orphan"
    )

    # Relasi Fase 2
    assets: Mapped[list["Asset"]] = relationship(
        "Asset", back_populates="owner", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<User github={self.github_username} role={self.role}>"


class CloudflareTunnel(Base):
    """
    Representasi Cloudflare Zero Trust Tunnel yang dikelola Admin.
    Master CF Token disimpan terenkripsi di sisi backend — tidak pernah
    dikirim ke Frontend.
    """
    __tablename__ = "cloudflare_tunnels"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cf_tunnel_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, comment="Cloudflare Tunnel UUID")
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    root_domain: Mapped[str] = mapped_column(String(255), nullable=False, comment="Contoh: 61262.online")
    status: Mapped[TunnelStatus] = mapped_column(Enum(TunnelStatus), nullable=False, default=TunnelStatus.active)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_admin_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    permissions: Mapped[list["TunnelPermission"]] = relationship(
        "TunnelPermission", back_populates="tunnel", cascade="all, delete-orphan"
    )
    subdomain_records: Mapped[list["SubdomainRecord"]] = relationship(
        "SubdomainRecord", back_populates="tunnel", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<CloudflareTunnel name={self.name} domain={self.root_domain}>"


class TunnelPermission(Base):
    """
    RBAC — Delegasi akses Tunnel dari Admin ke User.
    Menentukan berapa subdomain (kuota) yang boleh dibuat User
    pada Tunnel tertentu.
    """
    __tablename__ = "tunnel_permissions"
    __table_args__ = (
        UniqueConstraint("user_id", "tunnel_id", name="uq_user_tunnel"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    tunnel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("cloudflare_tunnels.id", ondelete="CASCADE"), nullable=False)
    granted_by_admin_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    max_subdomains: Mapped[int] = mapped_column(Integer, nullable=False, default=2, comment="Kuota maks subdomain yang bisa didaftarkan User")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(
        "User", 
        foreign_keys=[user_id], 
        back_populates="tunnel_permissions"
    )
    tunnel: Mapped["CloudflareTunnel"] = relationship("CloudflareTunnel", back_populates="permissions")
    granted_by: Mapped["User"] = relationship("User", foreign_keys=[granted_by_admin_id], back_populates="granted_permissions")

    def __repr__(self) -> str:
        return f"<TunnelPermission user={self.user_id} tunnel={self.tunnel_id} quota={self.max_subdomains}>"


class SubdomainRecord(Base):
    """
    Rekaman subdomain yang telah didaftarkan User melalui Nexus-SI.
    Setiap record merepresentasikan satu ingress rule aktif di Cloudflare.
    """
    __tablename__ = "subdomain_records"
    __table_args__ = (
        UniqueConstraint("tunnel_id", "subdomain", name="uq_tunnel_subdomain"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    tunnel_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("cloudflare_tunnels.id", ondelete="CASCADE"), nullable=False)
    asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True, comment="Opsional: link ke asset inventaris")
    subdomain: Mapped[str] = mapped_column(String(100), nullable=False, comment="Contoh: tugasakhir (tanpa domain)")
    target_internal_ip: Mapped[str] = mapped_column(String(50), nullable=False, comment="IP internal target, misal 10.0.1.15")
    target_port: Mapped[int] = mapped_column(Integer, nullable=False, default=80)
    public_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True, comment="URL publik hasil expose, diisi otomatis backend")
    status: Mapped[ServiceStatus] = mapped_column(Enum(ServiceStatus), nullable=False, default=ServiceStatus.exposed)
    uptime_percentage: Mapped[Optional[float]] = mapped_column(Float, nullable=True, comment="Dari Uptime Kuma, 0–100")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="subdomain_records")
    tunnel: Mapped["CloudflareTunnel"] = relationship("CloudflareTunnel", back_populates="subdomain_records")
    asset: Mapped[Optional["Asset"]] = relationship("Asset", back_populates="exposed_services")

    def __repr__(self) -> str:
        return f"<SubdomainRecord {self.subdomain}.{self.tunnel_id} -> {self.target_internal_ip}:{self.target_port}>"


# ═══════════════════════════════════════════════════════════════
# FASE 2 — INFRASTRUCTURE & ASSET MANAGEMENT
# ═══════════════════════════════════════════════════════════════

class Asset(Base):
    """
    Entitas induk (abstract via discriminator) untuk semua aset infrastruktur:
    Virtual Machine, LXC Container, dan Physical Node.
    Satu record Asset memiliki satu NetworkInterface dan bisa
    memiliki banyak CredentialVault.
    """
    __tablename__ = "assets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    asset_type: Mapped[AssetType] = mapped_column(Enum(AssetType), nullable=False)
    hostname: Mapped[str] = mapped_column(String(150), nullable=False, unique=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[AssetStatus] = mapped_column(Enum(AssetStatus), nullable=False, default=AssetStatus.offline)
    mac_address: Mapped[Optional[str]] = mapped_column(String(17), nullable=True, comment="Format: AA:BB:CC:DD:EE:FF")
    proxmox_node: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, comment="Nama node Proxmox tempat VM/LXC berjalan")
    location: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, comment="Untuk Physical Node: lokasi fisik lab")
    tags: Mapped[Optional[str]] = mapped_column(String(500), nullable=True, comment="Comma-separated tags")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    # Discriminator columns per type (nullable, hanya relevan sesuai asset_type)
    # VirtualMachine & LXC
    vmid: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, comment="Proxmox VMID")
    cpu_cores: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    ram_mb: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    disk_gb: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    os_template: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    cloud_init_user: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, default="ubuntu")

    # Relasi
    owner: Mapped["User"] = relationship("User", back_populates="assets")
    network_interface: Mapped[Optional["NetworkInterface"]] = relationship(
        "NetworkInterface", back_populates="asset",
        uselist=False, cascade="all, delete-orphan"
    )
    credentials: Mapped[list["CredentialVault"]] = relationship(
        "CredentialVault", back_populates="asset", cascade="all, delete-orphan"
    )
    exposed_services: Mapped[list["SubdomainRecord"]] = relationship(
        "SubdomainRecord", back_populates="asset"
    )

    def __repr__(self) -> str:
        return f"<Asset type={self.asset_type} hostname={self.hostname} status={self.status}>"


class NetworkInterface(Base):
    """
    Multi-IP per Asset: Kampus (DHCP /22), Privat (pfSense /8), Tailscale (100.x).
    Setiap Asset memiliki tepat satu NetworkInterface (Composition).
    """
    __tablename__ = "network_interfaces"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    asset_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, unique=True)
    ip_kampus: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, comment="IP dari subnet Kampus /22, DHCP")
    ip_privat: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, comment="IP statis dari pfSense /8")
    ip_tailscale: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, comment="IP overlay VPN Tailscale 100.x.x.x")
    tailscale_hostname: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    asset: Mapped["Asset"] = relationship("Asset", back_populates="network_interface")

    def __repr__(self) -> str:
        return (
            f"<NetworkInterface kampus={self.ip_kampus} "
            f"privat={self.ip_privat} tailscale={self.ip_tailscale}>"
        )


class CredentialVault(Base):
    """
    Vault Kredensial terenkripsi per Asset (Composition).
    Password hanya bisa didekripsi setelah Admin memasukkan Master PIN.
    Enkripsi: AES-256-GCM via cryptography.fernet.
    """
    __tablename__ = "credential_vaults"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    asset_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("assets.id", ondelete="CASCADE"), nullable=False)
    label: Mapped[str] = mapped_column(String(150), nullable=False, comment="Contoh: root, postgres, app_user")
    username: Mapped[str] = mapped_column(String(150), nullable=False)
    encrypted_password: Mapped[str] = mapped_column(Text, nullable=False, comment="AES-256 encrypted, Fernet token")
    auth_type: Mapped[str] = mapped_column(String(50), nullable=False, default="password", comment="password | ssh_key | token")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    asset: Mapped["Asset"] = relationship("Asset", back_populates="credentials")

    def __repr__(self) -> str:
        return f"<CredentialVault label={self.label} user={self.username} asset={self.asset_id}>"


class SystemConfig(Base):
    """
    Konfigurasi sistem dan API Key pihak ketiga (terenkripsi).
    Dikelola di halaman Settings > API Integrations.
    Keys: cloudflare_master_token, proxmox_api_token,
           tailscale_api_key, uptime_kuma_url, vault_master_pin_hash
    """
    __tablename__ = "system_configs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    key: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    encrypted_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True, comment="Nilai terenkripsi Fernet")
    plain_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True, comment="Nilai plain untuk config non-sensitif")
    is_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    def __repr__(self) -> str:
        return f"<SystemConfig key={self.key}>"


class AuditLog(Base):
    """
    Log audit seluruh aksi kritis dalam sistem (Power Management,
    revoke tunnel, provisioning, dll.) untuk kebutuhan tracing.
    """
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(200), nullable=False, comment="Contoh: TUNNEL_GRANT, VM_PROVISION, POWER_WOL")
    target_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, comment="Contoh: asset, tunnel_permission, subdomain_record")
    target_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True, comment="JSON atau deskripsi detail aksi")
    ip_address: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)

    actor: Mapped[Optional["User"]] = relationship("User")

    def __repr__(self) -> str:
        return f"<AuditLog action={self.action} actor={self.actor_id}>"







# Tambahkan model di models.py:
# (tambahkan setelah AuditLog)

class PowerSchedule(Base):
    __tablename__ = "power_schedules"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    asset_ids: Mapped[str] = mapped_column(Text, nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    cron_expression: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_run: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)