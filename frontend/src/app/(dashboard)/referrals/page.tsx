"use client";

import { useQuery } from "@tanstack/react-query";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { ReferralWidget } from "@/components/referrals/ReferralWidget";
import { PayoutHistory } from "@/components/referrals/PayoutHistory";
import { referralsApi } from "@/api/referrals";
import { formatDateTime, formatMoney } from "@/lib/utils";
import { Users } from "lucide-react";

function formatPercent(value: string): string {
  const n = Number(value);
  return `${n.toLocaleString("ru-RU", { maximumFractionDigits: 3 })}%`;
}

export default function ReferralsPage() {
  const { data } = useQuery({
    queryKey: ["referrals-my-code"],
    queryFn: () => referralsApi.myCode(),
  });

  const { data: referredList } = useQuery({
    queryKey: ["referrals-referred-users"],
    queryFn: () => referralsApi.referredUsers(),
  });

  return (
    <>
      <div>
        <h1 className="font-display text-[28px] leading-tight sm:text-[32px]">Реферальная программа</h1>
        <p className="mt-2 text-[15px] text-muted-foreground">
          Приглашайте друзей и получайте 30% от их оплат — а также доход с оплат людей,
          которых пригласили ваши друзья: 10%, 5%, 3% и 2% со 2-й по 5-ю линию.
        </p>
      </div>

      {data && <ReferralWidget code={data.code} url={data.url} />}

      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Приглашено</CardDescription>
            <CardTitle className="text-2xl">
              {data?.stats.total_referred ?? 0}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Оплатили</CardDescription>
            <CardTitle className="text-2xl">
              {data?.stats.converted ?? 0}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Заработано</CardDescription>
            <CardTitle className="text-2xl">
              {formatMoney(data?.stats.total_earned ?? 0)}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Ожидает</CardDescription>
            <CardTitle className="text-2xl">
              {formatMoney(data?.stats.pending_payout ?? 0)}
            </CardTitle>
          </CardHeader>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Ваша структура по линиям</CardTitle>
          <CardDescription>
            1-я линия — те, кого вы пригласили сами; 2-я — кого пригласили они, и так далее.
            Процент считается от суммы оплаты.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b text-left text-xs uppercase text-muted-foreground">
                <th className="py-2">Линия</th>
                <th className="py-2">Ваш процент</th>
                <th className="py-2">Людей</th>
                <th className="py-2 text-right">Начислено</th>
              </tr>
            </thead>
            <tbody>
              {(data?.stats.levels ?? []).map((l) => (
                <tr key={l.level} className="border-b last:border-0">
                  <td className="py-3 font-medium">{l.level}-я линия</td>
                  <td className="py-3">{formatPercent(l.percent)}</td>
                  <td className="py-3">{l.people}</td>
                  <td className="py-3 text-right">{formatMoney(l.earned)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>

      <PayoutHistory />

      <Card>
        <CardHeader>
          <CardTitle>Приглашённые пользователи</CardTitle>
        </CardHeader>
        <CardContent>
          {!referredList || referredList.length === 0 ? (
            <EmptyState
              icon={Users}
              title="Пока никого"
              description="Поделитесь ссылкой — она выше"
            />
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-xs uppercase text-muted-foreground">
                  <th className="py-2">Имя</th>
                  <th className="py-2">Email</th>
                  <th className="py-2">Статус</th>
                  <th className="py-2">Дата</th>
                </tr>
              </thead>
              <tbody>
                {referredList.map((u) => (
                  <tr key={u.email} className="border-b last:border-0">
                    <td className="py-3">
                      {u.first_name || u.last_name
                        ? `${u.first_name ?? ""} ${u.last_name ?? ""}`.trim()
                        : "—"}
                    </td>
                    <td className="py-3">{u.email}</td>
                    <td className="py-3">
                      <Badge variant={
                        u.status === "converted" ? "success" :
                        u.status === "trial" ? "warning" : "secondary"
                      }>
                        {u.status === "converted" ? "Оплатил" : "Зарегистрирован"}
                      </Badge>
                    </td>
                    <td className="py-3 text-muted-foreground">
                      {formatDateTime(u.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Как это работает</CardTitle>
        </CardHeader>
        <CardContent>
          <ol className="grid gap-4 text-sm md:grid-cols-3">
            <li>
              <div className="font-display text-2xl">1</div>
              <div className="mt-1 text-muted-foreground">
                Поделитесь своей реферальной ссылкой с друзьями.
              </div>
            </li>
            <li>
              <div className="font-display text-2xl">2</div>
              <div className="mt-1 text-muted-foreground">
                Они регистрируются по вашей ссылке и становятся вашей 1-й линией. Их приглашённые —
                вашей 2-й линией, и так до 5-й.
              </div>
            </li>
            <li>
              <div className="font-display text-2xl">3</div>
              <div className="mt-1 text-muted-foreground">
                С каждой оплаты 1-й линии вы получаете 30%, со 2-й — 10%, с 3-й — 5%,
                с 4-й — 3%, с 5-й — 2% от суммы.
              </div>
            </li>
          </ol>
        </CardContent>
      </Card>
    </>
  );
}
