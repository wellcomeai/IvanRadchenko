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
  `users.referred_by_id` (столько линий, сколько процентов задано) и на каждого создаёт
  `ReferralPayout(status=pending, level=N)` с процентом линии от суммы оплаты
  (`REFERRAL_LEVEL_PERCENTS`, по умолчанию 30/10/5/3/2 — всего 50%; с 25 800 ₽:
  7740 / 2580 / 1290 / 774 / 516). Доли отсутствующих линий остаются у школы.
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

- `REFERRAL_LEVEL_PERCENTS` (default `30,10,5,3,2`) — проценты от оплаты по линиям;
  число значений = число линий.
