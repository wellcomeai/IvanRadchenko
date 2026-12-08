# referrals — контекст

## Назначение

Многоуровневая реферальная программа (5 линий): коды, ссылки, начисления.

## Файлы

- `models.py` — ReferralCode, ReferralLink, ReferralPayout
- `schemas.py` — Pydantic схемы
- `service.py` — get_or_create_code, attach_referral,
  process_payment_for_referral, calculate_stats, admin_*

## Модели

- **ReferralCode** (1:1 с User): уникальный код, активен/неактивен
- **ReferralLink**: code → referred_user, статус (registered/trial/converted)
- **ReferralPayout**: payment_id, amount, level (линия 1–5), status
  (pending/approved/paid/rejected)

## Бизнес-логика

### Привязка

1. `/ref/CODE` (frontend) → сохраняет cookie `referral_code=CODE` (30 дней)
2. Регистрация → передать `referral_code` в `/auth/register`
3. `attach_referral`: ставит `user.referred_by_id` и создаёт ReferralLink

### Выплаты

- При успешном webhook платежа `process_payment_for_referral` идёт вверх по
  `users.referred_by_id` (до `REFERRAL_MAX_LEVELS`=5) и на каждого создаёт
  `ReferralPayout(status=pending, level=N)`:
  - 1-я линия (пригласил покупателя) — `REFERRAL_COMMISSION_PERCENT` (30%) от оплаты;
  - каждая следующая — `REFERRAL_UPLINE_PERCENT` (15%) от суммы предыдущей
    (с 25 800 ₽: 7740 / 1161 / 174,15 / 26,12 / 3,92). Начисления вышестоящим
    идут **сверх** 1-й линии (до ~35,3% при полной цепочке).
  - Обновляет `ReferralLink.status → converted`
  - Notification + email рефереру

### Админ-флоу

- `/admin/referrals` — список pending выплат
- Approve → `status=approved`
- Mark paid → `status=paid`, `paid_at=now`
- Reject → `status=rejected`

## Endpoints

```
GET   /api/v1/referrals/my-code
GET   /api/v1/referrals/stats
GET   /api/v1/referrals/payouts
GET   /api/v1/admin/referrals/payouts
PATCH /api/v1/admin/referrals/payouts/{id}/approve|mark-paid|reject
```

## Зависимости

- `modules.auth.models.User`
- `modules.billing.models.Payment` (FK в ReferralPayout)

## Как расширить

- **Промо-баланс**: новая таблица `user_balance` где зачисляются выплаты,
  и эндпоинт вывода.

## Конфигурация

- `REFERRAL_COMMISSION_PERCENT` (default 30) — процент 1-й линии от оплаты.
- `REFERRAL_UPLINE_PERCENT` (default 15) — доля каждой следующей линии от предыдущей.
- `REFERRAL_MAX_LEVELS` (default 5) — сколько линий получают начисления.
