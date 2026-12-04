/** 工作台的记录、分页结果与操作回执。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: string | number | boolean
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  hold?: { action: string; source: string; match_field: string; source_status: string; message: string } | null
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

/** 结论项目化送审工作流类型。 */
export type ProjectOption = {
  name: string
  project_id: number | null
  owner?: string
  source?: string
  conclusion_count: number
  draft_count: number
  submittable_count: number
  in_review_count: number
  confirmed_count: number
  withdrawn_count: number
}

export type HistoryEvent = {
  at: string
  action: string
  from?: string
  to?: string
  message?: string
}

export type ResolvedConclusion = {
  requested?: string | number
  id: number | null
  found: boolean
  in_scope: boolean
  category: 'ready' | 'in_review' | 'confirmed' | 'withdrawn' | 'missing' | 'invalid' | 'out_of_scope' | 'other'
  status: string
  报告编号: string
  结论简称: string
  结论摘要: string
  所属项目: string
  负责人: string
  history?: HistoryEvent[]
}

export type BatchItem = ResolvedConclusion & {
  outcome: 'submitted' | 'withdrawn' | 'in_review' | 'confirmed' | 'out_of_scope' | 'missing' | 'failed'
  ok: boolean
  message: string
  from_status?: string
  to_status?: string
  at?: string
}

export type BatchReceipt = {
  batch_id: string
  selection_id?: string | null
  project: string
  query: Record<string, string>
  action: string
  status: 'processing' | 'completed' | 'interrupted'
  ids: number[]
  items: BatchItem[]
  counts: Record<string, number>
  created_at: string
  updated_at: string
  ok?: boolean
  message?: string
  live_checks?: ResolvedConclusion[]
  live_summary?: Record<string, number>
}

export type SelectionSession = {
  selection_id: string
  project: string
  query: Record<string, string>
  ids: number[]
  state: string
  batch_id: string | null
  created_at: string
  updated_at: string
}

export type SelectionResponse = {
  ok: boolean
  selection: SelectionSession
  items: ResolvedConclusion[]
  summary: Record<string, number>
}

export type LedgerEntry = {
  ledger_id: number
  batch_id: string
  project: string
  conclusion_id: number
  report_no: string
  short_name: string
  action: string
  from_status: string
  to_status: string
  message: string
  created_at: string
}

export type ProjectSummary = {
  project: string
  total: number
  draft: EntryRow[]
  in_review: EntryRow[]
  confirmed: EntryRow[]
  withdrawn: EntryRow[]
  pending_review: EntryRow[]
  submittable_ids: number[]
  pending_ids: number[]
  withdrawn_ids: number[]
}
