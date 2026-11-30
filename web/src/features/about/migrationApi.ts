/**
 * Клиент страницы «Миграция в urb-workbench» (бэк: /internal/research/migration).
 *
 * Сборка не ждёт в запросе: `build` отвечает сразу, прогресс читается `status`. Готовый архив
 * забирает сам браузер по ссылке `archiveDownloadUrl` — клиент API разбирает только JSON, а имя
 * файла знает сервер.
 */

import { internalApi } from '@/api/client/internal'

const BASE = '/research/migration'

export interface TableCount {
  name: string
  rows: number
}

export interface ArchiveRow {
  name: string
  bytes: number
  created_at: string
}

export type BuildState = 'running' | 'done' | 'failed' | 'interrupted'

export interface BuildStatus {
  state: BuildState
  file_name: string
  started_at: string
  finished_at: string | null
  /** Таблица, в которую сейчас пишется архив; `null`, пока строки ещё считаются. */
  table: string | null
  rows_done: number
  rows_total: number
  error: string | null
}

export interface MigrationOverview {
  /** Абсолютный путь папки с архивами на машине установки. */
  directory: string
  tables: TableCount[]
  archives: ArchiveRow[]
  build: BuildStatus | null
}

export const migrationApi = {
  overview: () => internalApi.get<MigrationOverview>(BASE),
  build: () => internalApi.post<BuildStatus>(`${BASE}/build`),
  status: () => internalApi.get<BuildStatus | null>(`${BASE}/build`),
  remove: (name: string) => internalApi.del<void>(`${BASE}/archives/${encodeURIComponent(name)}`),
  // Отказ (нет рабочего стола) страница показывает сама — вместе с путём папки, без всплывающего
  // сообщения клиента.
  openFolder: () => internalApi.post<void>(`${BASE}/open-folder`, undefined, { report: false }),
}

// Префикс зоны собирается так же, как у выгрузки исследования (`features/research/api.ts`).
export function archiveDownloadUrl(name: string): string {
  return `${import.meta.env.VITE_API_BASE ?? ''}/internal${BASE}/archives/${encodeURIComponent(name)}`
}
