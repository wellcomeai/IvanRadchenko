"use client";

import { AlertTriangle } from "lucide-react";
import { cn, formatBytes } from "@/lib/utils";
import type { StorageStatus } from "@/types";

/** С этой доли заполнения показываем предупреждение. */
const WARN_RATIO = 0.8;

/**
 * Занятое место в S3-хранилище для админа. Предупреждает, когда место
 * заканчивается: при нехватке сервер не даст начать загрузку.
 */
export function StorageUsage({
  storage,
  compact = false,
}: {
  storage: StorageStatus | undefined;
  compact?: boolean;
}) {
  if (!storage?.enabled || !storage.quota_bytes) return null;
  const { used_bytes: used, quota_bytes: quota } = storage;
  const ratio = Math.min(1, used / quota);
  const free = Math.max(0, quota - used);
  const full = ratio >= 0.99;
  const warn = ratio >= WARN_RATIO;
  const label = `Занято ${formatBytes(used)} из ${formatBytes(quota)} · свободно ${formatBytes(free)}`;

  if (!warn) {
    if (compact) return <p className="mt-2 text-xs text-muted-foreground">Хранилище: {label}</p>;
    return (
      <div className="rounded-2xl border border-border bg-card p-4 text-sm">
        <div className="mb-2 flex justify-between gap-3">
          <span className="font-medium">Хранилище для видео</span>
          <span className="text-muted-foreground">{label}</span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-muted">
          <div className="h-full rounded-full bg-primary" style={{ width: `${ratio * 100}%` }} />
        </div>
      </div>
    );
  }

  return (
    <div
      className={cn(
        "flex gap-3 rounded-2xl border p-4 text-sm",
        full ? "border-destructive/40 bg-destructive/10" : "border-gold/40 bg-gold-soft/60",
        compact && "mt-4",
      )}
    >
      <AlertTriangle className={cn("mt-0.5 h-4 w-4 shrink-0", full ? "text-destructive" : "text-gold")} />
      <div>
        <div className="font-medium">
          {full
            ? "Место в хранилище закончилось — новые видео и файлы не загрузятся"
            : "Место в хранилище заканчивается"}
        </div>
        <div className="text-muted-foreground">
          {label}. Чтобы загружать новые уроки, увеличьте тариф S3-хранилища в панели Timeweb
          (Хранилище S3 → ваше хранилище → «Изменить тариф») и затем поменяйте S3_QUOTA_GB в
          настройках приложения. Или удалите ненужные файлы из уроков.
        </div>
      </div>
    </div>
  );
}
