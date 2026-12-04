<template>
  <section class="conclusion-page" data-module="conclusion">
    <header class="page-head cw-head">
      <div>
        <h2>实验结论 · 项目送审工作台</h2>
        <p class="page-desc">
          结果范围锁定当前打开的项目；跨页勾选按报告编号保留，列表插入新页首或翻页都不会错配原选择。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记结论报告
        </button>
      </div>
    </header>

    <!-- 项目归属范围：所有检索与选择都限制在这个项目内 -->
    <div class="scope-bar" data-testid="scope-bar">
      <label class="scope-picker">
        <span>当前打开项目（结果范围）</span>
        <select
          :value="scope"
          data-testid="project-scope-select"
          @change="onScopeSelect"
        >
          <option value="" disabled>请选择项目</option>
          <option
            v-for="option in scopeOptions"
            :key="option.name"
            :value="option.name"
            :data-testid="`project-option-${option.name}`"
          >
            {{ option.name }}（结论 {{ option.conclusion_count }} · 待审
            {{ option.submittable_count + option.in_review_count }} · 撤回 {{ option.withdrawn_count }}）
          </option>
        </select>
      </label>
      <div class="scope-hint">
        <span class="scope-badge" data-testid="scope-limit-hint">
          仅显示「{{ scope || '未选择项目' }}」的结论
        </span>
        <span v-if="scope" class="muted small">同名简称在 X / Y 等其他项目下的报告不会进入本清单</span>
      </div>
    </div>

    <p v-if="errorMessage" class="error-text" role="alert" data-testid="workbench-error">{{ errorMessage }}</p>
    <p v-if="notice" class="notice-text" role="status" data-testid="workbench-notice">
      {{ notice }}
      <button class="link" type="button" @click="notice = ''">关闭</button>
    </p>

    <div class="cw-layout">
      <div class="cw-main">
        <form class="filter-bar cw-filters" @submit.prevent="applyQuery">
          <label class="filter-item cw-keyword">
            <span>综合检索（简称 / 编号 / 摘要 / 方案）</span>
            <input v-model="keyword" data-testid="filter-keyword" placeholder="输入结论简称或报告编号" />
          </label>
          <label class="filter-item">
            <span>报告编号（历史查询方式）</span>
            <input v-model="reportNo" data-testid="filter-结论编号" placeholder="如 CONC-X-001" />
          </label>
          <label class="filter-item">
            <span>关联方案（历史查询方式）</span>
            <input v-model="schemeFilter" data-testid="filter-关联方案" placeholder="按关联方案检索" />
          </label>
          <label class="filter-item">
            <span>结论摘要（历史查询方式）</span>
            <input v-model="summaryFilter" data-testid="filter-结论摘要" placeholder="按结论摘要检索" />
          </label>
          <label class="filter-item">
            <span>状态</span>
            <select v-model="statusFilter" data-testid="filter-status">
              <option v-for="status in STATUS_OPTIONS" :key="status" :value="status">
                {{ status || '全部状态' }}
              </option>
            </select>
          </label>
          <button class="btn primary" data-testid="query" type="submit">查询</button>
          <button class="btn ghost" data-testid="reset" type="button" @click="resetQuery">重置条件</button>
        </form>

        <div class="table-scroll cw-table-scroll">
          <table class="data-table cw-table">
            <thead>
              <tr>
                <th class="col-check">勾选</th>
                <th>报告编号</th>
                <th>结论简称</th>
                <th>所属项目</th>
                <th>关联方案</th>
                <th>结论摘要</th>
                <th>状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in rows"
                :key="String(row.id)"
                :data-testid="`conclusion-row-${row.id}`"
                :data-status="String(row.status)"
                :data-project="String(row['所属项目'] ?? '')"
              >
                <td class="col-check">
                  <input
                    type="checkbox"
                    class="row-check"
                    :data-testid="`conclusion-check-${row.id}`"
                    :checked="isSelected(Number(row.id))"
                    :disabled="row.status === '已撤回'"
                    :aria-label="`选择报告 ${row['结论编号'] ?? row.id}`"
                    @change="toggleRow(row, ($event.target as HTMLInputElement).checked)"
                  />
                </td>
                <td class="mono report-cell">{{ row['结论编号'] ?? '—' }}</td>
                <td class="short-cell">{{ row['结论简称'] || row['结论摘要'] || '—' }}</td>
                <td>
                  <span class="project-tag">{{ row['所属项目'] || '历史未归属' }}</span>
                </td>
                <td class="scheme-cell">{{ row['关联方案'] ?? '—' }}</td>
                <td class="summary-cell">{{ row['结论摘要'] ?? '—' }}</td>
                <td>
                  <span class="status-pill" :data-status="String(row.status)">{{ row.status }}</span>
                </td>
                <td class="row-actions">
                  <button
                    class="link"
                    type="button"
                    :data-testid="`action-${row.id}-提交确认`"
                    @click="runRowAction('提交确认', row)"
                  >
                    送审
                  </button>
                  <button
                    class="link"
                    type="button"
                    :data-testid="`action-${row.id}-结论审核`"
                    @click="runRowAction('结论审核', row)"
                  >
                    结论审核
                  </button>
                  <button
                    class="link danger"
                    type="button"
                    :data-testid="`action-${row.id}-撤回记录`"
                    @click="runRowAction('撤回记录', row)"
                  >
                    撤回
                  </button>
                  <button
                    class="link"
                    type="button"
                    :data-testid="`history-open-${row.id}`"
                    @click="openHistory(Number(row.id))"
                  >
                    历史
                  </button>
                </td>
              </tr>
              <tr v-if="!rows.length">
                <td colspan="8" class="empty-state">
                  {{ scope ? `项目「${scope}」下没有符合条件的结论，可先登记报告` : '请先在顶部打开一个项目' }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="pager" data-testid="pager">
          <span class="pager-info" data-testid="pager-info">共 {{ total }} 条 · 第 {{ page }} / {{ totalPages }} 页</span>
          <label class="page-size">
            每页
            <select v-model.number="size" data-testid="page-size" @change="changeSize">
              <option v-for="optionSize in PAGE_SIZES" :key="optionSize" :value="optionSize">{{ optionSize }}</option>
            </select>
            条
          </label>
          <button class="btn" type="button" data-testid="page-prev" :disabled="page <= 1" @click="goPage(page - 1)">
            上一页
          </button>
          <button
            v-for="pageNumber in pageNumbers"
            :key="pageNumber"
            class="btn page-num"
            :class="{ active: pageNumber === page }"
            type="button"
            :data-testid="`page-button-${pageNumber}`"
            @click="goPage(pageNumber)"
          >
            {{ pageNumber }}
          </button>
          <button
            class="btn"
            type="button"
            data-testid="page-next"
            :disabled="page >= totalPages"
            @click="goPage(page + 1)"
          >
            下一页
          </button>
        </div>
      </div>

      <aside class="cw-side">
        <!-- 跨页选择篮：以 id 为键，不随页序变化 -->
        <section class="panel" data-testid="selection-tray">
          <header class="panel-head">
            <h3>本次选择 <span class="count-badge" data-testid="selection-count">{{ selectedCount }}</span></h3>
            <div class="panel-tools">
              <button class="link" type="button" data-testid="recover-selection" @click="recoverSelection">
                恢复核对
              </button>
              <button
                class="link danger"
                type="button"
                data-testid="selection-clear"
                :disabled="!selectedCount"
                @click="clearSelection"
              >
                清空
              </button>
            </div>
          </header>
          <p class="panel-tip">跨页勾选按报告编号保留；插入新页首、翻页或重新查询都不会改变本次选择。</p>
          <ul class="basket-list">
            <li
              v-for="item in selectedItems"
              :key="item.id"
              class="basket-item"
              :data-testid="`selection-item-${item.id}`"
            >
              <div class="basket-main">
                <span class="mono report-no">{{ item.reportNo || `#${item.id}` }}</span>
                <span class="basket-name">{{ item.shortName || '—' }}</span>
                <span class="status-pill sm" :data-status="item.status">{{ item.status }}</span>
              </div>
              <button
                class="link danger"
                type="button"
                :data-testid="`selection-remove-${item.id}`"
                @click="removeBasket(item.id); persistLocalSelection(); scheduleServerSync()"
              >
                移除
              </button>
            </li>
            <li v-if="!selectedItems.length" class="basket-empty">尚未勾选；在各页勾选后会汇集到这里。</li>
          </ul>

          <div v-if="recheckSummary.total" class="recheck-summary" data-testid="recheck-summary">
            <span class="chip chip-ready">可继续 {{ recheckSummary.ready ?? 0 }}</span>
            <span class="chip chip-withdrawn">已撤回 {{ recheckSummary.withdrawn ?? 0 }}</span>
            <span class="chip chip-review">送审中 {{ recheckSummary.in_review ?? 0 }}</span>
            <span class="chip chip-confirmed">已确认 {{ recheckSummary.confirmed ?? 0 }}</span>
            <span
              v-if="(recheckSummary.missing ?? 0) + (recheckSummary.out_of_scope ?? 0) + (recheckSummary.invalid ?? 0) > 0"
              class="chip chip-bad"
            >
              异常 {{ (recheckSummary.missing ?? 0) + (recheckSummary.out_of_scope ?? 0) + (recheckSummary.invalid ?? 0) }}
            </span>
          </div>
          <p v-if="syncingSelection" class="muted small">正在按实际编号回查选择…</p>

          <button
            class="btn primary block"
            type="button"
            data-testid="batch-submit"
            :disabled="submitting || !selectedCount || !scope"
            @click="submitBatch"
          >
            {{ submitting ? '正在按编号送审…' : `批量送审所选 ${selectedCount} 条` }}
          </button>
        </section>

        <!-- 项目待审清单：与筛选清单同一项目口径，勾选共享同一选择篮 -->
        <section class="panel" data-testid="pending-panel">
          <header class="panel-head">
            <h3>项目待审清单</h3>
            <span class="muted small" data-testid="pending-count">{{ summary?.pending_review.length ?? 0 }} 条</span>
          </header>
          <p class="panel-tip" data-testid="reconcile-counts">
            当前筛选 {{ total }} 条 · 项目待审 {{ summary?.pending_review.length ?? 0 }} 条 · 已选
            {{ selectedCount }} 条（同一项目归属口径）。
          </p>
          <ul class="pending-list">
            <li
              v-for="item in (summary?.pending_review ?? []).slice(0, 50)"
              :key="String(item.id)"
              :data-testid="`pending-item-${item.id}`"
            >
              <label class="pending-row">
                <input
                  type="checkbox"
                  :data-testid="`pending-check-${item.id}`"
                  :checked="isSelected(Number(item.id))"
                  @change="togglePending(item, ($event.target as HTMLInputElement).checked)"
                />
                <span class="mono">{{ item['结论编号'] }}</span>
                <span class="pending-name">{{ item['结论简称'] || item['结论摘要'] }}</span>
                <span class="status-pill sm" :data-status="String(item.status)">{{ item.status }}</span>
              </label>
            </li>
            <li v-if="summary && !summary.pending_review.length" class="basket-empty">该项目暂无待审结论。</li>
          </ul>
          <div v-if="summary?.withdrawn.length" class="withdrawn-box" data-testid="withdrawn-box">
            已撤回 {{ summary.withdrawn.length }} 条（可从原项目定位）：
            <span v-for="item in summary.withdrawn.slice(0, 10)" :key="String(item.id)" class="mono withdrawn-no">
              {{ item['结论编号'] }}
            </span>
          </div>
        </section>

        <!-- 送审回执列表 -->
        <section class="panel" data-testid="receipt-list">
          <header class="panel-head">
            <h3>送审回执</h3>
            <button class="link" type="button" data-testid="receipt-refresh" @click="loadReceipts">刷新</button>
          </header>
          <ul class="receipt-list">
            <li
              v-for="receipt in receipts"
              :key="receipt.batch_id"
              class="receipt-list-item"
              :data-testid="`receipt-item-${receipt.batch_id}`"
            >
              <button
                class="receipt-open"
                type="button"
                :data-testid="`receipt-open-${receipt.batch_id}`"
                @click="openReceipt(receipt.batch_id)"
              >
                <span class="mono">{{ receipt.batch_id }}</span>
                <span class="receipt-meta-line">
                  {{ receipt.created_at }} · {{ receipt.project || '未分项目' }} · 成功
                  {{ receipt.counts.submitted ?? 0 }} / 撤回 {{ receipt.counts.withdrawn ?? 0 }}
                </span>
              </button>
            </li>
            <li v-if="!receipts.length" class="basket-empty">暂无回执，批量送审后可在此随时查看。</li>
          </ul>
        </section>

        <!-- 项目审阅台账 -->
        <section class="panel" data-testid="ledger-panel">
          <header class="panel-head">
            <h3>项目审阅台账</h3>
          </header>
          <ul class="ledger-list">
            <li
              v-for="entry in ledger.slice(0, 30)"
              :key="entry.ledger_id"
              class="ledger-row"
              :data-testid="`ledger-row-${entry.ledger_id}`"
            >
              <span class="mono">{{ entry.report_no }}</span>
              <span class="ledger-flow">{{ entry.action }}：{{ entry.from_status }} → {{ entry.to_status }}</span>
              <time class="ledger-time">{{ entry.created_at }}</time>
            </li>
            <li v-if="!ledger.length" class="basket-empty">台账暂无送审同步记录。</li>
          </ul>
        </section>
      </aside>
    </div>

    <!-- 登记结论报告弹窗 -->
    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal cw-modal" @submit.prevent="submitCreate">
        <h3>登记实验结论报告</h3>
        <p class="panel-tip">
          填写「所属项目」与「结论简称」后，同名简称可按项目隔离检索；结论编号等历史字段查询方式保持兼容。
        </p>
        <div class="create-grid">
          <label v-for="field in CONCLUSION_FIELDS" :key="field" class="create-field">
            <span>
              {{ field }}<em v-if="REQUIRED_FIELDS.includes(field)" class="req-mark">*</em>
            </span>
            <input
              v-model="createValues[field]"
              :data-testid="`create-${field}`"
              :required="REQUIRED_FIELDS.includes(field)"
            />
          </label>
        </div>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" type="submit" data-testid="submit-create" :disabled="creating">
            {{ creating ? '提交中…' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <!-- 回执详情：逐项结果、撤回历史入口、原查询恢复 -->
    <div
      v-if="receiptModalOpen && activeReceipt"
      class="modal-backdrop"
      data-testid="receipt-modal"
      @click.self="receiptModalOpen = false"
    >
      <div class="modal cw-modal receipt-modal-box">
        <header class="modal-head">
          <h3>
            送审回执 <span class="mono receipt-no" data-testid="receipt-no">{{ activeReceipt.batch_id }}</span>
          </h3>
          <button class="btn ghost" type="button" data-testid="receipt-close" @click="receiptModalOpen = false">
            关闭
          </button>
        </header>

        <div class="receipt-meta-grid">
          <div><span>项目</span><strong data-testid="receipt-project">{{ activeReceipt.project || '—' }}</strong></div>
          <div><span>动作</span><strong>{{ activeReceipt.action }}</strong></div>
          <div><span>生成时间</span><strong>{{ activeReceipt.created_at }}</strong></div>
          <div><span>批次状态</span><strong :data-status="activeReceipt.status">{{ activeReceipt.status }}</strong></div>
        </div>
        <p class="receipt-message" data-testid="receipt-message">{{ activeReceipt.message }}</p>

        <div class="original-query" data-testid="original-query">
          <span class="oq-label">本次原查询：</span>
          <code class="oq-code">{{ formatQuery(activeReceipt.query) }}</code>
          <button class="btn" type="button" data-testid="restore-query" @click="restoreQuery(activeReceipt.query)">
            按原查询回到项目重选
          </button>
        </div>

        <div class="receipt-items">
          <div
            v-for="item in activeReceipt.items"
            :key="String(item.id ?? item.requested)"
            class="receipt-row"
            :data-testid="`receipt-item-${item.id ?? item.requested}`"
            :data-outcome="item.outcome"
          >
            <div class="receipt-row-main">
              <span class="mono">{{ item['报告编号'] || item.requested }}</span>
              <span class="receipt-short">{{ item['结论简称'] || item['结论摘要'] || '—' }}</span>
              <span class="status-pill sm" :data-status="item.status">{{ item.status || '—' }}</span>
              <span class="outcome-badge" :class="`outcome-${item.outcome}`" data-testid="receipt-outcome">
                {{ outcomeLabel(item.outcome) }}
              </span>
            </div>
            <p class="receipt-msg">{{ item.message }}</p>
            <div v-if="item.outcome === 'withdrawn' && item.id !== null" class="receipt-row-actions">
              <button
                class="btn small"
                type="button"
                :data-testid="`receipt-history-${item.id}`"
                @click="openHistory(Number(item.id))"
              >
                查看撤回历史
              </button>
              <button
                class="btn primary small"
                type="button"
                :data-testid="`repick-${item.id}`"
                @click="restoreQuery(activeReceipt.query)"
              >
                从 {{ activeReceipt.project || '原项目' }} 重新挑合法报告
              </button>
            </div>
          </div>
        </div>

        <div class="modal-actions">
          <button class="btn" type="button" data-testid="receipt-recheck" @click="recheckActiveReceipt">
            重新核对各项当前状态
          </button>
          <button
            v-if="activeReceipt.status === 'processing'"
            class="btn primary"
            type="button"
            data-testid="receipt-resume"
            :disabled="resumeBusy"
            @click="resumeActiveReceipt"
          >
            {{ resumeBusy ? '恢复中…' : '恢复中断批次' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 单条结论历史 -->
    <div
      v-if="historyOpen && historyData"
      class="modal-backdrop"
      data-testid="history-modal"
      @click.self="historyOpen = false"
    >
      <div class="modal cw-modal history-modal-box">
        <header class="modal-head">
          <h3>报告历史 · <span class="mono">{{ historyData.entry['结论编号'] }}</span></h3>
          <button class="btn ghost" type="button" data-testid="history-close" @click="historyOpen = false">
            关闭
          </button>
        </header>
        <div class="history-summary">
          <p>
            <strong>结论简称：</strong>{{ historyData.entry['结论简称'] || historyData.entry['结论摘要'] || '—' }}
          </p>
          <p>
            <strong>所属项目：</strong>{{ historyData.entry['所属项目'] || '历史未归属' }}
            <span class="history-status-gap"></span>
            <strong>当前状态：</strong>
            <span class="status-pill" :data-status="String(historyData.entry.status)">{{ historyData.entry.status }}</span>
          </p>
        </div>
        <ol class="timeline">
          <li
            v-for="(event, index) in historyData.history"
            :key="index"
            class="timeline-event"
            :data-testid="`history-event-${index}`"
          >
            <span class="timeline-dot" :data-action="event.action"></span>
            <div class="timeline-body">
              <div class="timeline-head">
                <strong>{{ event.action }}</strong>
                <time>{{ event.at }}</time>
              </div>
              <p v-if="event.from || event.to" class="timeline-flow">
                {{ event.from || '（登记入库）' }} → {{ event.to }}
              </p>
              <p v-if="event.message" class="timeline-msg">{{ event.message }}</p>
            </div>
          </li>
          <li v-if="!historyData.history.length" class="basket-empty">该历史报告暂无操作流水。</li>
        </ol>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { createEntry, runAction as applyAction } from '@/api/backend-service'
import {
  createBatch,
  fetchConclusionHistory,
  fetchLedger,
  fetchProjectOptions,
  fetchProjectSummary,
  fetchSelection,
  fetchBatch,
  listBatches,
  listConclusionPage,
  resumeBatch,
  saveSelection,
} from '@/api/conclusion-workflow'
import type {
  BatchReceipt,
  EntryRow,
  HistoryEvent,
  LedgerEntry,
  ProjectOption,
  ProjectSummary,
  ResolvedConclusion,
} from '@/data/types'

const CONCLUSION_FIELDS = [
  '结论编号',
  '结论简称',
  '所属项目',
  '关联方案',
  '结论摘要',
  '数据附件',
  '负责人',
  '附注',
] as const
const REQUIRED_FIELDS = ['结论编号', '关联方案', '结论摘要']
const STATUS_OPTIONS = ['', '草稿', '待确认', '已确认', '已撤回']
const PAGE_SIZES = [5, 10, 20, 50]
const LS_SCOPE_KEY = 'conclusion-workbench:scope'

type BasketItem = {
  id: number
  reportNo: string
  shortName: string
  project: string
  status: string
}

const route = useRoute()
const router = useRouter()

const initialQueryProject = typeof route.query.project === 'string' ? route.query.project : ''

const projects = ref<ProjectOption[]>([])
// 深度链接 /conclusion?project=X 在首帧就锁定项目范围；onMounted 再补全项目清单与数据。
const scope = ref(initialQueryProject)
const keyword = ref('')
const reportNo = ref('')
const schemeFilter = ref('')
const summaryFilter = ref('')
const statusFilter = ref('')
const page = ref(1)
const size = ref(10)
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const notice = ref('')

const selected = ref<Record<number, BasketItem>>({})
const selectionId = ref<string | null>(null)
const recheckItems = ref<ResolvedConclusion[]>([])
const recheckSummary = ref<Record<string, number>>({})
const syncingSelection = ref(false)
const submitting = ref(false)

const receipts = ref<BatchReceipt[]>([])
const activeReceipt = ref<BatchReceipt | null>(null)
const receiptModalOpen = ref(false)
const resumeBusy = ref(false)
const ledger = ref<LedgerEntry[]>([])
const summary = ref<ProjectSummary | null>(null)

const historyData = ref<{ entry: EntryRow; history: HistoryEvent[] } | null>(null)
const historyOpen = ref(false)

const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})

let requestSeq = 0
let syncTimer: ReturnType<typeof setTimeout> | undefined
let noticeTimer: ReturnType<typeof setTimeout> | undefined

const selectedItems = computed(() =>
  Object.values(selected.value).sort((a, b) => a.id - b.id),
)
const selectedIds = computed(() => selectedItems.value.map((item) => item.id))
const selectedCount = computed(() => selectedItems.value.length)
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / size.value)))
const pageNumbers = computed(() => {
  const target = page.value
  const max = totalPages.value
  const candidates = new Set<number>([1, max, target - 1, target, target + 1])
  return [...candidates].filter((n) => n >= 1 && n <= max).sort((a, b) => a - b)
})
const scopeOptions = computed<ProjectOption[]>(() => {
  if (scope.value && !projects.value.some((option) => option.name === scope.value)) {
    const synthetic: ProjectOption = {
      name: scope.value,
      project_id: null,
      conclusion_count: 0,
      draft_count: 0,
      submittable_count: 0,
      in_review_count: 0,
      confirmed_count: 0,
      withdrawn_count: 0,
    }
    return [synthetic, ...projects.value]
  }
  return projects.value
})

function errorText(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback
}

function flash(message: string) {
  notice.value = message
  if (noticeTimer) clearTimeout(noticeTimer)
  noticeTimer = setTimeout(() => {
    notice.value = ''
  }, 7000)
}

function isSelected(id: number): boolean {
  return Boolean(selected.value[id])
}

function currentQuery(): Record<string, string> {
  return {
    project: scope.value,
    keyword: keyword.value.trim(),
    结论编号: reportNo.value.trim(),
    关联方案: schemeFilter.value.trim(),
    结论摘要: summaryFilter.value.trim(),
    status: statusFilter.value,
  }
}

function selectionStorageKey(): string {
  return `conclusion-workbench:selection:${scope.value || '_all'}`
}

function persistLocalSelection() {
  try {
    localStorage.setItem(
      selectionStorageKey(),
      JSON.stringify({
        selectionId: selectionId.value,
        items: selectedItems.value,
        ids: selectedIds.value,
        savedAt: new Date().toISOString(),
        query: currentQuery(),
      }),
    )
  } catch {
    /* 隐私模式等场景下 localStorage 不可用时，服务端会话仍可恢复 */
  }
}

function loadLocalSelection() {
  try {
    const raw = localStorage.getItem(selectionStorageKey())
    if (!raw) {
      selected.value = {}
      selectionId.value = null
      recheckItems.value = []
      recheckSummary.value = {}
      return
    }
    const data = JSON.parse(raw) as { selectionId?: string | null; items?: BasketItem[] }
    const map: Record<number, BasketItem> = {}
    for (const item of data.items ?? []) map[item.id] = item
    selected.value = map
    selectionId.value = data.selectionId ?? null
  } catch {
    selected.value = {}
    selectionId.value = null
  }
}

async function loadProjects() {
  try {
    const result = await fetchProjectOptions()
    projects.value = result.projects
  } catch (error) {
    errorMessage.value = errorText(error, '项目清单读取失败')
  }
}

async function loadSummary() {
  if (!scope.value) {
    summary.value = null
    return
  }
  try {
    summary.value = await fetchProjectSummary(scope.value)
  } catch {
    summary.value = null
  }
}

async function loadReceipts() {
  try {
    const result = await listBatches(scope.value || undefined)
    receipts.value = result.batches
  } catch {
    receipts.value = []
  }
}

async function loadLedger() {
  try {
    const result = await fetchLedger(scope.value || undefined)
    ledger.value = result.entries
  } catch {
    ledger.value = []
  }
}

async function reload() {
  const seq = ++requestSeq
  errorMessage.value = ''
  try {
    const payload = await listConclusionPage({
      project: scope.value || undefined,
      keyword: keyword.value.trim() || undefined,
      结论编号: reportNo.value.trim() || undefined,
      关联方案: schemeFilter.value.trim() || undefined,
      结论摘要: summaryFilter.value.trim() || undefined,
      status: statusFilter.value || undefined,
      page: page.value,
      size: size.value,
    })
    if (seq !== requestSeq) return
    rows.value = payload.items
    total.value = payload.total
    // 用当前页最新记录刷新选择篮中的编号/简称/状态快照；不在本页的选择保持不变。
    for (const row of payload.items) {
      const id = Number(row.id)
      const basket = selected.value[id]
      if (basket) {
        selected.value[id] = {
          ...basket,
          status: String(row.status),
          reportNo: String(row['结论编号'] ?? basket.reportNo),
          shortName: String(row['结论简称'] || row['结论摘要'] || basket.shortName),
          project: String(row['所属项目'] || scope.value),
        }
      }
    }
  } catch (error) {
    if (seq === requestSeq) errorMessage.value = errorText(error, '结论列表读取失败')
  }
}

async function openProject(name: string, options: { syncUrl?: boolean } = {}) {
  scope.value = name
  try {
    localStorage.setItem(LS_SCOPE_KEY, name)
  } catch {
    /* ignore */
  }
  page.value = 1
  loadLocalSelection()
  if (options.syncUrl) {
    await router.replace({ path: '/conclusion', query: { project: name } })
  }
  await Promise.all([reload(), loadSummary(), loadReceipts(), loadLedger()])
}

function onScopeSelect(event: Event) {
  const name = (event.target as HTMLSelectElement).value
  if (!name) return
  keyword.value = ''
  reportNo.value = ''
  schemeFilter.value = ''
  summaryFilter.value = ''
  statusFilter.value = ''
  page.value = 1
  void openProject(name, { syncUrl: true })
}

function applyQuery() {
  page.value = 1
  void reload()
}

function resetQuery() {
  keyword.value = ''
  reportNo.value = ''
  schemeFilter.value = ''
  summaryFilter.value = ''
  statusFilter.value = ''
  page.value = 1
  void reload()
}

function goPage(target: number) {
  if (target < 1 || target > totalPages.value || target === page.value) return
  page.value = target
  void reload()
}

function changeSize() {
  page.value = 1
  void reload()
}

function addBasketFromRow(row: EntryRow) {
  const id = Number(row.id)
  selected.value = {
    ...selected.value,
    [id]: {
      id,
      reportNo: String(row['结论编号'] ?? ''),
      shortName: String(row['结论简称'] || row['结论摘要'] || ''),
      project: String(row['所属项目'] ?? scope.value),
      status: String(row.status),
    },
  }
}

function removeBasket(id: number) {
  const next = { ...selected.value }
  delete next[id]
  selected.value = next
}

function toggleRow(row: EntryRow, checked: boolean) {
  const id = Number(row.id)
  if (checked) addBasketFromRow(row)
  else removeBasket(id)
  persistLocalSelection()
  scheduleServerSync()
}

function togglePending(item: EntryRow, checked: boolean) {
  const id = Number(item.id)
  if (checked) {
    selected.value = {
      ...selected.value,
      [id]: {
        id,
        reportNo: String(item['结论编号'] ?? ''),
        shortName: String(item['结论简称'] || item['结论摘要'] || ''),
        project: String(item['所属项目'] ?? scope.value),
        status: String(item.status),
      },
    }
  } else {
    removeBasket(id)
  }
  persistLocalSelection()
  scheduleServerSync()
}

function clearSelection() {
  selected.value = {}
  selectionId.value = null
  recheckItems.value = []
  recheckSummary.value = {}
  persistLocalSelection()
}

function scheduleServerSync() {
  if (!scope.value || selectedCount.value === 0) return
  if (syncTimer) clearTimeout(syncTimer)
  syncTimer = setTimeout(() => {
    void syncSelection()
  }, 350)
}

async function syncSelection() {
  if (!scope.value) {
    flash('请先打开要送审的项目')
    return
  }
  if (selectedCount.value === 0) {
    recheckItems.value = []
    recheckSummary.value = {}
    return
  }
  syncingSelection.value = true
  try {
    const result = await saveSelection({
      project: scope.value,
      ids: selectedIds.value,
      query: currentQuery(),
      selection_id: selectionId.value,
    })
    selectionId.value = result.selection.selection_id
    recheckItems.value = result.items
    recheckSummary.value = result.summary
    for (const item of result.items) {
      if (item.id !== null && selected.value[item.id]) {
        selected.value[item.id] = {
          ...selected.value[item.id],
          status: item.status,
          reportNo: item['报告编号'] || selected.value[item.id].reportNo,
          shortName: item['结论简称'] || item['结论摘要'] || selected.value[item.id].shortName,
        }
      }
    }
    persistLocalSelection()
  } catch (error) {
    errorMessage.value = errorText(error, '选择回查失败')
  } finally {
    syncingSelection.value = false
  }
}

async function recoverSelection() {
  if (!selectionId.value) {
    await syncSelection()
    return
  }
  try {
    const detail = await fetchSelection(selectionId.value)
    recheckItems.value = detail.items
    recheckSummary.value = detail.summary
    for (const item of detail.items) {
      if (item.id !== null && selected.value[item.id]) {
        selected.value[item.id] = {
          ...selected.value[item.id],
          status: item.status,
          reportNo: item['报告编号'] || selected.value[item.id].reportNo,
          shortName: item['结论简称'] || item['结论摘要'] || selected.value[item.id].shortName,
        }
      }
    }
    persistLocalSelection()
    const withdrawn = detail.summary.withdrawn ?? 0
    const ready = detail.summary.ready ?? 0
    flash(`已恢复选择会话：可继续 ${ready} 条，已撤回 ${withdrawn} 条，系统按实际编号重新核对`)
  } catch (error) {
    errorMessage.value = errorText(error, '选择恢复失败')
    await syncSelection()
  }
}

async function submitBatch() {
  if (!scope.value) {
    errorMessage.value = '请先在顶部打开要送审的项目'
    return
  }
  if (selectedCount.value === 0) {
    errorMessage.value = '请先勾选本次要送审的结论（支持跨页选择）'
    return
  }
  submitting.value = true
  errorMessage.value = ''
  try {
    // 提交前最后一次按实际编号回查，绝不使用页序猜测选择。
    await syncSelection()
    const receipt = await createBatch({
      project: scope.value,
      ids: selectedIds.value,
      selection_id: selectionId.value,
      query: currentQuery(),
      action: '提交确认',
    })
    activeReceipt.value = receipt
    receiptModalOpen.value = true
    receipts.value = [receipt, ...receipts.value.filter((item) => item.batch_id !== receipt.batch_id)]
    flash(receipt.message || '批量送审完成')
    persistLocalSelection()
    await Promise.all([reload(), loadSummary(), loadLedger(), loadReceipts()])
  } catch (error) {
    errorMessage.value = errorText(error, '批量送审失败')
  } finally {
    submitting.value = false
  }
}

async function openReceipt(batchId: string) {
  try {
    activeReceipt.value = await fetchBatch(batchId)
    receiptModalOpen.value = true
  } catch (error) {
    errorMessage.value = errorText(error, '回执读取失败')
  }
}

async function recheckActiveReceipt() {
  if (!activeReceipt.value) return
  try {
    activeReceipt.value = await fetchBatch(activeReceipt.value.batch_id)
    flash('已按回执中的原始编号重新核对各项当前状态')
  } catch (error) {
    errorMessage.value = errorText(error, '回执核对失败')
  }
}

async function resumeActiveReceipt() {
  if (!activeReceipt.value) return
  resumeBusy.value = true
  try {
    activeReceipt.value = await resumeBatch(activeReceipt.value.batch_id)
    await loadReceipts()
    flash(activeReceipt.value.message || '批次已恢复处理')
  } catch (error) {
    errorMessage.value = errorText(error, '批次恢复失败')
  } finally {
    resumeBusy.value = false
  }
}

async function openHistory(entryId: number) {
  try {
    historyData.value = await fetchConclusionHistory(entryId)
    historyOpen.value = true
  } catch (error) {
    errorMessage.value = errorText(error, '历史读取失败')
  }
}

async function restoreQuery(query?: Record<string, string>) {
  const restored = query ?? {}
  const targetProject = restored.project || scope.value
  keyword.value = restored.keyword || ''
  reportNo.value = restored['结论编号'] || restored.report_no || ''
  schemeFilter.value = restored['关联方案'] || ''
  summaryFilter.value = restored['结论摘要'] || ''
  statusFilter.value = restored.status || ''
  page.value = 1
  receiptModalOpen.value = false
  historyOpen.value = false
  if (targetProject && targetProject !== scope.value) {
    await openProject(targetProject, { syncUrl: true })
  } else {
    await reload()
  }
  await router.replace({
    path: '/conclusion',
    query: { project: scope.value, ...(keyword.value ? { keyword: keyword.value } : {}) },
  })
  flash(`已按回执原查询回到项目「${scope.value}」，可从该项目重新挑选合法报告`)
  requestAnimationFrame(() => {
    document.querySelector('.cw-table-scroll')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  })
}

function openCreate() {
  createValues.value = Object.fromEntries(CONCLUSION_FIELDS.map((field) => [field, '']))
  // 登记时默认归属当前打开的项目，减少同名简称误登记到别的项目。
  if (scope.value) createValues.value['所属项目'] = scope.value
  errorMessage.value = ''
  showCreate.value = true
}

async function submitCreate() {
  creating.value = true
  errorMessage.value = ''
  try {
    const result = await createEntry('conclusion', createValues.value)
    if (!result.ok) throw new Error(result.message)
    showCreate.value = false
    flash(`结论 ${createValues.value['结论编号'] || ''} 已登记，最新资料将排到列表页首`)
    page.value = 1
    await Promise.all([loadProjects(), reload(), loadSummary(), loadReceipts()])
  } catch (error) {
    errorMessage.value = errorText(error, '登记失败')
  } finally {
    creating.value = false
  }
}

async function runRowAction(action: string, row: EntryRow) {
  errorMessage.value = ''
  try {
    const result = await applyAction('conclusion', Number(row.id), action)
    if (!result.ok) throw new Error(result.message)
    flash(result.message)
    await Promise.all([reload(), loadSummary(), loadReceipts()])
    await syncSelection()
  } catch (error) {
    errorMessage.value = errorText(error, '操作失败')
  }
}

function formatQuery(query: Record<string, string>): string {
  const text = Object.entries(query)
    .filter(([, value]) => Boolean(value))
    .map(([key, value]) => `${key}=${value}`)
    .join('  ')
  return text || '（无条件，仅项目范围）'
}

function outcomeLabel(outcome: string): string {
  const labels: Record<string, string> = {
    submitted: '已送审',
    withdrawn: '已撤回',
    in_review: '送审中',
    confirmed: '已确认',
    out_of_scope: '越项目拦截',
    missing: '编号缺失',
    failed: '处理失败',
  }
  return labels[outcome] ?? outcome
}

watch(
  () => route.query.project,
  (value) => {
    const name = typeof value === 'string' ? value : ''
    if (name && name !== scope.value) void openProject(name)
  },
)

onMounted(async () => {
  await loadProjects()
  const queryProject = typeof route.query.project === 'string' ? route.query.project : ''
  const initial = queryProject || localStorage.getItem(LS_SCOPE_KEY) || projects.value[0]?.name || ''
  if (initial) {
    await openProject(initial, { syncUrl: !queryProject })
  } else {
    await reload()
  }
  if (selectedCount.value > 0) void syncSelection()
})
</script>

<style scoped>
.conclusion-page {
  --cw-brand: #175849;
}
.cw-head {
  flex-wrap: wrap;
}
.scope-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 14px;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px 16px;
  margin: 14px 0;
}
.scope-picker {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12px;
  color: var(--muted);
}
.scope-picker select {
  min-width: 320px;
  max-width: 560px;
  font: inherit;
  padding: 9px 10px;
  border: 1px solid #9eafa4;
  border-radius: 6px;
  background: #fff;
  color: #192e27;
}
.scope-hint {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-bottom: 2px;
}
.scope-badge {
  display: inline-block;
  align-self: flex-start;
  background: #dce9cc;
  color: #163e32;
  border-radius: 999px;
  padding: 4px 12px;
  font-size: 13px;
  font-weight: 700;
}
.notice-text {
  background: #eef6ec;
  border: 1px solid #b9d6b0;
  color: #23501f;
  border-radius: 8px;
  padding: 8px 12px;
  font-size: 13px;
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}
.cw-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 380px;
  gap: 16px;
  align-items: start;
}
.cw-main {
  min-width: 0;
}
.cw-filters {
  margin-top: 0;
}
.cw-filters .cw-keyword {
  flex: 1 1 240px;
}
.cw-filters select {
  font: inherit;
  padding: 8px;
  border: 1px solid #9eafa4;
  border-radius: 6px;
  background: #fff;
}
.cw-table-scroll {
  max-height: none;
}
.cw-table th,
.cw-table td {
  vertical-align: middle;
}
.col-check {
  width: 44px;
  text-align: center;
}
.row-check {
  width: 16px;
  height: 16px;
  accent-color: var(--cw-brand);
  cursor: pointer;
}
.row-check:disabled {
  cursor: not-allowed;
  opacity: 0.45;
}
.mono {
  font-family: 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12.5px;
  white-space: nowrap;
}
.report-cell {
  font-weight: 700;
  color: #163e32;
}
.short-cell {
  font-weight: 600;
  min-width: 120px;
}
.summary-cell {
  max-width: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.project-tag {
  display: inline-block;
  background: #e6ede7;
  color: #344e40;
  border-radius: 6px;
  padding: 2px 8px;
  font-size: 12px;
  white-space: nowrap;
}
.status-pill {
  display: inline-block;
  border-radius: 999px;
  padding: 2px 10px;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  background: #eef2f0;
  color: #50665e;
}
.status-pill.sm {
  font-size: 11px;
  padding: 1px 8px;
}
.status-pill[data-status='草稿'] {
  background: #e8edf3;
  color: #33506e;
}
.status-pill[data-status='待确认'] {
  background: #fdf0d9;
  color: #8a5a12;
}
.status-pill[data-status='已确认'] {
  background: #dcf0e2;
  color: #1d6b3a;
}
.status-pill[data-status='已撤回'] {
  background: #fbe3e0;
  color: #a1261a;
}
.link.danger {
  color: #b42318;
}
.pager {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 12px;
}
.pager-info {
  font-size: 12.5px;
  color: var(--muted);
  margin-right: auto;
}
.page-size {
  font-size: 12.5px;
  color: var(--muted);
  display: flex;
  align-items: center;
  gap: 4px;
}
.page-size select {
  font: inherit;
  padding: 4px 6px;
  border: 1px solid #9eafa4;
  border-radius: 6px;
  background: #fff;
}
.page-num.active {
  background: var(--cw-brand);
  border-color: var(--cw-brand);
  color: #fff;
  font-weight: 700;
}
.cw-side {
  display: flex;
  flex-direction: column;
  gap: 14px;
  position: sticky;
  top: 16px;
  max-height: calc(100dvh - 32px);
  overflow-y: auto;
  padding-right: 2px;
}
.panel {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px;
}
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
}
.panel-head h3 {
  margin: 0;
  font-size: 15px;
  display: flex;
  align-items: center;
  gap: 8px;
}
.panel-tools {
  display: flex;
  gap: 10px;
}
.count-badge {
  display: inline-grid;
  place-items: center;
  min-width: 22px;
  height: 22px;
  padding: 0 7px;
  border-radius: 999px;
  background: var(--cw-brand);
  color: #fff;
  font-size: 12px;
}
.panel-tip {
  font-size: 12px;
  color: var(--muted);
  line-height: 1.6;
  margin: 0 0 10px;
}
.small {
  font-size: 12px;
}
.muted {
  color: var(--muted);
}
.basket-list,
.pending-list,
.receipt-list,
.ledger-list,
.timeline {
  list-style: none;
  margin: 0;
  padding: 0;
}
.basket-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 8px 10px;
  margin-bottom: 8px;
  background: #fafcfb;
}
.basket-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.basket-main .report-no {
  font-weight: 700;
  color: #163e32;
}
.basket-name {
  font-size: 12.5px;
  color: #334e40;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.basket-empty {
  font-size: 12.5px;
  color: var(--muted);
  text-align: center;
  padding: 14px 8px;
}
.recheck-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 8px 0 10px;
}
.chip {
  font-size: 11.5px;
  border-radius: 999px;
  padding: 2px 9px;
  background: #eef2f0;
  color: #50665e;
}
.chip-ready {
  background: #dcf0e2;
  color: #1d6b3a;
}
.chip-withdrawn {
  background: #fbe3e0;
  color: #a1261a;
}
.chip-review {
  background: #fdf0d9;
  color: #8a5a12;
}
.chip-confirmed {
  background: #e6ede7;
  color: #344e40;
}
.chip-bad {
  background: #fdecea;
  color: #b42318;
}
.btn.block {
  width: 100%;
  margin-top: 6px;
  min-height: 44px;
  font-weight: 700;
}
.btn.small {
  min-height: 32px;
  padding: 4px 10px;
  font-size: 12.5px;
}
.pending-list {
  max-height: 260px;
  overflow-y: auto;
  border: 1px solid var(--border);
  border-radius: 8px;
}
.pending-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 10px;
  border-bottom: 1px solid #eef2f0;
  font-size: 12.5px;
  cursor: pointer;
}
.pending-row:last-child {
  border-bottom: none;
}
.pending-row input {
  width: 15px;
  height: 15px;
  accent-color: var(--cw-brand);
}
.pending-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.withdrawn-box {
  margin-top: 10px;
  font-size: 12px;
  color: #a1261a;
  line-height: 1.8;
}
.withdrawn-no {
  margin-right: 6px;
  background: #fbe3e0;
  border-radius: 4px;
  padding: 1px 6px;
}
.receipt-list-item {
  margin-bottom: 8px;
}
.receipt-open {
  width: 100%;
  text-align: left;
  border: 1px solid var(--border);
  background: #fafcfb;
  border-radius: 8px;
  padding: 8px 10px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.receipt-open:hover {
  border-color: var(--cw-brand);
}
.receipt-meta-line {
  font-size: 11.5px;
  color: var(--muted);
}
.ledger-row {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 2px 10px;
  padding: 7px 0;
  border-bottom: 1px solid #eef2f0;
  font-size: 12px;
}
.ledger-row:last-child {
  border-bottom: none;
}
.ledger-flow {
  color: #334e40;
}
.ledger-time {
  grid-column: 2;
  color: var(--muted);
  font-size: 11px;
}
.create-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 14px;
}
.req-mark {
  color: #b42318;
  font-style: normal;
  margin-left: 2px;
}
.cw-modal {
  width: min(860px, 100%);
}
.receipt-modal-box,
.history-modal-box {
  width: min(920px, 100%);
}
.modal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
.modal-head h3 {
  margin: 0;
  font-size: 18px;
}
.receipt-no {
  font-size: 13px;
  color: var(--cw-brand);
}
.receipt-meta-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 10px;
  margin-bottom: 10px;
}
.receipt-meta-grid div {
  background: #f6f9f7;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 8px 10px;
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 12px;
  color: var(--muted);
}
.receipt-meta-grid strong {
  font-size: 13.5px;
  color: #192e27;
}
.receipt-message {
  margin: 0 0 12px;
  font-size: 13px;
  background: #eef6ec;
  border: 1px solid #b9d6b0;
  color: #23501f;
  border-radius: 8px;
  padding: 8px 12px;
}
.original-query {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  border: 1px dashed #9eafa4;
  border-radius: 8px;
  padding: 10px 12px;
  margin-bottom: 14px;
  background: #fafcfb;
}
.oq-label {
  font-size: 12.5px;
  font-weight: 700;
  color: #344e40;
}
.oq-code {
  flex: 1;
  min-width: 220px;
  font-size: 12px;
  color: #50665e;
  word-break: break-all;
}
.receipt-items {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 46vh;
  overflow-y: auto;
  padding-right: 4px;
}
.receipt-row {
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px 12px;
  background: #fff;
}
.receipt-row[data-outcome='withdrawn'] {
  border-color: #e6a79f;
  background: #fdf6f5;
}
.receipt-row[data-outcome='submitted'] {
  border-color: #a9d3b6;
  background: #f6fbf7;
}
.receipt-row-main {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.receipt-short {
  font-weight: 600;
  font-size: 13px;
}
.outcome-badge {
  margin-left: auto;
  border-radius: 999px;
  padding: 2px 10px;
  font-size: 12px;
  font-weight: 700;
}
.outcome-submitted {
  background: #dcf0e2;
  color: #1d6b3a;
}
.outcome-withdrawn {
  background: #fbe3e0;
  color: #a1261a;
}
.outcome-in_review {
  background: #fdf0d9;
  color: #8a5a12;
}
.outcome-confirmed {
  background: #e6ede7;
  color: #344e40;
}
.outcome-out_of_scope,
.outcome-missing,
.outcome-failed {
  background: #fdecea;
  color: #b42318;
}
.receipt-msg {
  margin: 6px 0 0;
  font-size: 12.5px;
  color: #50665e;
}
.receipt-row-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}
.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 16px;
}
.history-summary p {
  margin: 4px 0;
  font-size: 13px;
  color: #334e40;
}
.history-status-gap {
  display: inline-block;
  width: 18px;
}
.timeline {
  margin-top: 12px;
  max-height: 52vh;
  overflow-y: auto;
}
.timeline-event {
  display: flex;
  gap: 12px;
  padding-bottom: 14px;
  position: relative;
}
.timeline-event::before {
  content: '';
  position: absolute;
  left: 7px;
  top: 18px;
  bottom: 0;
  width: 2px;
  background: var(--border);
}
.timeline-event:last-child::before {
  display: none;
}
.timeline-dot {
  flex: 0 0 16px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  margin-top: 3px;
  background: #708c70;
  border: 3px solid #dce9cc;
  z-index: 1;
}
.timeline-dot[data-action='撤回记录'] {
  background: #b42318;
  border-color: #f3c6c0;
}
.timeline-dot[data-action='登记'] {
  background: #175849;
  border-color: #cfe0d6;
}
.timeline-body {
  min-width: 0;
  flex: 1;
}
.timeline-head {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  font-size: 13.5px;
}
.timeline-head time {
  color: var(--muted);
  font-size: 12px;
}
.timeline-flow {
  margin: 2px 0;
  font-size: 12.5px;
  color: #344e40;
}
.timeline-msg {
  margin: 2px 0 0;
  font-size: 12.5px;
  color: var(--muted);
}
@media (max-width: 1100px) {
  .cw-layout {
    grid-template-columns: 1fr;
  }
  .cw-side {
    position: static;
    max-height: none;
    overflow: visible;
  }
}
@media (max-width: 720px) {
  .scope-picker select {
    min-width: 0;
    width: 100%;
  }
  .create-grid {
    grid-template-columns: 1fr;
  }
  .summary-cell {
    max-width: 140px;
  }
}
</style>
