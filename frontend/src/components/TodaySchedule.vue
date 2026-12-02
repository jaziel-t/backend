<script setup>
import { ref, computed, onMounted } from 'vue'
import api from '../api'

const emit = defineEmits(['changed'])

const slots = [
  { key: 'morning', label: '上午', icon: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>' },
  { key: 'afternoon', label: '下午', icon: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>' },
  { key: 'evening', label: '晚上', icon: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>' },
]

const today = new Date().toISOString().slice(0, 10)
const items = ref([])
const loading = ref(true)
const error = ref('')

// 添加临时任务
const adding = ref(false)
const newTitle = ref('')
const newSlot = ref('morning')
const addingBusy = ref(false)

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
  const next = item.status === '完成' ? '待办' : '完成'
  try {
    const { data } = await api.put(`/schedule/${item.id}`, { status: next })
    Object.assign(item, data)
    emit('changed')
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
  } catch (e) {
    items.value = backup
    error.value = '删除失败，已恢复'
  }
}

async function addTask() {
  const title = newTitle.value.trim()
  if (!title || addingBusy.value) return
  addingBusy.value = true
  try {
    const { data } = await api.post('/schedule', {
      schedule_date: today,
      slot: newSlot.value,
      title,
      status: '待办',
      source: 'manual',
      sort_order: bySlot.value[newSlot.value].length,
    })
    items.value.push(data)
    newTitle.value = ''
    adding.value = false
    emit('changed')
  } catch (e) {
    error.value = '添加失败，稍后再试'
  } finally {
    addingBusy.value = false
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
    aiApplied.value = `已加入 ${data.count} 条排期`
    await load()
    emit('changed')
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
        <button class="sched-btn" @click="adding = !adding" title="加临时任务">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>
        </button>
      </div>
    </div>

    <div v-if="error" class="sched-error">{{ error }}</div>

    <div v-if="adding" class="add-row">
      <input v-model="newTitle" class="add-input" placeholder="临时任务，比如：整理面试材料" @keydown.enter="addTask" />
      <select v-model="newSlot" class="add-slot">
        <option v-for="s in slots" :key="s.key" :value="s.key">{{ s.label }}</option>
      </select>
      <button class="add-go" :disabled="!newTitle.trim() || addingBusy" @click="addTask">加</button>
    </div>

    <div v-if="loading" class="sched-loading">加载中...</div>
    <template v-else>
      <div v-for="s in slots" :key="s.key" class="slot-block" :data-slot="s.key">
        <div class="slot-label">
          <span class="slot-icon" v-html="`<svg viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>${s.icon}</svg>`"></span>
          {{ s.label }}
        </div>
        <div class="slot-items">
          <div v-if="bySlot[s.key].length === 0" class="slot-empty">拖任务到这里，或点右上角加</div>
          <div
            v-for="item in bySlot[s.key]"
            :key="item.id"
            class="sched-item"
            :class="{ done: item.status === '完成', dragging: drag && drag.id === item.id && drag.active, 'drop-before': dropHint && dropHint.slot === s.key && dropHint.beforeId === item.id }"
            :data-item-id="item.id"
          >
            <button class="check" :class="{ checked: item.status === '完成' }" @click="toggleDone(item)" title="标记完成">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5L20 7"/></svg>
            </button>
            <span class="item-title">{{ item.title }}</span>
            <span v-if="item.source === 'ai'" class="ai-tag">AI</span>
            <button class="item-del" @click="removeItem(item.id)" title="删除">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18"/></svg>
            </button>
            <button class="drag-handle" @pointerdown="onHandleDown($event, item)" title="拖动调整">
              <svg viewBox="0 0 24 24" fill="currentColor"><circle cx="9" cy="6" r="1.5"/><circle cx="15" cy="6" r="1.5"/><circle cx="9" cy="12" r="1.5"/><circle cx="15" cy="12" r="1.5"/><circle cx="9" cy="18" r="1.5"/><circle cx="15" cy="18" r="1.5"/></svg>
            </button>
          </div>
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
  </div>
</template>

<style scoped>
.schedule-widget {
  grid-column: span 4;
  background: var(--surface);
  border-radius: 20px;
  padding: 18px;
  box-shadow: var(--shadow);
  min-width: 0;
  margin-bottom: 14px;
}
.w-label {
  display: flex; align-items: center; gap: 8px;
  font-size: 13px; font-weight: 600; color: var(--text-soft);
  margin-bottom: 0;
}
.w-icon {
  width: 25px; height: 25px; border-radius: 7px;
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.w-icon svg { width: 15px; height: 15px; }
.w-icon.orange { background: var(--warning-soft); color: var(--warning); }

.sched-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; gap: 10px; }
.sched-count { font-size: 11px; font-weight: 500; color: var(--text-soft); margin-left: 4px; }
.sched-actions { display: flex; gap: 8px; }
.sched-btn {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 6px 11px; border-radius: 9px;
  background: var(--surface-2); color: var(--text);
  font-size: 12px; font-weight: 600;
  transition: opacity 0.15s;
}
.sched-btn svg { width: 14px; height: 14px; }
.sched-btn:disabled { opacity: 0.5; }
.ai-btn { background: var(--primary-soft); color: var(--primary); }

.sched-error { font-size: 12px; color: var(--danger); margin-bottom: 10px; }
.sched-loading { font-size: 13px; color: var(--text-soft); padding: 12px 0; text-align: center; }

.add-row { display: flex; gap: 7px; margin-bottom: 12px; }
.add-input {
  flex: 1; min-width: 0;
  border: 1px solid var(--separator); border-radius: 10px;
  padding: 8px 11px; font-size: 13px; background: var(--surface-2); outline: none;
}
.add-input:focus { border-color: var(--primary); background: #fff; }
.add-slot {
  border: 1px solid var(--separator); border-radius: 10px;
  padding: 8px 6px; font-size: 13px; background: var(--surface-2); outline: none;
}
.add-go {
  flex-shrink: 0; padding: 0 14px; border-radius: 10px;
  background: var(--primary); color: #fff; font-size: 13px; font-weight: 600;
}
.add-go:disabled { opacity: 0.45; }

.slot-block { margin-bottom: 12px; }
.slot-label {
  display: flex; align-items: center; gap: 6px;
  font-size: 12px; font-weight: 600; color: var(--text-soft);
  margin-bottom: 7px;
}
.slot-icon { width: 14px; height: 14px; display: inline-flex; }
.slot-icon :deep(svg) { width: 14px; height: 14px; }
.slot-items {
  min-height: 38px;
  border: 1px solid var(--separator); border-radius: 12px;
  padding: 5px; display: flex; flex-direction: column; gap: 5px;
  background: var(--surface-2);
}
.slot-empty { font-size: 12px; color: var(--text-soft); padding: 9px 8px; text-align: center; }
.sched-item {
  display: flex; align-items: center; gap: 9px;
  padding: 8px 9px; border-radius: 9px; background: var(--surface);
  box-shadow: var(--shadow-sm);
  transition: opacity 0.12s, box-shadow 0.12s;
}
.sched-item.dragging { opacity: 0.4; }
.sched-item.drop-before { box-shadow: 0 -3px 0 var(--primary), var(--shadow-sm); }
.sched-item.done .item-title { text-decoration: line-through; color: var(--text-soft); }
.check {
  flex-shrink: 0; width: 19px; height: 19px; border-radius: 6px;
  border: 1.5px solid #c7c7cc; color: #fff;
  display: flex; align-items: center; justify-content: center;
}
.check.checked { background: var(--success); border-color: var(--success); }
.check svg { width: 12px; height: 12px; opacity: 0; }
.check.checked svg { opacity: 1; }
.item-title { flex: 1; min-width: 0; font-size: 13px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ai-tag { flex-shrink: 0; font-size: 10px; font-weight: 700; color: var(--primary); background: var(--primary-soft); padding: 1px 6px; border-radius: 8px; }
.item-del, .drag-handle {
  flex-shrink: 0; width: 20px; height: 20px;
  display: flex; align-items: center; justify-content: center; color: var(--text-soft);
}
.item-del svg { width: 13px; height: 13px; }
.drag-handle { cursor: grab; touch-action: none; color: #c7c7cc; }
.drag-handle svg { width: 15px; height: 15px; }

.ai-reply { font-size: 12px; color: var(--text-soft); line-height: 1.5; margin: 4px 2px 10px; }
.ai-draft-area { border-top: 0.5px solid var(--separator); padding-top: 12px; margin-top: 6px; }
.draft-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 9px; }
.draft-title { font-size: 13px; font-weight: 600; color: var(--text); }
.draft-tools { display: flex; gap: 12px; }
.draft-tools button { font-size: 12px; color: var(--primary); }
.ai-draft-item { display: flex; gap: 9px; align-items: flex-start; padding: 9px; border-radius: 11px; background: var(--surface-2); margin-bottom: 7px; }
.ai-draft-item.unchecked { opacity: 0.5; }
.draft-check { flex-shrink: 0; padding-top: 2px; cursor: pointer; }
.draft-check input { position: absolute; opacity: 0; width: 0; height: 0; }
.checkbox-box { display: flex; align-items: center; justify-content: center; width: 19px; height: 19px; border-radius: 6px; border: 1.5px solid #c7c7cc; color: #fff; }
.checkbox-box svg { width: 12px; height: 12px; opacity: 0; }
.draft-check input:checked + .checkbox-box { background: var(--primary); border-color: var(--primary); }
.draft-check input:checked + .checkbox-box svg { opacity: 1; }
.draft-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 5px; }
.draft-title-input { width: 100%; border: none; border-bottom: 0.5px solid var(--separator); background: transparent; font-size: 13px; font-weight: 500; color: var(--text); padding: 2px 0; outline: none; }
.draft-title-input:focus { border-bottom-color: var(--primary); }
.draft-meta { display: flex; align-items: center; gap: 8px; }
.draft-slot { border: 1px solid var(--separator); border-radius: 7px; padding: 3px 6px; font-size: 11px; background: var(--surface); color: var(--text-soft); }
.draft-reason { font-size: 11px; color: var(--text-soft); line-height: 1.4; }
.draft-apply { width: 100%; margin-top: 4px; }
.ai-applied { font-size: 12px; color: var(--success); text-align: center; margin-top: 8px; }

.drag-ghost {
  position: fixed; z-index: 9999; pointer-events: none;
  background: var(--primary); color: #fff;
  font-size: 12px; font-weight: 500;
  padding: 6px 10px; border-radius: 8px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2);
  max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}

@media (max-width: 640px) {
  .schedule-widget { grid-column: span 2; padding: 15px; border-radius: 18px; }
  .sched-head { flex-wrap: wrap; }
}
</style>
