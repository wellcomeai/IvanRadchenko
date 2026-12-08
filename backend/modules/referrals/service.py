"""Бизнес-логика реферальной программы."""
from __future__ import annotations

import secrets
import uuid
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Sequence

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from modules.auth.models import User, UserProfile
from modules.billing.models import Payment
from modules.referrals.models import (
    ReferralCode,
    ReferralLink,
    ReferralLinkStatus,
    ReferralPayout,
    ReferralPayoutStatus,
)
from modules.referrals.schemas import ReferralStats


def _generate_code() -> str:
    return "OS" + secrets.token_urlsafe(6).upper().replace("_", "").replace("-", "")[:8]


async def get_or_create_code(db: AsyncSession, user: User) -> ReferralCode:
    code = await db.scalar(select(ReferralCode).where(ReferralCode.user_id == user.id))
    if code:
        return code

    for _ in range(5):
        candidate = _generate_code()
        existing = await db.scalar(
            select(ReferralCode).where(ReferralCode.code == candidate)
        )
        if not existing:
            code = ReferralCode(user_id=user.id, code=candidate)
            db.add(code)
            await db.commit()
            await db.refresh(code)
            return code
    raise HTTPException(status_code=500, detail="Failed to generate referral code")


async def attach_referral(db: AsyncSession, new_user: User, code: str) -> None:
    """Привязать нового пользователя к коду реферера (на регистрации)."""
    ref_code = await db.scalar(
        select(ReferralCode).where(
            ReferralCode.code == code, ReferralCode.is_active == True  # noqa: E712
        )
    )
    if ref_code is None or ref_code.user_id == new_user.id:
        return
    new_user.referred_by_id = ref_code.user_id
    db.add(
        ReferralLink(
            referral_code_id=ref_code.id,
            referred_user_id=new_user.id,
            status=ReferralLinkStatus.REGISTERED,
        )
    )


async def calculate_stats(db: AsyncSession, user: User) -> ReferralStats:
    code = await db.scalar(select(ReferralCode).where(ReferralCode.user_id == user.id))
    if code is None:
        return ReferralStats(
            total_referred=0,
            converted=0,
            total_earned=Decimal("0"),
            pending_payout=Decimal("0"),
            levels=await structure_levels(db, user),
        )

    total_referred = await db.scalar(
        select(func.count(ReferralLink.id)).where(
            ReferralLink.referral_code_id == code.id
        )
    )
    converted = await db.scalar(
        select(func.count(ReferralLink.id)).where(
            ReferralLink.referral_code_id == code.id,
            ReferralLink.status == ReferralLinkStatus.CONVERTED,
        )
    )
    total_earned = await db.scalar(
        select(func.coalesce(func.sum(ReferralPayout.amount), 0)).where(
            ReferralPayout.referrer_id == user.id,
            ReferralPayout.status == ReferralPayoutStatus.PAID,
        )
    )
    pending = await db.scalar(
        select(func.coalesce(func.sum(ReferralPayout.amount), 0)).where(
            ReferralPayout.referrer_id == user.id,
            ReferralPayout.status.in_(
                [ReferralPayoutStatus.PENDING, ReferralPayoutStatus.APPROVED]
            ),
        )
    )

    return ReferralStats(
        total_referred=total_referred or 0,
        converted=converted or 0,
        total_earned=Decimal(total_earned or 0),
        pending_payout=Decimal(pending or 0),
        levels=await structure_levels(db, user),
    )


async def list_referred_users(
    db: AsyncSession, user: User
) -> list[dict]:
    code = await db.scalar(
        select(ReferralCode).where(ReferralCode.user_id == user.id)
    )
    if code is None:
        return []

    rows = await db.execute(
        select(
            User.email,
            UserProfile.first_name,
            UserProfile.last_name,
            ReferralLink.status,
            ReferralLink.created_at,
        )
        .join(ReferralLink, ReferralLink.referred_user_id == User.id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(ReferralLink.referral_code_id == code.id)
        .order_by(ReferralLink.created_at.desc())
    )
    return [
        {
            "email": row.email,
            "first_name": row.first_name,
            "last_name": row.last_name,
            "status": row.status.value,
            "created_at": row.created_at,
        }
        for row in rows
    ]


async def list_payouts(
    db: AsyncSession, user: User, limit: int = 50, offset: int = 0
) -> Sequence[ReferralPayout]:
    return (
        await db.scalars(
            select(ReferralPayout)
            .where(ReferralPayout.referrer_id == user.id)
            .order_by(ReferralPayout.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    ).all()


def level_rates() -> list[Decimal]:
    """Доли от суммы оплаты для каждой линии: [0.30, 0.045, 0.00675, ...]."""
    rates: list[Decimal] = []
    rate = Decimal(str(settings.referral_commission_percent)) / Decimal(100)
    upline = Decimal(str(settings.referral_upline_percent)) / Decimal(100)
    for _ in range(max(0, settings.referral_max_levels)):
        rates.append(rate)
        rate *= upline
    return rates


async def upline_chain(db: AsyncSession, user: User) -> list[uuid.UUID]:
    """Вышестоящие по цепочке приглашений: [пригласивший, его пригласивший, ...]."""
    chain: list[uuid.UUID] = []
    seen = {user.id}
    current = user.referred_by_id
    while current is not None and len(chain) < settings.referral_max_levels:
        if current in seen:  # защита от зацикливания
            break
        seen.add(current)
        chain.append(current)
        current = await db.scalar(select(User.referred_by_id).where(User.id == current))
    return chain


async def process_payment_for_referral(
    db: AsyncSession, payment: Payment
) -> list[ReferralPayout]:
    """Вызывается из webhook-а при успешной оплате.

    Многоуровневая программа: пригласивший (1-я линия) получает
    REFERRAL_COMMISSION_PERCENT от оплаты (30%), его пригласивший —
    REFERRAL_UPLINE_PERCENT (15%) от этой суммы, и так далее вверх
    до REFERRAL_MAX_LEVELS (5) линий. Начисления вышестоящим идут сверх
    1-й линии. Каждое начисление — ReferralPayout(pending).
    """
    payer = await db.get(User, payment.user_id)
    if payer is None or payer.referred_by_id is None:
        return []

    # Обновляем статус ReferralLink на converted
    link = await db.scalar(
        select(ReferralLink).where(ReferralLink.referred_user_id == payer.id)
    )
    if link is not None:
        link.status = ReferralLinkStatus.CONVERTED

    chain = await upline_chain(db, payer)
    amount = Decimal(payment.amount)
    payouts: list[ReferralPayout] = []
    for level, (referrer_id, rate) in enumerate(zip(chain, level_rates()), start=1):
        commission = (amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if commission <= 0:
            break
        payout = ReferralPayout(
            referrer_id=referrer_id,
            referred_user_id=payer.id,
            payment_id=payment.id,
            amount=commission,
            level=level,
            status=ReferralPayoutStatus.PENDING,
        )
        db.add(payout)
        payouts.append(payout)
    await db.flush()
    return payouts


async def structure_levels(db: AsyncSession, user: User) -> list[dict]:
    """Сколько людей на каждой линии под пользователем и сколько с них начислено."""
    levels: list[dict] = []
    rates = level_rates()
    current = [user.id]
    seen = {user.id}
    for level in range(1, settings.referral_max_levels + 1):
        ids = (
            (await db.scalars(select(User.id).where(User.referred_by_id.in_(current)))).all()
            if current
            else []
        )
        ids = [i for i in ids if i not in seen]
        seen.update(ids)
        earned = await db.scalar(
            select(func.coalesce(func.sum(ReferralPayout.amount), 0)).where(
                ReferralPayout.referrer_id == user.id,
                ReferralPayout.level == level,
                ReferralPayout.status != ReferralPayoutStatus.REJECTED,
            )
        )
        levels.append(
            {
                "level": level,
                "percent": Decimal(format((rates[level - 1] * 100).normalize(), "f")) if level <= len(rates) else Decimal(0),
                "people": len(ids),
                "earned": Decimal(earned or 0),
            }
        )
        current = ids
    return levels


async def admin_list_payouts(
    db: AsyncSession,
    status_filter: ReferralPayoutStatus | None = None,
    limit: int = 100,
    offset: int = 0,
) -> Sequence[ReferralPayout]:
    q = select(ReferralPayout).order_by(ReferralPayout.created_at.desc())
    if status_filter is not None:
        q = q.where(ReferralPayout.status == status_filter)
    return (await db.scalars(q.limit(limit).offset(offset))).all()


async def admin_payout_rows(payouts: Sequence[ReferralPayout], db: AsyncSession) -> list[dict]:
    """Начисления с email получателя и покупателя — для таблицы в админке."""
    ids = {p.referrer_id for p in payouts} | {p.referred_user_id for p in payouts}
    emails = (
        dict((await db.execute(select(User.id, User.email).where(User.id.in_(ids)))).all())
        if ids
        else {}
    )
    return [
        {
            "id": p.id,
            "amount": p.amount,
            "level": p.level,
            "status": p.status.value,
            "paid_at": p.paid_at,
            "created_at": p.created_at,
            "referrer_id": p.referrer_id,
            "referred_user_id": p.referred_user_id,
            "payment_id": p.payment_id,
            "referrer_email": emails.get(p.referrer_id),
            "referred_email": emails.get(p.referred_user_id),
        }
        for p in payouts
    ]


async def admin_set_payout_status(
    db: AsyncSession, payout_id, new_status: ReferralPayoutStatus
) -> ReferralPayout:
    payout = await db.get(ReferralPayout, payout_id)
    if payout is None:
        raise HTTPException(status_code=404, detail="Payout not found")
    payout.status = new_status
    if new_status == ReferralPayoutStatus.PAID:
        payout.paid_at = datetime.utcnow()
    await db.commit()
    await db.refresh(payout)
    return payout
