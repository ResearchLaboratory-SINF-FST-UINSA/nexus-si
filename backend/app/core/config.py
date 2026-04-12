from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import computed_field
from typing import Optional


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", 
        env_file_encoding="utf-8",
        extra="ignore" # Mengabaikan variabel lain di .env yang tidak didefinisikan di sini
    )

    # Definisi variabel (Nama harus SAMA dengan yang ada di file .env)
    POSTGRES_USER: str 
    POSTGRES_PASSWORD: str
    POSTGRES_SERVER: str
    POSTGRES_PORT: int
    POSTGRES_DB: str

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    
    # # Tambahan untuk Fase 1 (GitHub & Cloudflare)
    # GITHUB_CLIENT_ID: Optional[str] = None
    # GITHUB_CLIENT_SECRET: Optional[str] = None


    # CF_API_TOKEN: Optional[str] = None
    # CF_ACCOUNT_ID: Optional[str] = None
    # CF_DEFAULT_TUNNEL_ID: Optional[str] = None

    # GitHub OAuth: Wajib untuk Phase 1
    GITHUB_CLIENT_ID: str
    GITHUB_CLIENT_SECRET: str

    # Cloudflare: Wajib untuk Phase 1
    CF_API_TOKEN: str
    CF_ACCOUNT_ID: str
    CF_DEFAULT_TUNNEL_ID: str

    # Security
    SECRET_KEY: str
    ALGORITHM: str = "HS256"

    ADMIN_GITHUB_USERNAME: str = "superadmin-nexus"
    ADMIN_GITHUB_ID: str = "10000001"
    ADMIN_EMAIL: str = "admin@si.uinsa.ac.id"
    ADMIN_DISPLAY_NAME: str = "Super Admin Nexus-SI"

    # CORS: Menggunakan list agar mudah di-parse
    ALLOWED_ORIGINS: str = "http://localhost:5173, http://localhost:3000, api-nexus.61262.online"

    # GitHub Redirect
    GITHUB_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/github/callback"
    
    # Terminal WebSocket
    NEXUS_WS_URL: str = "ws://localhost:8000"
    
    # Server Config
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000

    PROXMOX_HOST: str = "https://20.6.28.100:8006"
    PROXMOX_API_TOKEN: str = ""
    PROXMOX_VERIFY_SSL: bool = False

    INFLUXDB_URL: str = "http://localhost:8086"
    INFLUXDB_TOKEN: str = ""
    INFLUXDB_ORG: str = "proxmox"
    INFLUXDB_BUCKET: str = "proxmox"

    @computed_field
    @property
    def CORS_ORIGINS_LIST(self) -> list[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",")]
    @computed_field
    @property
    def ASYNC_DATABASE_URL(self) -> str:
        """
        Gunakan @property saja (tanpa @computed_field jika error berlanjut)
        """
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

# Inisialisasi objek settings
settings = Settings()