/** 实验结论「项目归属筛选 + 跨页选择 + 批量送审回执」工作流接口封装。 */
import { request } from './client'
import type {
  BatchReceipt,
  LedgerEntry,
  PageResult,
  ProjectOption,
  ProjectSummary,
  SelectionResponse,
} from '@/data/types'

async function readJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await request(path, init)
  if (!response.ok) {
    let detail = `接口返回 ${response.status}`
    try {
      const payload = await response.json()
      if (payload?.detail) detail = String(payload.detail)
    } catch {
      /* 保留状态码提示 */
    }
    throw new Error(detail)
  }
  return (await response.json()) as T
}

function toQuery(params: Record<string, string | number | undefined | null>): string {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') query.set(key, String(value))
  }
  const text = query.toString()
  return text ? `?${text}` : ''
}

/** 结论分页查询：始终带项目范围，保留 page/size 与历史字段过滤方式。 */
export function listConclusionPage(params: {
  project?: string
  keyword?: string
  status?: string
  exclude_status?: string
  page: number
  size: number
  [field: string]: string | number | undefined
}): Promise<PageResult> {
  return readJson<PageResult>(`/api/conclusion${toQuery(params)}`)
}

export function fetchProjectOptions(): Promise<{ projects: ProjectOption[] }> {
  return readJson<{ projects: ProjectOption[] }>('/api/conclusion/project-options')
}

export function fetchProjectSummary(project: string): Promise<ProjectSummary> {
  return readJson<ProjectSummary>(`/api/conclusion/project-summary${toQuery({ project })}`)
}

export function saveSelection(payload: {
  project: string
  ids: number[]
  query?: Record<string, string>
  selection_id?: string | null
}): Promise<SelectionResponse> {
  return readJson<SelectionResponse>('/api/conclusion/selection', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchSelection(selectionId: string): Promise<SelectionResponse & {
  selection: SelectionResponse['selection']
}> {
  return readJson(`/api/conclusion/selection/${encodeURIComponent(selectionId)}`)
}

export function createBatch(payload: {
  project?: string
  ids?: number[]
  report_nos?: string[]
  selection_id?: string | null
  action?: string
  query?: Record<string, string>
}): Promise<BatchReceipt> {
  return readJson<BatchReceipt>('/api/conclusion/batches', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function listBatches(project?: string): Promise<{ batches: BatchReceipt[] }> {
  return readJson<{ batches: BatchReceipt[] }>(`/api/conclusion/batches${toQuery({ project })}`)
}

export function fetchBatch(batchId: string): Promise<BatchReceipt> {
  return readJson<BatchReceipt>(`/api/conclusion/batches/${encodeURIComponent(batchId)}`)
}

export function resumeBatch(batchId: string): Promise<BatchReceipt> {
  return readJson<BatchReceipt>(`/api/conclusion/batches/${encodeURIComponent(batchId)}/resume`, {
    method: 'POST',
    body: JSON.stringify({}),
  })
}

export function fetchLedger(project?: string): Promise<{ entries: LedgerEntry[] }> {
  return readJson<{ entries: LedgerEntry[] }>(`/api/conclusion/ledger${toQuery({ project })}`)
}

export type ConclusionHistory = {
  ok: boolean
  entry: import('@/data/types').EntryRow
  history: import('@/data/types').HistoryEvent[]
}

export function fetchConclusionHistory(entryId: number): Promise<ConclusionHistory> {
  return readJson<ConclusionHistory>(`/api/conclusion/history/${entryId}`)
}
