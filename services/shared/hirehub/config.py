"""12-factor config: everything comes from environment variables."""
import os

DEFAULT_SECRET = "dev-secret-change-me"


class Settings:
    def __init__(self) -> None:
        self.service_name = os.getenv("SERVICE_NAME", "hirehub")
        self.env = os.getenv("ENV", "development")
        self.log_level = os.getenv("LOG_LEVEL", "INFO")
        self.database_url = os.getenv("DATABASE_URL", "sqlite:///./hirehub.db")
        self.redis_url = os.getenv("REDIS_URL", "")
        self.jwt_secret = os.getenv("JWT_SECRET", DEFAULT_SECRET)
        self.jwt_alg = "HS256"
        self.jwt_ttl_minutes = int(os.getenv("JWT_TTL_MINUTES", "120"))
        self.bcrypt_rounds = int(os.getenv("BCRYPT_ROUNDS", "12"))
        self.auto_migrate = os.getenv("AUTO_MIGRATE", "true").lower() == "true"
        if self.env == "production" and self.jwt_secret == DEFAULT_SECRET:
            raise RuntimeError("JWT_SECRET must be set in production")


settings = Settings()
