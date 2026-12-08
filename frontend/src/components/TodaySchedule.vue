<script setup>
import { ref, computed, onMounted } from 'vue'
import api from '../api'
import { markDataChanged } from '../utils/dataVersion'

const emit = defineEmits(['changed'])

const slots = [
  { key: 'morning', label: '上午', icon: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>' },
  { key: 'afternoon', label: '下午', icon: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>' },
  { key: 'evening', label: '晚上', icon: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>' },
]

function localDateKey(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const today = localDateKey(new Date())
const items = ref([])
const loading = ref(true)
const error = ref('')

// 弹窗里直接输入临时任务
const manualTitle = ref('')
const addingBusy = ref(false)

// 手动排期：点时间段从项目/学习任务里挑
const pickerSlot = ref(null) // null 表示关闭，否则 morning/afternoon/evening
const activeSlot = ref(null) // 当前选中的时间段标签，弹窗关闭后仍保留高亮
const pickerLoading = ref(false)
const pickerError = ref('')
const pickerBusy = ref(false)
const candidates = ref({ projects: [], tasks: [] })
const PICKABLE_PROJECT_STATUS = ['规划中', '进行中'] // 未结束的项目，排除暂停/完成/归档

const pickerSlotLabel = computed(() => slots.find((s) => s.key === pickerSlot.value)?.label || '')

// AI 排期
const aiBusy = ref(false)
const aiReply = ref('')
const aiDrafts = ref([])
const aiError = ref('')
const aiApplied = ref('')

// 拖拽状态
const drag = ref(null) // { id, title, startX, startY, active }
const ghostPos = ref({ x: 0, y: 0 })
const dropHint = ref(null) // { slot, beforeId }

const bySlot = computed(() => {
  const map = { morning: [], afternoon: [], evening: [] }
  for (const item of items.value) {
    if (map[item.slot]) map[item.slot].push(item)
  }
  for (const key of Object.keys(map)) map[key].sort((a, b) => a.sort_order - b.sort_order)
  return map
})
const doneCount = computed(() => items.value.filter((x) => x.status === '完成').length)
const checkedAi = computed(() => aiDrafts.value.filter((d) => d.checked))

// 今天已经排过的实体：按来源 ID 判断，标题集合用于兼容没有来源信息的历史数据
const scheduledSourceKeys = computed(() => {
  const keys = new Set()
  const titles = new Set()
  for (const x of items.value) {
    if (x.source_type && x.source_id) keys.add(`${x.source_type}:${x.source_id}`)
    if (x.title) titles.add(x.title.trim())
  }
  return { keys, titles }
})

function isAlreadyScheduled(kind, item) {
  const sourceType = kind === 'project' ? 'project' : 'study_task'
  const title = kind === 'project' ? item.name : item.title
  const { keys, titles } = scheduledSourceKeys.value
  return keys.has(`${sourceType}:${item.id}`) || titles.has(String(title).trim())
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const { data } = await api.get('/schedule', { params: { schedule_date: today } })
    items.value = data
  } catch (e) {
    error.value = '排期加载失败，点右上角重试'
  } finally {
    loading.value = false
  }
}

async function toggleDone(item) {
  try {
    const { data } = await api.post(`/schedule/${item.id}/toggle`)
    Object.assign(item, data.item)
    emit('changed')
    markDataChanged()
  } catch (e) {
    error.value = '更新失败，稍后再试'
  }
}

async function removeItem(id) {
  const backup = items.value.slice()
  items.value = items.value.filter((x) => x.id !== id)
  try {
    await api.delete(`/schedule/${id}`)
    emit('changed')
    markDataChanged()
  } catch (e) {
    items.value = backup
    error.value = '删除失败，已恢复'
  }
}

async function addTask() {
  const title = manualTitle.value.trim()
  const slot = pickerSlot.value
  if (!title || !slot || addingBusy.value) return
  addingBusy.value = true
  try {
    const { data } = await api.post('/schedule', {
      schedule_date: today,
      slot,
      title,
      status: '待办',
      source: 'manual',
      source_type: 'manual',
      source_id: null,
      sort_order: bySlot.value[slot].length,
    })
    items.value.push(data)
    manualTitle.value = ''
    pickerSlot.value = null
    emit('changed')
    markDataChanged()
  } catch (e) {
    pickerError.value = '添加失败，稍后再试'
  } finally {
    addingBusy.value = false
  }
}

// ---------- 手动排期：点时间段弹出候选 ----------
async function openPicker(slot) {
  if (drag.value || pickerBusy.value) return
  activeSlot.value = slot
  pickerSlot.value = slot
  pickerError.value = ''
  manualTitle.value = ''
  candidates.value = { projects: [], tasks: [] }
  pickerLoading.value = true
  try {
    const [p, t, c] = await Promise.all([
      api.get('/projects'),
      api.get('/study/tasks'), // 后端只支持单值精确过滤，拉全量本地筛
      api.get('/study/checkins', { params: { limit: 200 } }),
    ])
    // 今天已打卡的任务不算今日待办，不该再排进计划
    const checkedTaskIds = new Set(
      c.data.filter((x) => x.checkin_date === today && x.task_id).map((x) => x.task_id),
    )
    candidates.value = {
      projects: p.data.filter(
        (x) => PICKABLE_PROJECT_STATUS.includes(x.status) && !isAlreadyScheduled('project', x),
      ),
      tasks: t.data.filter(
        (x) => x.status !== '完成' && !isAlreadyScheduled('task', x) && !checkedTaskIds.has(x.id),
      ),
    }
  } catch {
    pickerError.value = '候选加载失败，关掉重试'
  } finally {
    pickerLoading.value = false
  }
}

function closePicker() {
  if (pickerBusy.value) return
  pickerSlot.value = null
  pickerError.value = ''
}

async function pickCandidate(kind, item) {
  if (pickerBusy.value || !pickerSlot.value) return
  const slot = pickerSlot.value
  pickerBusy.value = true
  pickerError.value = ''
  try {
    const { data } = await api.post('/schedule', {
      schedule_date: today,
      slot,
      title: kind === 'project' ? item.name : item.title,
      status: '待办',
      source: 'manual',
      source_type: kind === 'project' ? 'project' : 'study_task',
      source_id: item.id,
      sort_order: bySlot.value[slot].length,
    })
    if (!data.duplicate) items.value.push(data)
    emit('changed')
    markDataChanged()
    pickerSlot.value = null
  } catch (e) {
    const detail = e.response?.data?.detail
    pickerError.value = typeof detail === 'string' ? detail : '添加失败，稍后再试'
  } finally {
    pickerBusy.value = false
  }
}

// ---------- 拖拽：pointer events，手机和电脑都能用 ----------
function onHandleDown(e, item) {
  if (e.button !== undefined && e.button !== 0) return
  drag.value = { id: item.id, title: item.title, startX: e.clientX, startY: e.clientY, active: false }
  ghostPos.value = { x: e.clientX, y: e.clientY }
  window.addEventListener('pointermove', onDragMove)
  window.addEventListener('pointerup', onDragUp, { once: true })
  window.addEventListener('pointercancel', onDragUp, { once: true })
  e.preventDefault()
}

function onDragMove(e) {
  const d = drag.value
  if (!d) return
  if (!d.active && Math.hypot(e.clientX - d.startX, e.clientY - d.startY) < 6) return
  d.active = true
  ghostPos.value = { x: e.clientX, y: e.clientY }

  const el = document.elementFromPoint(e.clientX, e.clientY)
  const slotEl = el && el.closest ? el.closest('[data-slot]') : null
  if (!slotEl) {
    dropHint.value = null
    return
  }
  const slot = slotEl.getAttribute('data-slot')
  const itemEl = el.closest ? el.closest('[data-item-id]') : null
  let beforeId = null
  if (itemEl && itemEl.getAttribute('data-item-id') !== d.id) {
    const rect = itemEl.getBoundingClientRect()
    if (e.clientY < rect.top + rect.height / 2) {
      beforeId = itemEl.getAttribute('data-item-id')
    } else {
      const next = itemEl.nextElementSibling
      beforeId = next && next.getAttribute ? next.getAttribute('data-item-id') : null
    }
  }
  dropHint.value = { slot, beforeId }
}

function onDragUp() {
  window.removeEventListener('pointermove', onDragMove)
  const d = drag.value
  const hint = dropHint.value
  drag.value = null
  dropHint.value = null
  if (!d || !d.active || !hint) return
  moveItem(d.id, hint)
}

async function moveItem(id, hint) {
  const item = items.value.find((x) => x.id === id)
  if (!item) return
  const rest = items.value.filter((x) => x.id !== id)
  const target = rest.filter((x) => x.slot === hint.slot).map((x) => ({ ...x }))
  let insertAt = target.length
  if (hint.beforeId) {
    const idx = target.findIndex((x) => x.id === hint.beforeId)
    if (idx >= 0) insertAt = idx
  }
  target.splice(insertAt, 0, { ...item, slot: hint.slot })

  const next = []
  for (const s of ['morning', 'afternoon', 'evening']) {
    const list = s === hint.slot ? target : rest.filter((x) => x.slot === s).map((x) => ({ ...x }))
    list.forEach((x, i) => {
      x.slot = s
      x.sort_order = i
      next.push(x)
    })
  }
  const backup = items.value.slice()
  items.value = next
  try {
    await api.post('/schedule/reorder', {
      date: today,
      items: next.map((x) => ({ id: x.id, slot: x.slot, sort_order: x.sort_order })),
    })
    markDataChanged()
  } catch (e) {
    items.value = backup
    error.value = '拖动没保存成功，已回到原位'
  }
}

// ---------- AI 一键排期 ----------
async function aiPlan() {
  aiBusy.value = true
  aiError.value = ''
  aiApplied.value = ''
  aiReply.value = ''
  aiDrafts.value = []
  try {
    const { data } = await api.post('/ai/chat', {
      message: '帮我排今天的计划',
      mode: 'schedule',
      history: [],
    }, { timeout: 60000 })
    aiReply.value = data.reply || ''
    aiDrafts.value = (data.drafts || [])
      .filter((d) => d.kind === 'schedule_item')
      .map((d, i) => ({ ...d, id: d.id || `a${i + 1}`, checked: d.confidence !== 'low' }))
  } catch (e) {
    const detail = e.response?.data?.detail
    aiError.value = typeof detail === 'string' ? detail : (detail?.message || 'AI 排期失败，稍后再试')
  } finally {
    aiBusy.value = false
  }
}

async function applyAi() {
  const picked = checkedAi.value
  if (!picked.length) return
  try {
    const { data } = await api.post('/ai/apply', {
      items: picked.map((d) => ({ kind: d.kind, payload: d.payload })),
    })
    aiDrafts.value = aiDrafts.value.filter((d) => !d.checked)
    aiApplied.value = `已加入 ${data.count} 条排期${data.skipped ? `，跳过 ${data.skipped} 条重复` : ''}`
    await load()
    emit('changed')
    markDataChanged()
  } catch (e) {
    const detail = e.response?.data?.detail
    aiError.value = typeof detail === 'string' ? detail : (detail?.message || '写入失败，稍后再试')
  }
}

onMounted(load)
</script>

<template>
  <div class="widget schedule-widget">
    <div class="sched-head">
      <div class="w-label">
        <span class="w-icon orange">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="17" rx="2"/><path d="M16 2v4M8 2v4M3 9h18"/></svg>
        </span>
        今日排期
        <span class="sched-count">{{ doneCount }}/{{ items.length }} 完成</span>
      </div>
      <div class="sched-actions">
        <button class="sched-btn ai-btn" :disabled="aiBusy" @click="aiPlan">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/></svg>
          {{ aiBusy ? '排期中...' : 'AI 排期' }}
        </button>
      </div>
    </div>

    <div v-if="error" class="sched-error">{{ error }}</div>

    <div v-if="loading" class="sched-loading">加载中...</div>
    <template v-else>
      <div
        v-for="s in slots"
        :key="s.key"
        class="slot-block"
        :data-slot="s.key"
        role="button"
        tabindex="0"
        @click="openPicker(s.key)"
        @keydown.enter.prevent="openPicker(s.key)"
        @keydown.space.prevent="openPicker(s.key)"
      >
        <div class="slot-label" :class="{ selected: activeSlot === s.key }">
          <span class="slot-icon" v-html="`<svg viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>${s.icon}</svg>`"></span>
          {{ s.label }}
        </div>
        <div class="slot-items">
          <div v-if="bySlot[s.key].length === 0" class="slot-empty">还没有安排</div>
          <div
            v-for="item in bySlot[s.key]"
            :key="item.id"
            class="sched-item"
            :class="{ done: item.status === '完成', dragging: drag && drag.id === item.id && drag.active, 'drop-before': dropHint && dropHint.slot === s.key && dropHint.beforeId === item.id }"
            :data-item-id="item.id"
            @click.stop
          >
            <button class="check" :class="{ checked: item.status === '完成' }" @click.stop="toggleDone(item)" :title="item.source_type === 'study_task' ? '今日已完成打卡（取消则撤销打卡）' : '标记完成'">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5L20 7"/></svg>
            </button>
            <span class="item-title">{{ item.title }}</span>
            <span v-if="item.source === 'ai'" class="ai-tag">AI</span>
            <button class="item-del" @click.stop="removeItem(item.id)" title="删除">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18"/></svg>
            </button>
            <button class="drag-handle" @pointerdown.stop="onHandleDown($event, item)" @click.stop title="拖动调整">
              <svg viewBox="0 0 24 24" fill="currentColor"><circle cx="9" cy="6" r="1.5"/><circle cx="15" cy="6" r="1.5"/><circle cx="9" cy="12" r="1.5"/><circle cx="15" cy="12" r="1.5"/><circle cx="9" cy="18" r="1.5"/><circle cx="15" cy="18" r="1.5"/></svg>
            </button>
          </div>
          <button class="slot-add-row" :disabled="Boolean(drag && drag.active)" @click.stop="openPicker(s.key)">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>
            添加
          </button>
        </div>
      </div>

      <!-- AI 草稿 -->
      <div v-if="aiReply" class="ai-reply">{{ aiReply }}</div>
      <div v-if="aiDrafts.length" class="ai-draft-area">
        <div class="draft-head">
          <span class="draft-title">AI 建议 · {{ aiDrafts.length }} 条</span>
          <span class="draft-tools">
            <button @click="aiDrafts.forEach(d => d.checked = true)">全选</button>
            <button @click="aiDrafts.forEach(d => d.checked = false)">清空</button>
          </span>
        </div>
        <div v-for="d in aiDrafts" :key="d.id" class="ai-draft-item" :class="{ unchecked: !d.checked }">
          <label class="draft-check">
            <input type="checkbox" v-model="d.checked" />
            <span class="checkbox-box"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5L20 7"/></svg></span>
          </label>
          <div class="draft-body">
            <input class="draft-title-input" v-model="d.payload.title" placeholder="任务标题" />
            <div class="draft-meta">
              <select v-model="d.payload.slot" class="draft-slot">
                <option v-for="s in slots" :key="s.key" :value="s.key">{{ s.label }}</option>
              </select>
              <span v-if="d.reason" class="draft-reason">{{ d.reason }}</span>
            </div>
          </div>
        </div>
        <button class="btn btn-primary draft-apply" :disabled="!checkedAi.length" @click="applyAi">采纳 {{ checkedAi.length }} 条到排期</button>
      </div>
      <div v-if="aiError" class="sched-error">{{ aiError }}</div>
      <div v-if="aiApplied" class="ai-applied">{{ aiApplied }}</div>
    </template>

    <!-- 拖拽跟随提示 -->
    <div v-if="drag && drag.active" class="drag-ghost" :style="{ left: ghostPos.x + 14 + 'px', top: ghostPos.y + 14 + 'px' }">{{ drag.title }}</div>

    <!-- 手动排期：从项目/学习任务里挑 -->
    <Teleport to="body">
      <transition name="modal">
        <div v-if="pickerSlot" class="picker-mask" @click.self="closePicker">
        <div class="picker-sheet dialog" role="dialog" aria-modal="true" :aria-label="`加入${pickerSlotLabel}`">
          <div class="picker-head">
            <div>
              <div class="picker-title">加入{{ pickerSlotLabel }}</div>
              <div class="picker-sub">从项目 / 学习任务中选一个</div>
            </div>
            <button class="picker-close" @click="closePicker" aria-label="关闭">×</button>
          </div>
          <div class="picker-body">
            <div v-if="pickerLoading" class="picker-loading">加载中...</div>
            <template v-else>
              <div v-if="pickerError" class="picker-error">{{ pickerError }}</div>
              <div class="picker-group">
                <div class="picker-group-title">项目 <span>{{ candidates.projects.length }}</span></div>
                <button
                  v-for="p in candidates.projects"
                  :key="p.id"
                  class="picker-item"
                  :disabled="pickerBusy"
                  @click="pickCandidate('project', p)"
                >
                  <span class="picker-dot project"></span>
                  <span class="picker-item-name">{{ p.name }}</span>
                  <span class="picker-badge">项目</span>
                </button>
                <div v-if="!candidates.projects.length" class="picker-empty">没有可排的项目（今天已排完或不满足条件）</div>
              </div>
              <div class="picker-group">
                <div class="picker-group-title">学习任务 <span>{{ candidates.tasks.length }}</span></div>
                <button
                  v-for="t in candidates.tasks"
                  :key="t.id"
                  class="picker-item"
                  :disabled="pickerBusy"
                  @click="pickCandidate('task', t)"
                >
                  <span class="picker-dot task"></span>
                  <span class="picker-item-name">{{ t.title }}</span>
                  <span class="picker-badge">学习</span>
                </button>
                <div v-if="!candidates.tasks.length" class="picker-empty">没有可排的学习任务（已完成、今天已排或今天已打卡）</div>
              </div>
            </template>
          </div>
          <div class="picker-foot">
            <div class="picker-manual">
              <input
                v-model="manualTitle"
                class="picker-manual-input"
                placeholder="或者直接输入临时任务"
                :disabled="pickerBusy"
                @keydown.enter.prevent="addTask"
              />
              <button class="picker-manual-go" :disabled="!manualTitle.trim() || pickerBusy || addingBusy" @click="addTask">
                {{ addingBusy ? '...' : '加入' }}
              </button>
            </div>
            <button class="picker-cancel" @click="closePicker">取消</button>
          </div>
        </div>
        </div>
      </transition>
    </Teleport>
  </div>
</template>

<style scoped>
.schedule-widget {
  grid-column: span 4;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 18px;
  box-shadow: var(--shadow-xs);
  min-width: 0;
  margin-bottom: 14px;
}
.w-label {
  display: flex; align-items: center; gap: 8px;
  font-size: 13px; font-weight: 600; color: var(--text-soft);
  margin-bottom: 0;
}
.w-icon {
  width: 25px; height: 25px; border-radius: var(--radius-xs);
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
  background: var(--surface-2); color: var(--text-soft);
}
.w-icon svg { width: 15px; height: 15px; }

.sched-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; gap: 10px; }
.sched-count { font-size: 11px; font-weight: 500; color: var(--text-soft); margin-left: 4px; }
.sched-actions { display: flex; gap: 8px; }
.sched-btn {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 6px 11px; border-radius: var(--radius-pill);
  background: var(--btn-bg); color: var(--text);
  border: 1px solid var(--border);
  box-shadow: var(--btn-shadow);
  font-size: 12px; font-weight: 600;
  transition: transform var(--dur-2) var(--ease), box-shadow var(--dur-2) var(--ease);
}
.sched-btn svg { width: 14px; height: 14px; }
.sched-btn:hover { transform: translateY(-1px); box-shadow: var(--btn-shadow-hover); }
.sched-btn:active { transform: translateY(1px); box-shadow: var(--btn-shadow-active); }
.sched-btn:disabled { opacity: 0.5; transform: none; box-shadow: var(--shadow-xs); }
.ai-btn { background: var(--btn-primary-bg); color: var(--on-primary); border-color: var(--btn-primary-border); box-shadow: var(--btn-primary-shadow); }
.ai-btn:hover { box-shadow: var(--btn-primary-shadow-hover); }
.ai-btn:active { box-shadow: var(--btn-primary-shadow-active); }

.sched-error { font-size: 12px; color: var(--danger); margin-bottom: 10px; }
.sched-loading { font-size: 13px; color: var(--text-soft); padding: 12px 0; text-align: center; }

.slot-block { margin-bottom: 12px; }
.slot-block:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.slot-label {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 12px; font-weight: 600; color: var(--text-soft);
  margin-bottom: 7px;
  padding: 3px 9px 3px 6px;
  border-radius: var(--radius-xs);
  border: 1px solid transparent;
  transition: background var(--dur-2) var(--ease), box-shadow var(--dur-2) var(--ease), color var(--dur-2) ease, border-color var(--dur-2) ease;
}
.slot-label.selected {
  background: var(--btn-bg);
  color: var(--text);
  border-color: var(--border);
  box-shadow: var(--btn-shadow);
}
.slot-icon { width: 14px; height: 14px; display: inline-flex; }
.slot-icon :deep(svg) { width: 14px; height: 14px; }
.slot-items {
  min-height: 38px;
  border: 1px solid var(--separator); border-radius: var(--radius-sm);
  padding: 5px; display: flex; flex-direction: column; gap: 5px;
  background: var(--surface-2);
}
.slot-empty { font-size: 12px; color: var(--text-soft); padding: 7px 8px 2px; text-align: center; }
.slot-add-row {
  width: 100%; min-height: 30px;
  display: flex; align-items: center; justify-content: center; gap: 5px;
  border: 1px dashed var(--separator); border-radius: var(--radius-xs);
  background: transparent; color: var(--primary);
  font-size: 12px; font-weight: 600;
  transition: background 0.14s;
}
.slot-add-row svg { width: 13px; height: 13px; }
.slot-add-row:hover { background: var(--primary-soft); }
.slot-add-row:active { background: var(--primary-soft); opacity: 0.75; }
.slot-add-row:disabled { opacity: 0.4; }
.sched-item {
  display: flex; align-items: center; gap: 9px;
  padding: 8px 9px; border-radius: var(--radius-xs); background: var(--surface);
  box-shadow: var(--shadow-sm);
  transition: opacity 0.12s, box-shadow 0.12s;
}
.sched-item.dragging { opacity: 0.4; }
.sched-item.drop-before { box-shadow: 0 -3px 0 var(--primary), var(--shadow-sm); }
.sched-item.done .item-title { text-decoration: line-through; color: var(--text-soft); }
.check {
  flex-shrink: 0; width: 19px; height: 19px; border-radius: 6px;
  border: 1.5px solid var(--check-border); color: var(--on-primary);
  display: flex; align-items: center; justify-content: center;
  transition: background var(--dur-1) ease, border-color var(--dur-1) ease, transform var(--dur-1) var(--ease);
}
.check.checked { background: var(--success); border-color: var(--success); }
.check:active { transform: scale(0.86); }
.check svg { width: 12px; height: 12px; opacity: 0; }
.check.checked svg { opacity: 1; animation: check-pop var(--dur-3) var(--ease-out); }
.item-title { flex: 1; min-width: 0; font-size: 13px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ai-tag { flex-shrink: 0; font-size: 10px; font-weight: 600; color: var(--primary); background: var(--primary-soft); padding: 1px 6px; border-radius: var(--radius-xs); }
.item-del, .drag-handle {
  flex-shrink: 0; width: 20px; height: 20px;
  display: flex; align-items: center; justify-content: center; color: var(--text-soft);
}
.item-del svg { width: 13px; height: 13px; }
.drag-handle { cursor: grab; touch-action: none; color: var(--text-faint); }
.drag-handle svg { width: 15px; height: 15px; }

.ai-reply { font-size: 12px; color: var(--text-soft); line-height: 1.5; margin: 4px 2px 10px; }
.ai-draft-area { border-top: 0.5px solid var(--separator); padding-top: 12px; margin-top: 6px; }
.draft-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 9px; }
.draft-title { font-size: 13px; font-weight: 600; color: var(--text); }
.draft-tools { display: flex; gap: 12px; }
.draft-tools button { font-size: 12px; color: var(--primary); }
.ai-draft-item { display: flex; gap: 9px; align-items: flex-start; padding: 9px; border-radius: var(--radius-sm); background: var(--surface-2); margin-bottom: 7px; }
.ai-draft-item.unchecked { opacity: 0.5; }
.draft-check { flex-shrink: 0; padding-top: 2px; cursor: pointer; }
.draft-check input { position: absolute; opacity: 0; width: 0; height: 0; }
.checkbox-box { display: flex; align-items: center; justify-content: center; width: 19px; height: 19px; border-radius: 6px; border: 1.5px solid var(--check-border); color: var(--on-primary); }
.checkbox-box svg { width: 12px; height: 12px; opacity: 0; }
.draft-check input:checked + .checkbox-box { background: var(--primary); border-color: var(--primary); }
.draft-check input:checked + .checkbox-box svg { opacity: 1; }
.draft-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 5px; }
.draft-title-input { width: 100%; border: none; border-bottom: 0.5px solid var(--separator); background: transparent; font-size: 13px; font-weight: 500; color: var(--text); padding: 2px 0; outline: none; }
.draft-title-input:focus { border-bottom-color: var(--primary); }
.draft-meta { display: flex; align-items: center; gap: 8px; }
.draft-slot { border: 1px solid var(--separator); border-radius: var(--radius-input); padding: 3px 6px; font-size: 11px; background: var(--surface); color: var(--text-soft); }
.draft-reason { font-size: 11px; color: var(--text-soft); line-height: 1.4; }
.draft-apply { width: 100%; margin-top: 4px; }
.ai-applied { font-size: 12px; color: var(--success); text-align: center; margin-top: 8px; }

.drag-ghost {
  position: fixed; z-index: 9999; pointer-events: none;
  background: var(--primary); color: var(--on-primary);
  font-size: 12px; font-weight: 600;
  padding: 8px 12px; border-radius: var(--radius-sm);
  box-shadow: var(--shadow-lg);
  transform: rotate(-2deg) scale(1.03);
  max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}

/* 手动排期弹窗 */
.picker-mask {
  position: fixed; inset: 0; z-index: 1000;
  background: var(--mask);
  -webkit-backdrop-filter: blur(2px);
  backdrop-filter: blur(2px);
  display: flex; align-items: center; justify-content: center;
}
.picker-sheet {
  width: min(420px, calc(100vw - 32px));
  max-height: 80vh;
  background: var(--surface);
  border-radius: var(--radius-lg);
  border: 1px solid var(--border);
  display: flex; flex-direction: column;
  box-shadow: var(--shadow-lg);
  overflow: hidden;
}
.picker-head {
  display: flex; align-items: flex-start; justify-content: space-between;
  padding: 18px 18px 12px;
  border-bottom: 0.5px solid var(--separator);
}
.picker-title { font-size: 17px; font-weight: 600; color: var(--text); }
.picker-sub { font-size: 12px; color: var(--text-soft); margin-top: 3px; }
.picker-close {
  flex-shrink: 0; width: 30px; height: 30px; border-radius: 50%;
  background: var(--btn-bg); color: var(--text-soft);
  border: 1px solid var(--border); box-shadow: var(--btn-shadow);
  font-size: 20px; line-height: 1;
  transition: transform var(--dur-2) var(--ease), box-shadow var(--dur-2) var(--ease);
}
.picker-close:hover { transform: translateY(-1px); box-shadow: var(--btn-shadow-hover); }
.picker-close:active { transform: translateY(1px); box-shadow: var(--btn-shadow-active); }
.picker-body { overflow-y: auto; -webkit-overflow-scrolling: touch; padding: 6px 18px 12px; }
.picker-loading { font-size: 13px; color: var(--text-soft); text-align: center; padding: 28px 0; }
.picker-error { font-size: 12px; color: var(--danger); padding: 8px 0; }
.picker-group { margin-top: 12px; }
.picker-group-title {
  display: flex; align-items: center; gap: 7px;
  font-size: 12px; font-weight: 600; color: var(--text-soft);
  margin-bottom: 7px;
}
.picker-group-title span {
  font-size: 11px; font-weight: 600; color: var(--primary);
  background: var(--primary-soft); padding: 1px 7px; border-radius: var(--radius-xs);
}
.picker-item {
  width: 100%; min-height: 44px;
  display: flex; align-items: center; gap: 10px;
  padding: 10px 12px; margin-bottom: 6px;
  border-radius: var(--radius-sm); background: var(--surface-2);
  text-align: left;
}
.picker-item:disabled { opacity: 0.5; }
.picker-item:active { background: var(--primary-soft); }
.picker-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; background: var(--text-faint); }
.picker-item-name { flex: 1; min-width: 0; font-size: 13px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.picker-badge { flex-shrink: 0; font-size: 10px; color: var(--text-soft); }
.picker-empty { font-size: 12px; color: var(--text-soft); padding: 8px 2px; }
.picker-foot { padding: 12px 18px calc(16px + env(safe-area-inset-bottom)); border-top: 0.5px solid var(--separator); display: flex; flex-direction: column; gap: 9px; }
.picker-manual { display: flex; gap: 7px; }
.picker-manual-input {
  flex: 1; min-width: 0;
  border: 1px solid var(--separator); border-radius: var(--radius-input);
  padding: 9px 11px; font-size: 13px; background: var(--surface-2); outline: none;
}
.picker-manual-input:focus { border-color: var(--primary); background: var(--surface); }
.picker-manual-go {
  flex-shrink: 0; padding: 0 15px; border-radius: var(--radius-xs);
  background: var(--btn-primary-bg); color: var(--on-primary);
  border: 1px solid var(--btn-primary-border);
  box-shadow: var(--btn-primary-shadow);
  font-size: 13px; font-weight: 600;
  transition: transform var(--dur-2) var(--ease), box-shadow var(--dur-2) var(--ease);
}
.picker-manual-go:hover { transform: translateY(-1px); box-shadow: var(--btn-primary-shadow-hover); }
.picker-manual-go:active { transform: translateY(1px); box-shadow: var(--btn-primary-shadow-active); }
.picker-manual-go:disabled { opacity: 0.45; transform: none; box-shadow: var(--shadow-xs); }
.picker-cancel {
  width: 100%; min-height: 40px; border-radius: var(--radius-sm);
  background: var(--btn-bg); color: var(--text);
  border: 1px solid var(--border);
  box-shadow: var(--btn-shadow);
  font-size: 13px; font-weight: 600;
  transition: transform var(--dur-2) var(--ease), box-shadow var(--dur-2) var(--ease);
}
.picker-cancel:hover { transform: translateY(-1px); box-shadow: var(--btn-shadow-hover); }
.picker-cancel:active { transform: translateY(1px); box-shadow: var(--btn-shadow-active); }

@media (max-width: 640px) {
  .schedule-widget { grid-column: span 2; padding: 15px; border-radius: var(--radius); }
  .sched-head { flex-wrap: wrap; }
  .picker-mask { align-items: flex-end; }
  .picker-sheet {
    width: 100%; max-height: 78vh;
    border-radius: var(--radius) var(--radius) 0 0;
  }
}
</style>
