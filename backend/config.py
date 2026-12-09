"""Глобальные настройки приложения.

Все настройки читаются из .env через pydantic-settings.
Redis опционален: если REDIS_URL пустой — модули используют
PostgreSQL fallback (см. modules/rate_limit/service.py).
"""
from __future__ import annotations

from decimal import Decimal
from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Дефолтные значения, которые НЕ должны попасть в production —
# проверка выполняется в Settings.validate_production_defaults().
_INSECURE_SECRET_KEY = "change-me-in-production-this-must-be-at-least-32-chars"
_INSECURE_ADMIN_PASSWORD = "change_in_production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # === Database ===
    database_url: str = Field(
        default="postgresql+asyncpg://opensaas:password@localhost:5432/opensaas_db"
    )

    # === Redis (опционально) ===
    redis_url: str = Field(default="")

    # === JWT ===
    secret_key: str = Field(default=_INSECURE_SECRET_KEY)
    algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=30)
    refresh_token_expire_days: int = Field(default=30)

    # === Admin ===
    admin_email: str = Field(default="admin@example.com")
    admin_password: str = Field(default=_INSECURE_ADMIN_PASSWORD)

    # === SMTP ===
    smtp_host: str = Field(default="smtp.gmail.com")
    smtp_port: int = Field(default=587)
    smtp_user: str = Field(default="")
    smtp_password: str = Field(default="")
    smtp_from_email: str = Field(default="noreply@example.com")
    smtp_from_name: str = Field(default="Школа Независимости")
    smtp_use_tls: bool = Field(default=True)
    # Подтверждение email кодом при регистрации. Выключено: люди сразу попадают
    # в кабинет, даже когда почта настроена (она тогда нужна только для сброса пароля).
    email_verification_enabled: bool = Field(default=False)

    # === ALTCHA (защита регистрации от ботов, без внешних сервисов) ===
    altcha_enabled: bool = Field(default=True)
    # Сложность задачи: браузер перебирает в среднем половину диапазона (~0.5 с).
    altcha_max_number: int = Field(default=100_000)

    # === Робокасса ===
    robokassa_merchant_login: str = Field(default="")
    robokassa_password1: str = Field(default="")
    robokassa_password2: str = Field(default="")
    # Только боевой режим: тестовые пароли Робокассы в проекте не используются.
    robokassa_test_mode: bool = Field(default=False)
    # Чек по 54-ФЗ (Робочеки / фискализация в Робокассе): передаём состав покупки.
    # Если в магазине фискализация не подключена и Робокасса ругается — false.
    robokassa_receipt_enabled: bool = Field(default=True)
    # Ставка НДС в чеке: none (без НДС, для УСН/НПД), vat0, vat10, vat20 ...
    robokassa_receipt_tax: str = Field(default="none")
    # Система налогообложения (usn_income, usn_income_outcome, osn, patent, npd).
    # Пусто — берётся из настроек магазина в Робокассе.
    robokassa_receipt_sno: str = Field(default="")

    # === Stripe ===
    stripe_secret_key: str = Field(default="")
    stripe_webhook_secret: str = Field(default="")
    stripe_enabled: bool = Field(default=False)

    # === S3-хранилище материалов курса (Timeweb Cloud S3) ===
    s3_endpoint: str = Field(default="https://s3.twcstorage.ru")
    s3_region: str = Field(default="ru-1")
    s3_bucket: str = Field(default="")
    s3_access_key: str = Field(default="")
    s3_secret_key: str = Field(default="")
    # Объём тарифа хранилища в ГБ (как в тарифе Timeweb). 0 — не следим за местом.
    s3_quota_gb: float = Field(default=0)

    # === App ===
    app_name: str = Field(default="Школа Независимости")
    # Пусто = брать адрес сайта из заголовка Host запроса (см. public_url.py).
    app_url: str = Field(default="")
    api_url: str = Field(default="http://localhost:8000")
    environment: str = Field(default="development")
    cors_origins: str = Field(default="http://localhost:3000")

    # === Бизнес-логика ===
    trial_days: int = Field(default=3)
    # Многоуровневая программа: проценты от суммы оплаты по линиям через запятую.
    # 1-я линия — пригласил покупателя, 2-я — пригласил пригласившего и т.д.
    # Число значений = число линий. Доли отсутствующих линий остаются у школы.
    # Первый урок курса открыт без оплаты. Выключено: все уроки только после оплаты.
    course_free_first_lesson: bool = Field(default=False)
    referral_level_percents: str = Field(default="30,10,5,3,2")

    # === Планы подписки ===
    plan_basic_name: str = Field(default="Basic")
    plan_basic_price: Decimal = Field(default=Decimal("990"))
    plan_basic_interval: str = Field(default="month")
    plan_basic_features: str = Field(
        default="До 100 запросов в день,Email поддержка,Базовая аналитика"
    )

    plan_pro_name: str = Field(default="Pro")
    plan_pro_price: Decimal = Field(default=Decimal("2990"))
    plan_pro_interval: str = Field(default="month")
    plan_pro_features: str = Field(
        default="Безлимит запросов,Приоритетная поддержка,API доступ,Расширенная аналитика"
    )

    @model_validator(mode="after")
    def validate_production_defaults(self) -> "Settings":
        """В production запрещаем небезопасные дефолты и короткий secret_key."""
        if self.environment.lower() != "production":
            return self

        errors: list[str] = []
        if self.secret_key == _INSECURE_SECRET_KEY:
            errors.append("SECRET_KEY must be overridden in production")
        if len(self.secret_key) < 32:
            errors.append("SECRET_KEY must be at least 32 characters")
        if self.admin_password == _INSECURE_ADMIN_PASSWORD:
            errors.append("ADMIN_PASSWORD must be overridden in production")
        if "*" in self.cors_origins:
            errors.append("CORS_ORIGINS must not contain '*' in production")

        if errors:
            raise ValueError("Insecure production configuration: " + "; ".join(errors))
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def email_enabled(self) -> bool:
        """Почта настроена: включаются подтверждение email и сброс пароля."""
        return bool(self.smtp_user and self.smtp_password)

    @property
    def email_verification_required(self) -> bool:
        """Регистрация требует код из письма: почта настроена и проверка включена."""
        return self.email_enabled and self.email_verification_enabled

    @property
    def storage_quota_bytes(self) -> int | None:
        """Объём тарифа S3 в байтах или None, если он не задан."""
        return int(self.s3_quota_gb * 10**9) if self.s3_quota_gb > 0 else None

    @property
    def storage_enabled(self) -> bool:
        """S3 настроен: можно загружать и смотреть материалы курса."""
        return bool(self.s3_bucket and self.s3_access_key and self.s3_secret_key)

    @property
    def redis_enabled(self) -> bool:
        return bool(self.redis_url)

    @property
    def plan_basic_features_list(self) -> list[str]:
        return [f.strip() for f in self.plan_basic_features.split(",") if f.strip()]

    @property
    def plan_pro_features_list(self) -> list[str]:
        return [f.strip() for f in self.plan_pro_features.split(",") if f.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
