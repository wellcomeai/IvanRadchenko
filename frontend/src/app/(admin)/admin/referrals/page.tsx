"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Clock } from "lucide-react";

import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { Pagination } from "@/components/ui/pagination";
import { adminApi } from "@/api/admin";
import { PAYOUT_STATUS_LABEL } from "@/components/referrals/PayoutHistory";
import { cn, formatDateTime, formatMoney } from "@/lib/utils";

const TABS: { key: string; label: string }[] = [
  { key: "pending", label: "Новые" },
  { key: "approved", label: "Одобренные" },
  { key: "paid", label: "Выплаченные" },
  { key: "rejected", label: "Отклонённые" },
];

const PAGE_LIMIT = 20;

export default function AdminReferralsPage() {
  const [tab, setTab] = useState("pending");
  const [page, setPage] = useState(1);
  const qc = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ["admin-payouts", tab],
    queryFn: () => adminApi.listReferralPayouts(tab),
  });

  const paged = data ? data.slice((page - 1) * PAGE_LIMIT, page * PAGE_LIMIT) : [];

  const approve = useMutation({
    mutationFn: (id: string) => adminApi.approvePayout(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-payouts"] }),
  });

  const markPaid = useMutation({
    mutationFn: (id: string) => adminApi.markPayoutPaid(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-payouts"] }),
  });

  const reject = useMutation({
    mutationFn: (id: string) => adminApi.rejectPayout(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-payouts"] }),
  });

  return (
    <>
      <div>
        <h1 className="font-display text-[28px] leading-tight sm:text-[32px]">Реферальные выплаты</h1>
        <p className="mt-2 text-[15px] text-muted-foreground">
          Начисления создаются автоматически после каждой оплаты, в сеть уходит до 50% суммы:
          1-я линия — 30%, 2-я — 10%, 3-я — 5%, 4-я — 3%, 5-я — 2%. Деньги переводите сами,
          затем отметьте начисление выплаченным.
        </p>
      </div>

      <div className="flex gap-2 border-b">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => { setTab(t.key); setPage(1); }}
            className={cn(
              "border-b-2 px-4 py-2 text-sm font-medium",
              tab === t.key
                ? "border-primary text-foreground"
                : "border-transparent text-muted-foreground hover:text-foreground",
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Список</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          {isLoading ? (
            <div className="p-6 text-sm text-muted-foreground">Загрузка...</div>
          ) : !data || data.length === 0 ? (
            <EmptyState
              icon={tab === "pending" ? Clock : CheckCircle2}
              title="Ничего нет"
              description={
                tab === "pending"
                  ? "Новых заявок на выплату нет"
                  : "В этом разделе пусто"
              }
            />
          ) : (
            <>
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b text-left text-xs uppercase text-muted-foreground">
                    <th className="px-6 py-3">Создана</th>
                    <th className="px-6 py-3">Кому</th>
                    <th className="px-6 py-3">За оплату</th>
                    <th className="px-6 py-3">Линия</th>
                    <th className="px-6 py-3">Сумма</th>
                    <th className="px-6 py-3">Статус</th>
                    <th className="px-6 py-3">Выплачено</th>
                    <th className="px-6 py-3 text-right">Действия</th>
                  </tr>
                </thead>
                <tbody>
                  {paged.map((p) => (
                    <tr key={p.id} className="border-b last:border-0">
                      <td className="px-6 py-3">{formatDateTime(p.created_at)}</td>
                      <td className="px-6 py-3">{p.referrer_email ?? p.referrer_id.slice(0, 8)}</td>
                      <td className="px-6 py-3 text-muted-foreground">
                        {p.referred_email ?? p.referred_user_id.slice(0, 8)}
                      </td>
                      <td className="px-6 py-3">{p.level}-я</td>
                      <td className="px-6 py-3 font-medium">
                        {formatMoney(p.amount)}
                      </td>
                      <td className="px-6 py-3">
                        <Badge>{PAYOUT_STATUS_LABEL[p.status] ?? p.status}</Badge>
                      </td>
                      <td className="px-6 py-3 text-muted-foreground">
                        {p.paid_at ? formatDateTime(p.paid_at) : "—"}
                      </td>
                      <td className="px-6 py-3 text-right">
                        <div className="flex justify-end gap-2">
                          {p.status === "pending" && (
                            <>
                              <Button
                                size="sm"
                                onClick={() => approve.mutate(p.id)}
                              >
                                Одобрить
                              </Button>
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() => reject.mutate(p.id)}
                              >
                                Отклонить
                              </Button>
                            </>
                          )}
                          {p.status === "approved" && (
                            <Button
                              size="sm"
                              onClick={() => markPaid.mutate(p.id)}
                            >
                              Выплачено
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <Pagination
                page={page}
                limit={PAGE_LIMIT}
                hasMore={paged.length === PAGE_LIMIT}
                onNext={() => setPage((p) => p + 1)}
                onPrev={() => setPage((p) => Math.max(1, p - 1))}
              />
            </>
          )}
        </CardContent>
      </Card>
    </>
  );
}
