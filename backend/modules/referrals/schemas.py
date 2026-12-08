"""Pydantic схемы для referrals."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ReferralLevel(BaseModel):
    level: int
    percent: Decimal  # доля от суммы оплаты, %
    people: int
    earned: Decimal  # начислено с этой линии (кроме отклонённых)


class ReferralStats(BaseModel):
    total_referred: int
    converted: int
    total_earned: Decimal
    pending_payout: Decimal
    levels: list[ReferralLevel] = []


class MyReferralCode(BaseModel):
    code: str
    url: str
    stats: ReferralStats


class ReferralPayoutPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    amount: Decimal
    level: int = 1
    status: str
    paid_at: datetime | None = None
    created_at: datetime


class AdminReferralPayoutPublic(ReferralPayoutPublic):
    referrer_id: UUID
    referred_user_id: UUID
    payment_id: UUID
    referrer_email: str | None = None
    referred_email: str | None = None


class ReferralUserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: str
    first_name: str | None = None
    last_name: str | None = None
    status: str
    created_at: datetime
