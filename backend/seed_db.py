"""
Nexus-SI — seed_db.py
Isi database dengan data demo realistis untuk development & testing.

Jalankan:
    python seed_db.py

Data yang dibuat:
  Fase 1: 1 Admin + 3 User mahasiswa, 2 Cloudflare Tunnel,
          RBAC permission, 4 SubdomainRecord aktif
  Fase 2: 5 Asset (2 VM, 1 LXC, 1 Physical Node + 1 VM offline),
          NetworkInterface Multi-IP, CredentialVault,
          SystemConfig API Keys, AuditLog
"""

import asyncio
import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from database import AsyncSessionLocal, init_db
# Tambahkan ini di bagian import
from app.core.config import settings
from models import (
    Asset,
    AssetStatus,
    AssetType,
    AuditLog,
    CloudflareTunnel,
    CredentialVault,
    NetworkInterface,
    ServiceStatus,
    SubdomainRecord,
    SystemConfig,
    TunnelPermission,
    TunnelStatus,
    User,
    UserRole,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger("nexus_si.seed")


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ═══════════════════════════════════════════════════════════════
# Seed Data
# ═══════════════════════════════════════════════════════════════

async def seed_users(db: AsyncSession) -> dict[str, User]:
    """Buat 1 Admin (dari ENV) + 3 Mahasiswa + 1 Dosen."""
    users_data = [
        {
            "id": uuid.UUID("00000000-0000-0000-0000-000000000001"),
            "github_username": settings.ADMIN_GITHUB_USERNAME, # AMBIL DARI ENV
            "github_id": settings.ADMIN_GITHUB_ID,             # AMBIL DARI ENV
            "email": settings.ADMIN_EMAIL,                     # AMBIL DARI ENV
            "display_name": settings.ADMIN_DISPLAY_NAME,       # AMBIL DARI ENV
            "avatar_url": f"https://avatars.githubusercontent.com/u/{settings.ADMIN_GITHUB_ID}",
            "role": UserRole.admin,
            "last_login": _now(),
        },
        {
            "id": uuid.UUID("00000000-0000-0000-0000-000000000002"),
            "github_username": "dosen-aziz",
            "github_id": "10000002",
            "email": "aziz@uinsa.ac.id",
            "display_name": "Dr. Aziz Rahman, M.Kom",
            "avatar_url": "https://avatars.githubusercontent.com/u/10000002",
            "role": UserRole.admin,
            "last_login": _now() - timedelta(hours=2),
        },
        {
            "id": uuid.UUID("00000000-0000-0000-0000-000000000003"),
            "github_username": "mahasiswa-ali",
            "github_id": "10000003",
            "email": "ali@student.uinsa.ac.id",
            "display_name": "Ali Firmansyah",
            "avatar_url": "https://avatars.githubusercontent.com/u/10000003",
            "role": UserRole.user,
            "last_login": _now() - timedelta(hours=1),
        },
        {
            "id": uuid.UUID("00000000-0000-0000-0000-000000000004"),
            "github_username": "mahasiswa-budi",
            "github_id": "10000004",
            "email": "budi@student.uinsa.ac.id",
            "display_name": "Budi Santoso",
            "avatar_url": "https://avatars.githubusercontent.com/u/10000004",
            "role": UserRole.user,
            "last_login": _now() - timedelta(days=1),
        },
        {
            "id": uuid.UUID("00000000-0000-0000-0000-000000000005"),
            "github_username": "mahasiswa-citra",
            "github_id": "10000005",
            "email": "citra@student.uinsa.ac.id",
            "display_name": "Citra Dewi",
            "avatar_url": "https://avatars.githubusercontent.com/u/10000005",
            "role": UserRole.user,
            "last_login": _now() - timedelta(hours=6),
        },
    ]

    users: dict[str, User] = {}
    for data in users_data:
        user = User(**data)
        db.add(user)
        users[data["github_username"]] = user
        logger.info(f"  👤 User: {data['github_username']} [{data['role'].value}]")

    await db.flush()
    return users


async def seed_tunnels(db: AsyncSession, users: dict[str, User]) -> dict[str, CloudflareTunnel]:
    from app.core.config import settings # Impor settings di sini
    """Buat 2 Cloudflare Tunnel."""
    tunnels_data = [
        {
            "id": uuid.UUID("00000000-0000-0000-0001-000000000001"),
            "cf_tunnel_id": settings.CF_DEFAULT_TUNNEL_ID,
            "name": "Tunnel Lab SI Utama",
            "root_domain": "61262.online",
            "status": TunnelStatus.active,
            "description": "Tunnel utama untuk mahasiswa Prodi SI — expose layanan tugas akhir",
            "created_by_admin_id": users["superadmin-nexus"].id,
        },
        {
            "id": uuid.UUID("00000000-0000-0000-0001-000000000002"),
            "cf_tunnel_id": "aaaa2222-bbbb-cccc-dddd-eeeeeeee0002",
            "name": "Tunnel Dosen & Riset",
            "root_domain": "uinsa-si.dev",
            "status": TunnelStatus.active,
            "description": "Tunnel khusus dosen untuk demo penelitian dan showcase produk",
            "created_by_admin_id": users["dosen-aziz"].id,
        },
    ]

    tunnels: dict[str, CloudflareTunnel] = {}
    for data in tunnels_data:
        tunnel = CloudflareTunnel(**data)
        db.add(tunnel)
        tunnels[data["name"]] = tunnel
        logger.info(f"  🌐 Tunnel: {data['name']} ({data['root_domain']})")

    await db.flush()
    return tunnels


async def seed_permissions(
    db: AsyncSession,
    users: dict[str, User],
    tunnels: dict[str, CloudflareTunnel],
) -> dict[str, TunnelPermission]:
    """Delegasikan akses Tunnel ke Mahasiswa (RBAC)."""
    tunnel_utama = tunnels["Tunnel Lab SI Utama"]
    tunnel_riset = tunnels["Tunnel Dosen & Riset"]
    admin = users["superadmin-nexus"]

    perms_data = [
        # Ali: 2 kuota di tunnel utama
        {
            "id": uuid.UUID("00000000-0000-0000-0002-000000000001"),
            "user_id": users["mahasiswa-ali"].id,
            "tunnel_id": tunnel_utama.id,
            "granted_by_admin_id": admin.id,
            "max_subdomains": 2,
            "is_active": True,
            "notes": "Untuk Tugas Akhir semester genap 2025/2026",
        },
        # Budi: 1 kuota di tunnel utama
        {
            "id": uuid.UUID("00000000-0000-0000-0002-000000000002"),
            "user_id": users["mahasiswa-budi"].id,
            "tunnel_id": tunnel_utama.id,
            "granted_by_admin_id": admin.id,
            "max_subdomains": 1,
            "is_active": True,
            "notes": "Proyek PKM semester ini",
        },
        # Citra: akses tunnel riset dosen (sudah direvoke)
        {
            "id": uuid.UUID("00000000-0000-0000-0002-000000000003"),
            "user_id": users["mahasiswa-citra"].id,
            "tunnel_id": tunnel_riset.id,
            "granted_by_admin_id": users["dosen-aziz"].id,
            "max_subdomains": 3,
            "is_active": False,
            "revoked_at": _now() - timedelta(days=7),
            "notes": "Akses dicabut setelah presentasi sidang",
        },
        # Citra: akses tunnel utama (aktif)
        {
            "id": uuid.UUID("00000000-0000-0000-0002-000000000004"),
            "user_id": users["mahasiswa-citra"].id,
            "tunnel_id": tunnel_utama.id,
            "granted_by_admin_id": admin.id,
            "max_subdomains": 2,
            "is_active": True,
            "notes": "Akses baru pasca sidang untuk maintenance",
        },
    ]

    perms: dict[str, TunnelPermission] = {}
    for data in perms_data:
        perm = TunnelPermission(**data)
        db.add(perm)
        logger.info(f"  🔑 Permission: user {data['user_id']} → tunnel {'aktif' if data['is_active'] else 'revoked'}")

    await db.flush()
    return perms


async def seed_subdomains(
    db: AsyncSession,
    users: dict[str, User],
    tunnels: dict[str, CloudflareTunnel],
) -> None:
    """Buat SubdomainRecord yang sudah di-expose ke Cloudflare."""
    tunnel_utama = tunnels["Tunnel Lab SI Utama"]

    records = [
        SubdomainRecord(
            id=uuid.UUID("00000000-0000-0000-0003-000000000001"),
            user_id=users["mahasiswa-ali"].id,
            tunnel_id=tunnel_utama.id,
            subdomain="tugasakhir",
            target_internal_ip="10.0.1.15",
            target_port=3000,
            public_url="https://tugasakhir.61262.online",
            status=ServiceStatus.exposed,
            uptime_percentage=99,
        ),
        SubdomainRecord(
            id=uuid.UUID("00000000-0000-0000-0003-000000000002"),
            user_id=users["mahasiswa-ali"].id,
            tunnel_id=tunnel_utama.id,
            subdomain="api-ta",
            target_internal_ip="10.0.1.15",
            target_port=8080,
            public_url="https://api-ta.61262.online",
            status=ServiceStatus.exposed,
            uptime_percentage=98,
        ),
        SubdomainRecord(
            id=uuid.UUID("00000000-0000-0000-0003-000000000003"),
            user_id=users["mahasiswa-budi"].id,
            tunnel_id=tunnel_utama.id,
            subdomain="pkm-budi",
            target_internal_ip="10.0.1.22",
            target_port=80,
            public_url="https://pkm-budi.61262.online",
            status=ServiceStatus.exposed,
            uptime_percentage=100,
        ),
        SubdomainRecord(
            id=uuid.UUID("00000000-0000-0000-0003-000000000004"),
            user_id=users["mahasiswa-citra"].id,
            tunnel_id=tunnel_utama.id,
            subdomain="portofolio-citra",
            target_internal_ip="10.0.1.30",
            target_port=5173,
            public_url="https://portofolio-citra.61262.online",
            status=ServiceStatus.exposed,
            uptime_percentage=97,
        ),
        # Sudah direvoke
        SubdomainRecord(
            id=uuid.UUID("00000000-0000-0000-0003-000000000005"),
            user_id=users["mahasiswa-citra"].id,
            tunnel_id=tunnel_utama.id,
            subdomain="old-app",
            target_internal_ip="10.0.1.30",
            target_port=3001,
            public_url="https://old-app.61262.online",
            status=ServiceStatus.revoked,
            revoked_at=_now() - timedelta(days=3),
        ),
    ]
    for r in records:
        db.add(r)
        logger.info(f"  🚀 Service: {r.public_url} [{r.status.value}]")
    await db.flush()


async def seed_assets(db: AsyncSession, users: dict[str, User]) -> dict[str, Asset]:
    """Buat 5 aset infrastruktur dengan NetworkInterface."""
    admin = users["superadmin-nexus"]

    assets_data = [
        {
            "meta": {
                "id": uuid.UUID("00000000-0000-0000-0004-000000000001"),
                "owner_id": admin.id,
                "asset_type": AssetType.virtual_machine,
                "hostname": "vm-webserver-01",
                "description": "Web server utama untuk deployment aplikasi mahasiswa",
                "status": AssetStatus.online,
                "mac_address": "BC:24:11:AA:BB:01",
                "proxmox_node": "pve-node-1",
                "vmid": 201,
                "cpu_cores": 4,
                "ram_mb": 4096,
                "disk_gb": 50,
                "os_template": "ubuntu-24.04",
                "cloud_init_user": "ubuntu",
                "tags": "web,production,nginx",
            },
            "network": {
                "ip_kampus": "192.168.1.101",
                "ip_privat": "10.0.1.15",
                "ip_tailscale": "100.64.0.10",
                "tailscale_hostname": "vm-webserver-01",
            },
            "credentials": [
                {"label": "root", "username": "root", "password": "s3cur3P@ss!"},
                {"label": "ubuntu", "username": "ubuntu", "password": "ubuntu_p@ss"},
            ],
        },
        {
            "meta": {
                "id": uuid.UUID("00000000-0000-0000-0004-000000000002"),
                "owner_id": admin.id,
                "asset_type": AssetType.virtual_machine,
                "hostname": "vm-database-01",
                "description": "Database server PostgreSQL untuk seluruh layanan prodi",
                "status": AssetStatus.online,
                "mac_address": "BC:24:11:AA:BB:02",
                "proxmox_node": "pve-node-1",
                "vmid": 202,
                "cpu_cores": 2,
                "ram_mb": 8192,
                "disk_gb": 100,
                "os_template": "ubuntu-22.04",
                "cloud_init_user": "ubuntu",
                "tags": "database,postgresql,production",
            },
            "network": {
                "ip_kampus": None,
                "ip_privat": "10.0.1.20",
                "ip_tailscale": "100.64.0.11",
                "tailscale_hostname": "vm-database-01",
            },
            "credentials": [
                {"label": "postgres", "username": "postgres", "password": "pg_S3cret!"},
                {"label": "app_user", "username": "nexus_app", "password": "app_db_P@ss"},
            ],
        },
        {
            "meta": {
                "id": uuid.UUID("00000000-0000-0000-0004-000000000003"),
                "owner_id": admin.id,
                "asset_type": AssetType.lxc,
                "hostname": "lxc-monitoring-01",
                "description": "Uptime Kuma & monitoring stack",
                "status": AssetStatus.online,
                "mac_address": "BC:24:11:AA:BB:03",
                "proxmox_node": "pve-node-2",
                "vmid": 300,
                "cpu_cores": 1,
                "ram_mb": 512,
                "disk_gb": 10,
                "os_template": "debian-12",
                "cloud_init_user": "admin",
                "tags": "monitoring,uptime-kuma,lxc",
            },
            "network": {
                "ip_kampus": None,
                "ip_privat": "10.0.1.50",
                "ip_tailscale": "100.64.0.20",
                "tailscale_hostname": "lxc-monitoring-01",
            },
            "credentials": [
                {"label": "admin", "username": "admin", "password": "monitor_P@ss"},
            ],
        },
        {
            "meta": {
                "id": uuid.UUID("00000000-0000-0000-0004-000000000004"),
                "owner_id": admin.id,
                "asset_type": AssetType.physical_node,
                "hostname": "pve-node-1",
                "description": "Proxmox VE Node 1 — Lab Komputer Lantai 3",
                "status": AssetStatus.online,
                "mac_address": "00:1A:2B:3C:4D:01",
                "location": "Lab Komputer SI, Gedung FST, Lantai 3, Ruang 301",
                "tags": "proxmox,physical,node",
            },
            "network": {
                "ip_kampus": "192.168.0.10",
                "ip_privat": None,
                "ip_tailscale": "100.64.0.1",
                "tailscale_hostname": "pve-node-1",
            },
            "credentials": [
                {"label": "root", "username": "root", "password": "pve_R00t!"},
            ],
        },
        {
            "meta": {
                "id": uuid.UUID("00000000-0000-0000-0004-000000000005"),
                "owner_id": admin.id,
                "asset_type": AssetType.virtual_machine,
                "hostname": "vm-dev-ali-01",
                "description": "VM development milik Ali Firmansyah — Tugas Akhir",
                "status": AssetStatus.offline,
                "mac_address": "BC:24:11:AA:BB:05",
                "proxmox_node": "pve-node-1",
                "vmid": 203,
                "cpu_cores": 2,
                "ram_mb": 2048,
                "disk_gb": 20,
                "os_template": "ubuntu-24.04",
                "cloud_init_user": "ali",
                "tags": "dev,student,offline",
            },
            "network": {
                "ip_kampus": "192.168.1.105",
                "ip_privat": "10.0.1.22",
                "ip_tailscale": None,
            },
            "credentials": [
                {"label": "ali", "username": "ali", "password": "dev_P@ss_ali"},
            ],
        },
    ]

    assets: dict[str, Asset] = {}
    for item in assets_data:
        # Buat Asset
        asset = Asset(**item["meta"])
        db.add(asset)
        await db.flush()

        # Buat NetworkInterface
        net = NetworkInterface(asset_id=asset.id, **item["network"])
        db.add(net)

        # Buat CredentialVault
        for cred_data in item.get("credentials", []):
            cred = CredentialVault(
                asset_id=asset.id,
                label=cred_data["label"],
                username=cred_data["username"],
                encrypted_password=f"ENCRYPTED:{cred_data['password']}",
                auth_type="password",
            )
            db.add(cred)

        assets[item["meta"]["hostname"]] = asset
        logger.info(f"  🖥️  Asset: {item['meta']['hostname']} [{item['meta']['asset_type'].value}] — {item['meta']['status'].value}")

    await db.flush()
    return assets


async def seed_system_config(db: AsyncSession, users: dict[str, User]) -> None:
    from app.core.config import settings
    """Seed konfigurasi API Key (nilai dummy untuk dev)."""
    admin = users["superadmin-nexus"]

    configs = [
        ("cloudflare_master_token", f"ENCRYPTED:{settings.CF_API_TOKEN}", True,
         "Master API Token Cloudflare"),
        ("cloudflare_master_token", "ENCRYPTED:cf_token_demo_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx", True,
         "Master API Token Cloudflare — digunakan untuk semua operasi Tunnel"),
        ("proxmox_api_token", "ENCRYPTED:PVEAPIToken=root@pam!nexus_si=demo-token-uuid", True,
         "API Token Proxmox VE untuk provisioning VM/LXC"),
        ("tailscale_api_key", "ENCRYPTED:tskey-api-demo-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxx", True,
         "API Key Tailscale untuk sinkronisasi IP overlay VPN"),
        ("uptime_kuma_url", None, False,
         "URL Uptime Kuma instance"),
        ("vault_master_pin_hash", "ENCRYPTED:$2b$12$demo_bcrypt_hash_placeholder", True,
         "Hash bcrypt dari Master PIN Admin untuk dekripsi Vault"),
        ("proxmox_host", None, False,
         "Hostname/IP Proxmox VE — contoh: https://192.168.0.10:8006"),
        ("pfsense_host", None, False,
         "Hostname/IP pfSense — untuk request IP statis"),
        ("app_name", None, False,
         "Nama aplikasi"),
        ("app_env", None, False,
         "Environment: development | staging | production"),
    ]

    plain_values = {
        "uptime_kuma_url": "http://localhost:3001",
        "proxmox_host": "https://192.168.0.10:8006",
        "pfsense_host": "https://192.168.0.1",
        "app_name": "Nexus-SI",
        "app_env": "development",
    }

    for key, enc_val, is_sensitive, desc in configs:
        config = SystemConfig(
            key=key,
            encrypted_value=enc_val if is_sensitive else None,
            plain_value=plain_values.get(key) if not is_sensitive else None,
            is_sensitive=is_sensitive,
            description=desc,
            updated_by_id=admin.id,
        )
        db.add(config)
        logger.info(f"  🛠️  Config: {key} [{'sensitive' if is_sensitive else 'plain'}]")

    await db.flush()


async def seed_audit_logs(
    db: AsyncSession,
    users: dict[str, User],
    assets: dict[str, Asset],
) -> None:
    """Buat beberapa contoh AuditLog."""
    admin = users["superadmin-nexus"]

    logs = [
        AuditLog(
            actor_id=admin.id,
            action="TUNNEL_GRANT",
            target_type="tunnel_permission",
            target_id="00000000-0000-0000-0002-000000000001",
            detail="Granted access to Tunnel Lab SI Utama for mahasiswa-ali (quota: 2)",
            ip_address="192.168.1.1",
            created_at=_now() - timedelta(days=5),
        ),
        AuditLog(
            actor_id=users["mahasiswa-ali"].id,
            action="SERVICE_EXPOSE",
            target_type="subdomain_record",
            target_id="00000000-0000-0000-0003-000000000001",
            detail="Exposed tugasakhir.61262.online → 10.0.1.15:3000",
            ip_address="10.0.1.5",
            created_at=_now() - timedelta(days=4),
        ),
        AuditLog(
            actor_id=admin.id,
            action="POWER_WAKE_UP",
            target_type="asset",
            target_id=str(assets["pve-node-1"].id),
            detail="Magic Packet WOL sent to 00:1A:2B:3C:4D:01 | pve-node-1",
            ip_address="192.168.1.1",
            created_at=_now() - timedelta(hours=8),
        ),
        AuditLog(
            actor_id=admin.id,
            action="VM_PROVISION",
            target_type="asset",
            target_id=str(assets["vm-dev-ali-01"].id),
            detail="Provisioned vm-dev-ali-01 on pve-node-1 | Ubuntu 24.04 | 2c/2GB/20GB",
            ip_address="192.168.1.1",
            created_at=_now() - timedelta(days=10),
        ),
        AuditLog(
            actor_id=admin.id,
            action="TUNNEL_REVOKE",
            target_type="tunnel_permission",
            target_id="00000000-0000-0000-0002-000000000003",
            detail="Revoked access to Tunnel Dosen & Riset from mahasiswa-citra",
            ip_address="192.168.1.1",
            created_at=_now() - timedelta(days=7),
        ),
    ]
    for log in logs:
        db.add(log)
        logger.info(f"  📋 AuditLog: {log.action}")
    await db.flush()


# ═══════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════

async def main() -> None:
    logger.info("=" * 60)
    logger.info("  Nexus-SI Database Seeder")
    logger.info("=" * 60)
    logger.info("")

    # Init DB (buat tabel jika belum ada)
    await init_db()

    async with AsyncSessionLocal() as db:
        try:
            logger.info("📦 Seeding Users...")
            users = await seed_users(db)

            logger.info("\n📦 Seeding Cloudflare Tunnels...")
            tunnels = await seed_tunnels(db, users)

            logger.info("\n📦 Seeding RBAC Permissions...")
            await seed_permissions(db, users, tunnels)

            logger.info("\n📦 Seeding Subdomain Records (Exposed Services)...")
            await seed_subdomains(db, users, tunnels)

            logger.info("\n📦 Seeding Infrastructure Assets...")
            assets = await seed_assets(db, users)

            logger.info("\n📦 Seeding System Configurations...")
            await seed_system_config(db, users)

            logger.info("\n📦 Seeding Audit Logs...")
            await seed_audit_logs(db, users, assets)

            await db.commit()

            logger.info("")
            logger.info("=" * 60)
            logger.info("  ✅ Seeding selesai!")
            logger.info("")
            logger.info("  Ringkasan:")
            logger.info(f"    Users          : {len(users)}")
            logger.info(f"    Tunnels        : {len(tunnels)}")
            logger.info(f"    Permissions    : 4")
            logger.info(f"    Subdomain Rec  : 5")
            logger.info(f"    Assets         : {len(assets)}")
            logger.info(f"    System Configs : 9")
            logger.info(f"    Audit Logs     : 5")
            logger.info("")
            logger.info("  📖 Akses Swagger UI: http://localhost:8000/docs")
            logger.info("=" * 60)

        except Exception as e:
            await db.rollback()
            logger.error(f"❌ Seeding gagal: {e}")
            raise


if __name__ == "__main__":
    asyncio.run(main())