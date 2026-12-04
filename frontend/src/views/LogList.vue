<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import api from '../api'

const route = useRoute()

function localDateKey(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
function localTimeKey(d) {
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

const selectedDate = ref(localDateKey(new Date()))
const keyword = ref('')
const logs = ref([])
const loading = ref(true)
const loadError = ref('')
const saving = ref(false)
const editingId = ref(null)
const syncing = ref(false)
const syncMsg = ref('')
const syncFailed = ref(false)

const form = ref({ title: '', description: '', log_date: localDateKey(new Date()), log_time: localTimeKey(new Date()) })
const showForm = ref(false)
const isToday = computed(() => selectedDate.value === localDateKey(new Date()))
const isSearching = computed(() => keyword.value.trim().length > 0)
let searchTimer = null

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    const params = isSearching.value
      ? { search: keyword.value.trim() }
      : { log_date: selectedDate.value }
    const { data } = await api.get('/logs', { params })
    logs.value = data
  } catch {
    loadError.value = '加载失败，稍后再试'
  } finally {
    loading.value = false
  }
}

function clearKeyword() {
  keyword.value = ''
  if (searchTimer) clearTimeout(searchTimer)
  load()
}

// 输入关键词后防抖搜索，清空时立即恢复按日期查看
watch(keyword, () => {
  if (searchTimer) clearTimeout(searchTimer)
  if (!keyword.value.trim()) {
    load()
    return
  }
  searchTimer = setTimeout(load, 300)
})

function openForm(item = null) {
  editingId.value = item?.id || null
  form.value = item
    ? {
        title: item.title,
        description: item.description || '',
        log_date: item.log_date,
        log_time: localTimeKey(new Date(item.logged_at)),
      }
    : {
        title: '',
        description: '',
        log_date: selectedDate.value,
        log_time: localTimeKey(new Date()),
      }
  showForm.value = true
}

function fmtTime(value) {
  return localTimeKey(new Date(value))
}

async function save() {
  const title = form.value.title.trim()
  if (!title || saving.value) return
  saving.value = true
  loadError.value = ''
  try {
    const payload = {
      title,
      description: form.value.description.trim() || null,
      log_date: form.value.log_date,
      logged_at: new Date(`${form.value.log_date}T${form.value.log_time}:00`).toISOString(),
    }
    if (editingId.value) {
      await api.put(`/logs/${editingId.value}`, payload)
    } else {
      await api.post('/logs', payload)
    }
    selectedDate.value = form.value.log_date
    showForm.value = false
    await load()
  } catch {
    loadError.value = '保存失败，稍后再试'
  } finally {
    saving.value = false
  }
}

async function remove(item) {
  if (!confirm(`删除「${item.title}」？`)) return
  try {
    await api.delete(`/logs/${item.id}`)
    await load()
  } catch {
    loadError.value = '删除失败，稍后再试'
  }
}

async function syncNotion() {
  if (syncing.value) return
  syncing.value = true
  syncMsg.value = ''
  syncFailed.value = false
  try {
    const { data } = await api.post('/notion/sync', { log_date: selectedDate.value })
    syncMsg.value = data.message
    await load()
  } catch (e) {
    syncFailed.value = true
    syncMsg.value = e.response?.data?.detail || '同步失败，稍后再试'
  } finally {
    syncing.value = false
  }
}

function shiftDate(days) {
  const d = new Date(`${selectedDate.value}T12:00:00`)
  d.setDate(d.getDate() + days)
  selectedDate.value = localDateKey(d)
  load()
}

onMounted(() => {
  load()
  if (route.query.new === '1') openForm(null)
})
</script>

<template>
  <div class="page">
    <div class="page-header">
      <h1 class="page-title">即时记录</h1>
      <div class="header-actions">
        <button class="btn" :disabled="syncing || isSearching" :title="isSearching ? '清空搜索后再同步' : ''" @click="syncNotion">{{ syncing ? '同步中...' : '同步 Notion' }}</button>
        <button class="btn btn-primary" @click="openForm(null)">+ 记一笔</button>
      </div>
    </div>

    <div class="search-bar">
      <svg class="search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>
      <input v-model="keyword" type="search" class="search-input" placeholder="搜索所有记录的标题" aria-label="搜索记录标题" />
      <button v-if="isSearching" class="search-clear" @click="clearKeyword" aria-label="清空搜索">×</button>
    </div>

    <div v-if="!isSearching" class="date-bar">
      <button class="date-arrow" @click="shiftDate(-1)" aria-label="前一天">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m15 6-6 6 6 6"/></svg>
      </button>
      <input v-model="selectedDate" type="date" class="date-input" @change="load" />
      <button class="date-arrow" @click="shiftDate(1)" aria-label="后一天">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg>
      </button>
      <span v-if="isToday" class="date-tag">今天</span>
    </div>

    <div v-if="isSearching" class="hint">只按标题搜索，共 {{ logs.length }} 条结果。清空搜索框恢复按日期查看。</div>
    <div v-else class="hint">写复盘时，这天的记录会自动加到「完成事项」里，改完再保存。点「同步 Notion」会把当天笔记里的小标题拉成记录，重复点不会重复写入。</div>
    <div v-if="syncMsg" class="sync-msg" :class="{ failed: syncFailed }">{{ syncMsg }}</div>

    <div v-if="showForm" class="card form-card">
      <div class="field">
        <label>标题 *</label>
        <input v-model="form.title" placeholder="比如：整理了随访表合规问题" @keydown.enter.prevent="save" />
      </div>
      <div class="field">
        <label>描述</label>
        <textarea v-model="form.description" rows="3" placeholder="做了什么、结果怎么样（可不填）"></textarea>
      </div>
      <div class="form-grid">
        <div class="field">
          <label>日期</label>
          <input v-model="form.log_date" type="date" />
        </div>
        <div class="field">
          <label>时间</label>
          <input v-model="form.log_time" type="time" />
        </div>
      </div>
      <div class="form-actions">
        <button class="btn" @click="showForm = false">取消</button>
        <button class="btn btn-primary" :disabled="!form.title.trim() || saving" @click="save">{{ saving ? '保存中...' : '保存' }}</button>
      </div>
    </div>

    <div v-if="loadError" class="load-error">{{ loadError }}</div>
    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="logs.length === 0" class="empty">{{ isSearching ? '没找到标题匹配的记录' : '这天还没有记录，点「记一笔」写一条吧。' }}</div>

    <div v-for="log in logs" :key="log.id" class="card log-card">
      <div class="log-top">
        <div class="log-time">{{ isSearching ? `${log.log_date} · ${fmtTime(log.logged_at)}` : fmtTime(log.logged_at) }}</div>
        <div class="row-actions">
          <button class="btn btn-sm" @click="openForm(log)">编辑</button>
          <button class="btn btn-sm btn-danger" @click="remove(log)">删</button>
        </div>
      </div>
      <div class="log-title">{{ log.title }}</div>
      <div v-if="log.description" class="log-desc">{{ log.description }}</div>
    </div>
  </div>
</template>

<style scoped>
.header-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.header-actions .btn:disabled { opacity: 0.6; }
.sync-msg {
  font-size: 12px; line-height: 1.5; margin: -6px 0 14px;
  color: var(--success); background: var(--success-soft);
  padding: 8px 11px; border-radius: 10px;
}
.sync-msg.failed { color: var(--danger); background: var(--danger-soft); }
.date-bar {
  display: flex; align-items: center; gap: 8px;
  margin-bottom: 12px;
}
.date-arrow {
  flex-shrink: 0; width: 32px; height: 32px; border-radius: 9px;
  background: var(--surface); color: var(--text-soft);
  display: flex; align-items: center; justify-content: center;
  box-shadow: var(--shadow-sm);
}
.date-arrow svg { width: 15px; height: 15px; }
.date-input {
  flex: 1; min-width: 0;
  border: 1px solid var(--separator); border-radius: 10px;
  padding: 7px 10px; font-size: 14px; font-weight: 600;
  background: var(--surface); color: var(--text); outline: none;
}
.date-tag {
  flex-shrink: 0; font-size: 11px; font-weight: 600;
  color: var(--primary); background: var(--primary-soft);
  padding: 4px 9px; border-radius: 9px;
}
.search-bar {
  display: flex; align-items: center; gap: 8px;
  margin-bottom: 12px;
}
.search-icon { flex-shrink: 0; width: 18px; height: 18px; color: var(--text-soft); }
.search-input {
  flex: 1; min-width: 0;
  border: 1px solid var(--separator); border-radius: 10px;
  padding: 8px 11px; font-size: 14px;
  background: var(--surface); color: var(--text); outline: none;
}
.search-input:focus { border-color: var(--primary); background: var(--surface); }
.search-input::-webkit-search-cancel-button { display: none; }
.search-clear {
  flex-shrink: 0; width: 30px; height: 30px; border-radius: 50%;
  background: var(--surface-2); color: var(--text-soft);
  font-size: 19px; line-height: 1;
}
.hint {
  font-size: 12px; color: var(--text-soft); line-height: 1.5;
  margin-bottom: 16px;
}
.form-card { animation: rise 0.22s ease; margin-bottom: 18px; }
@keyframes rise { from { opacity: 0; transform: translateY(-6px); } to { opacity: 1; transform: translateY(0); } }
.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0 14px; }
.form-actions { display: flex; justify-content: flex-end; gap: 10px; }
.load-error { font-size: 12px; color: var(--danger); margin-bottom: 10px; }
.row-actions { display: flex; gap: 5px; flex-shrink: 0; }
.log-card { padding: 14px 16px; }
.log-top { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.log-time { font-size: 12px; font-weight: 700; color: var(--primary); font-variant-numeric: tabular-nums; }
.log-title { font-size: 16px; font-weight: 600; margin-top: 7px; line-height: 1.4; }
.log-desc { font-size: 13px; color: var(--text-soft); margin-top: 6px; white-space: pre-wrap; line-height: 1.6; }

@media (max-width: 560px) {
  .form-grid { grid-template-columns: 1fr; }
}
</style>
