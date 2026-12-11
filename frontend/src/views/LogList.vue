<script setup>
import { ref, computed, onMounted, watch, nextTick } from 'vue'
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
const view = ref('date') // date = 按日期查看，all = 全部记录
const logs = ref([])
const loading = ref(true)
const loadError = ref('')
const saving = ref(false)
const editingId = ref(null)
const syncing = ref(false)
const syncMsg = ref('')
const syncFailed = ref(false)

// 分类：关键词本身就是分类名，顺序即匹配优先级
const categories = ref([])
const activeCategory = ref('all')
const showCategoryManager = ref(false)
const categoryDraft = ref([])
const newCategory = ref('')
const categorySaving = ref(false)
const categoryError = ref('')

const form = ref({ title: '', description: '', category: null, log_date: localDateKey(new Date()), log_time: localTimeKey(new Date()) })
const showForm = ref(false)
const formCategoryTouched = ref(false)

// 预览详情窗：打开即编辑，关闭时按改动询问是否保存
const preview = ref(null)
const previewForm = ref({ title: '', description: '', category: null, log_date: '', log_time: '' })
const previewCategoryTouched = ref(false)
const previewOriginal = ref('') // 打开时的快照，用来判断是否有未保存改动

function previewSnapshot(f) {
  return JSON.stringify([f.title, f.description, f.category, f.log_date, f.log_time])
}
const previewDirty = computed(() => !!preview.value && previewSnapshot(previewForm.value) !== previewOriginal.value)

// 从描述纯文本里识别链接地址，显示在描述框下方供点击
function extractUrls(text) {
  if (!text) return []
  const re = /https?:\/\/[^\s<>"'，。；！？、）)]+/g
  const found = []
  let match
  while ((match = re.exec(text)) !== null) {
    const url = match[0].replace(/[.,;:!?\]}>，。；！？、）】]+$/, '')
    if (!url || found.some((item) => item.url === url)) continue
    let label = url
    try {
      label = new URL(url).hostname.replace(/^www\./, '')
    } catch (e) { /* 非法地址就显示原文 */ }
    found.push({ url, label })
  }
  return found
}
const previewLinks = computed(() => extractUrls(previewForm.value.description))

const isToday = computed(() => selectedDate.value === localDateKey(new Date()))
const isSearching = computed(() => keyword.value.trim().length > 0)
const isAll = computed(() => view.value === 'all')

// 按配置顺序匹配标题，首个命中的关键词就是分类
function autoCategory(title) {
  const value = (title || '').toLowerCase()
  for (const category of categories.value) {
    const keyword = (category.name || '').trim().toLowerCase()
    if (keyword && value.includes(keyword)) return category.name
  }
  return null
}

const categoryOptions = computed(() => [
  { key: 'all', label: '全部', count: logs.value.length },
  ...categories.value.map((c) => ({
    key: c.name,
    label: c.name,
    count: logs.value.filter((log) => log.category === c.name).length,
  })),
  { key: '未分类', label: '未分类', count: logs.value.filter((log) => !log.category).length },
])

const filteredLogs = computed(() => {
  if (activeCategory.value === 'all') return logs.value
  if (activeCategory.value === '未分类') return logs.value.filter((log) => !log.category)
  return logs.value.filter((log) => log.category === activeCategory.value)
})

// 搜索范围跟着当前选中的分类走，选「全部」才是全局查找
const searchScopeLabel = computed(() => (
  activeCategory.value === 'all' ? '全部记录' : `「${activeCategory.value}」分类`
))

// 按日期分组（后端已按日期倒序返回）
function groupByDate(items) {
  const groups = []
  for (const log of items) {
    let group = groups.find((g) => g.date === log.log_date)
    if (!group) {
      group = { date: log.log_date, items: [] }
      groups.push(group)
    }
    group.items.push(log)
  }
  return groups
}

// 统一渲染分组：全部模式按日期分组，其余模式单组
const displayGroups = computed(() => {
  const items = filteredLogs.value
  if (isAll.value) return groupByDate(items)
  if (isSearching.value) return [{ date: null, items }]
  return [{ date: selectedDate.value, items }]
})

let searchTimer = null

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    let params
    if (isSearching.value) {
      params = { search: keyword.value.trim() }
    } else if (isAll.value) {
      // 后端要求 start_date 和 end_date 同时传才按区间查，缺一个会退回按当天查，所以两端都给
      params = { start_date: '1970-01-01', end_date: '2100-12-31' }
    } else {
      params = { log_date: selectedDate.value }
    }
    const { data } = await api.get('/logs', { params })
    logs.value = data
  } catch {
    loadError.value = '加载失败，稍后再试'
  } finally {
    loading.value = false
  }
}

async function loadCategories() {
  try {
    const { data } = await api.get('/logs/categories')
    categories.value = data
  } catch {
    categories.value = []
  }
}

// ---------- 分类配置 ----------
function openCategoryManager() {
  categoryDraft.value = categories.value.map((c) => c.name)
  newCategory.value = ''
  categoryError.value = ''
  showCategoryManager.value = true
}

function addCategory() {
  const name = newCategory.value.trim()
  if (!name) return
  if (categoryDraft.value.includes(name)) {
    categoryError.value = `「${name}」已经配过了`
    return
  }
  categoryDraft.value.push(name)
  newCategory.value = ''
  categoryError.value = ''
}

function moveCategory(index, delta) {
  const target = index + delta
  if (target < 0 || target >= categoryDraft.value.length) return
  const list = [...categoryDraft.value]
  const tmp = list[index]
  list[index] = list[target]
  list[target] = tmp
  categoryDraft.value = list
}

function removeCategory(index) {
  categoryDraft.value = categoryDraft.value.filter((_, i) => i !== index)
}

async function saveCategories() {
  if (categorySaving.value) return
  const names = categoryDraft.value.map((n) => n.trim()).filter(Boolean)
  if (new Set(names).size !== names.length) {
    categoryError.value = '关键词不能重复'
    return
  }
  categorySaving.value = true
  categoryError.value = ''
  try {
    const { data } = await api.put('/logs/categories', {
      categories: names.map((name, index) => ({ name, sort_order: index })),
    })
    categories.value = data
    showCategoryManager.value = false
    activeCategory.value = 'all'
    await load()
  } catch (e) {
    categoryError.value = e.response?.data?.detail || '保存失败，稍后再试'
  } finally {
    categorySaving.value = false
  }
}

function switchView(v) {
  if (view.value === v) return
  view.value = v
  keyword.value = ''
  activeCategory.value = 'all'
  if (searchTimer) clearTimeout(searchTimer)
  load()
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

// 标题变化时，没手动改过分类就跟着重新匹配
watch(() => form.value.title, (title) => {
  if (!formCategoryTouched.value) form.value.category = autoCategory(title)
})
watch(() => previewForm.value.title, (title) => {
  if (!previewCategoryTouched.value) previewForm.value.category = autoCategory(title)
})

function openForm(item = null) {
  editingId.value = item?.id || null
  formCategoryTouched.value = false
  form.value = item
    ? {
        title: item.title,
        description: item.description || '',
        category: item.category || null,
        log_date: item.log_date,
        log_time: localTimeKey(new Date(item.logged_at)),
      }
    : {
        title: '',
        description: '',
        category: null,
        log_date: selectedDate.value,
        log_time: localTimeKey(new Date()),
      }
  showForm.value = true
}

function resetFormCategory() {
  formCategoryTouched.value = false
  form.value.category = autoCategory(form.value.title)
}

function fmtTime(value) {
  return localTimeKey(new Date(value))
}

function payloadFrom(f) {
  return {
    title: f.title.trim(),
    description: f.description.trim() || null,
    category: f.category || null,
    log_date: f.log_date,
    logged_at: new Date(`${f.log_date}T${f.log_time}:00`).toISOString(),
  }
}

async function save() {
  if (!form.value.title.trim() || saving.value) return
  saving.value = true
  loadError.value = ''
  try {
    const payload = payloadFrom(form.value)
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

// ---------- 预览详情窗（打开即编辑） ----------
function openPreview(log) {
  preview.value = log
  previewCategoryTouched.value = false
  previewForm.value = {
    title: log.title,
    description: log.description || '',
    category: log.category || null,
    log_date: log.log_date,
    log_time: fmtTime(log.logged_at),
  }
  // 等标题的自动分类 watch 跑完，再记快照，避免一打开就算成「有改动」
  nextTick(() => {
    previewOriginal.value = previewSnapshot(previewForm.value)
  })
}

function resetPreviewCategory() {
  previewCategoryTouched.value = false
  previewForm.value.category = autoCategory(previewForm.value.title)
}

// 关闭时若有未保存改动，询问：确定=保存并关闭，取消=放弃改动直接关闭
function closePreview() {
  if (saving.value) return
  // 没改动任何字段就直接关，不发保存请求：很多时候只是点开看看
  if (!previewDirty.value) {
    preview.value = null
    return
  }
  if (!confirm('有未保存的修改，确定要保存吗？\n\n点「确定」保存并关闭，点「取消」放弃修改并关闭。')) {
    preview.value = null
    return
  }
  savePreview()
}

async function savePreview() {
  if (!previewForm.value.title.trim() || saving.value) return
  saving.value = true
  loadError.value = ''
  try {
    await api.put(`/logs/${preview.value.id}`, payloadFrom(previewForm.value))
    preview.value = null
    await load()
  } catch {
    loadError.value = '保存失败，稍后再试'
  } finally {
    saving.value = false
  }
}

async function removePreview() {
  if (!preview.value || !confirm(`删除「${preview.value.title}」？`)) return
  try {
    await api.delete(`/logs/${preview.value.id}`)
    preview.value = null
    await load()
  } catch {
    loadError.value = '删除失败，稍后再试'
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

onMounted(async () => {
  await Promise.all([load(), loadCategories()])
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

    <div class="view-switch segmented" v-seg-thumb>
      <button :class="{ active: view === 'date' }" @click="switchView('date')">按日期</button>
      <button :class="{ active: view === 'all' }" @click="switchView('all')">全部记录</button>
    </div>

    <div v-if="isAll" class="category-bar">
      <div class="category-chips">
        <button
          v-for="option in categoryOptions"
          :key="option.key"
          class="category-chip"
          :class="{ active: activeCategory === option.key }"
          @click="activeCategory = option.key"
        >{{ option.label }} <span class="chip-count">{{ option.count }}</span></button>
      </div>
      <button class="text-action manage-cat" @click="openCategoryManager">管理分类</button>
    </div>

    <div class="search-bar">
      <svg class="search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>
      <input v-model="keyword" type="search" class="search-input" placeholder="搜索所有记录的标题" aria-label="搜索记录标题" />
      <button v-if="isSearching" class="search-clear" @click="clearKeyword" aria-label="清空搜索">×</button>
    </div>

    <div v-if="!isSearching && !isAll" class="date-bar">
      <button class="date-arrow" @click="shiftDate(-1)" aria-label="前一天">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m15 6-6 6 6 6"/></svg>
      </button>
      <input v-model="selectedDate" type="date" class="date-input" @change="load" />
      <button class="date-arrow" @click="shiftDate(1)" aria-label="后一天">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg>
      </button>
      <span v-if="isToday" class="date-tag">今天</span>
    </div>

    <div v-if="isSearching" class="hint">只按标题搜索，当前范围：{{ searchScopeLabel }}，共 {{ filteredLogs.length }} 条结果。切换分类可缩小查找范围，清空搜索框恢复原来的查看方式。</div>
    <div v-else-if="isAll" class="hint">全部 {{ logs.length }} 条记录，按日期分组。可以按分类筛选，点任意一条查看详情并编辑。</div>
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
      <div class="field">
        <label>分类 <button type="button" class="text-action" @click="resetFormCategory">按标题重算</button></label>
        <select v-model="form.category" class="select-input" @change="formCategoryTouched = true">
          <option :value="null">未分类</option>
          <option v-for="c in categories" :key="c.id" :value="c.name">{{ c.name }}</option>
        </select>
        <div v-if="categories.length" class="field-tip">按标题自动匹配，也可以自己改。</div>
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
    <div v-else-if="filteredLogs.length === 0" class="empty">{{ isSearching ? (activeCategory === 'all' ? '没找到标题匹配的记录' : `「${activeCategory}」分类里没找到标题匹配的记录`) : isAll ? '还没有任何记录，点「记一笔」写一条吧。' : '这天还没有记录，点「记一笔」写一条吧。' }}</div>

    <div v-for="group in displayGroups" :key="group.date || 'search'" class="log-group">
      <div v-if="group.date" class="group-date">{{ group.date }}<span v-if="group.date === localDateKey(new Date())" class="date-tag">今天</span></div>
      <div
        v-for="log in group.items"
        :key="log.id"
        class="card log-card clickable"
        role="button"
        tabindex="0"
        @click="openPreview(log)"
        @keydown.enter.prevent="openPreview(log)"
      >
        <div class="log-top">
          <div class="log-meta">
            <div class="log-time">{{ group.date ? fmtTime(log.logged_at) : `${log.log_date} · ${fmtTime(log.logged_at)}` }}</div>
            <span class="cat-badge" :class="{ muted: !log.category }">{{ log.category || '未分类' }}</span>
          </div>
          <div class="row-actions">
            <button class="text-action" @click.stop="openForm(log)">编辑</button>
            <button class="text-action danger" @click.stop="remove(log)">删</button>
          </div>
        </div>
        <div class="log-title">{{ log.title }}</div>
        <div v-if="log.description" class="log-desc">{{ log.description }}</div>
      </div>
    </div>

    <!-- 预览详情窗：点卡片打开，窗内直接编辑 -->
    <Teleport to="body">
      <transition name="modal">
        <div v-if="preview" class="modal-mask" @click.self="closePreview">
          <div class="modal-sheet dialog log-preview" role="dialog" aria-modal="true" aria-label="编辑记录">
            <div class="modal-head">
              <div class="modal-title">编辑记录<span v-if="previewDirty" class="dirty-dot" title="有未保存的修改"></span></div>
              <button class="modal-close" @click="closePreview" aria-label="关闭">×</button>
            </div>
            <div class="modal-body">
              <div class="field title-field">
                <label>标题 *</label>
                <input v-model="previewForm.title" placeholder="标题" />
              </div>
              <div class="meta-row">
                <div class="field">
                  <label>分类 <button type="button" class="text-action" @click="resetPreviewCategory">按标题重算</button></label>
                  <select v-model="previewForm.category" class="select-input" @change="previewCategoryTouched = true">
                    <option :value="null">未分类</option>
                    <option v-for="c in categories" :key="c.id" :value="c.name">{{ c.name }}</option>
                  </select>
                </div>
                <div class="field">
                  <label>日期</label>
                  <input v-model="previewForm.log_date" type="date" />
                </div>
                <div class="field">
                  <label>时间</label>
                  <input v-model="previewForm.log_time" type="time" />
                </div>
              </div>
              <div class="field desc-field">
                <label>描述</label>
                <textarea v-model="previewForm.description" placeholder="做了什么、结果怎么样（可不填）"></textarea>
                <div v-if="previewLinks.length" class="link-chips">
                  <a
                    v-for="link in previewLinks"
                    :key="link.url"
                    class="link-chip"
                    :href="link.url"
                    target="_blank"
                    rel="noopener noreferrer"
                    :title="link.url"
                  >{{ link.label }}</a>
                </div>
              </div>
            </div>
            <div class="modal-foot">
              <button class="text-action danger" @click="removePreview">删除</button>
              <span class="foot-spacer"></span>
              <button class="btn" @click="closePreview">关闭</button>
              <button class="btn btn-primary" :disabled="!previewForm.title.trim() || saving" @click="savePreview">{{ saving ? '保存中...' : '保存' }}</button>
            </div>
          </div>
        </div>
      </transition>
    </Teleport>

    <!-- 分类配置弹窗：关键词就是分类名，顺序即匹配优先级 -->
    <Teleport to="body">
      <transition name="modal">
        <div v-if="showCategoryManager" class="modal-mask" @click.self="showCategoryManager = false">
          <div class="modal-sheet dialog" role="dialog" aria-modal="true" aria-label="管理分类">
            <div class="modal-head">
              <div class="modal-title">管理分类</div>
              <button class="modal-close" @click="showCategoryManager = false" aria-label="关闭">×</button>
            </div>
            <div class="modal-body">
              <div class="cat-tip">关键词就是分类名。从上到下匹配标题，命中第一个就归到该类，没命中归「未分类」。保存后会重新分类所有记录。</div>
              <div class="cat-list">
                <div v-for="(name, index) in categoryDraft" :key="index" class="cat-row">
                  <span class="cat-index">{{ index + 1 }}</span>
                  <input v-model="categoryDraft[index]" class="cat-input" maxlength="50" placeholder="关键词" />
                  <div class="row-actions">
                    <button class="text-action" :disabled="index === 0" @click="moveCategory(index, -1)">上移</button>
                    <button class="text-action" :disabled="index === categoryDraft.length - 1" @click="moveCategory(index, 1)">下移</button>
                    <button class="text-action danger" @click="removeCategory(index)">删</button>
                  </div>
                </div>
              </div>
              <div v-if="!categoryDraft.length" class="cat-empty">还没配关键词，在下面加一个试试。</div>
              <div class="cat-add">
                <input v-model="newCategory" class="cat-input" maxlength="50" placeholder="新关键词，比如：随访" @keydown.enter.prevent="addCategory" />
                <button class="btn" @click="addCategory">添加</button>
              </div>
              <div v-if="categoryError" class="load-error">{{ categoryError }}</div>
            </div>
            <div class="modal-foot">
              <button class="btn" @click="showCategoryManager = false">取消</button>
              <button class="btn btn-primary" :disabled="categorySaving" @click="saveCategories">{{ categorySaving ? '保存中...' : '保存并重分类' }}</button>
            </div>
          </div>
        </div>
      </transition>
    </Teleport>
  </div>
</template>

<style scoped>
.header-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.header-actions .btn:disabled { opacity: 0.6; }
.view-switch {
  display: flex; width: max-content; max-width: 100%;
  margin-bottom: 12px; overflow-x: auto;
}
.sync-msg {
  font-size: 12px; line-height: 1.5; margin: -6px 0 14px;
  color: var(--success); background: var(--success-soft);
  padding: 8px 11px; border-radius: var(--radius-sm);
}
.sync-msg.failed { color: var(--danger); background: var(--danger-soft); }
.date-bar {
  display: flex; align-items: center; gap: 8px;
  margin-bottom: 12px;
}
.date-arrow {
  flex-shrink: 0; width: 32px; height: 32px; border-radius: var(--radius-pill);
  background: var(--surface); color: var(--text-soft);
  display: flex; align-items: center; justify-content: center;
  box-shadow: var(--shadow-sm);
}
.date-arrow svg { width: 15px; height: 15px; }
.date-input {
  flex: 1; min-width: 0;
  border: 1px solid var(--separator); border-radius: var(--radius-input);
  padding: 7px 10px; font-size: 14px; font-weight: 600;
  background: var(--surface); color: var(--text); outline: none;
}
.date-tag {
  flex-shrink: 0; font-size: 11px; font-weight: 600;
  color: var(--primary); background: var(--primary-soft);
  padding: 4px 9px; border-radius: var(--radius-pill);
}
.search-bar {
  display: flex; align-items: center; gap: 8px;
  margin-bottom: 12px;
}
.search-icon { flex-shrink: 0; width: 18px; height: 18px; color: var(--text-soft); }
.search-input {
  flex: 1; min-width: 0;
  border: 1px solid var(--separator); border-radius: var(--radius-input);
  padding: 8px 11px; font-size: 14px;
  background: var(--surface); color: var(--text); outline: none;
}
.search-input:focus { border-color: var(--link); background: var(--surface); }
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

/* 全部记录：分类筛选 */
.category-bar {
  display: flex; align-items: center; gap: 10px;
  margin-bottom: 12px;
}
.category-chips {
  display: flex; gap: 6px; flex: 1; min-width: 0;
  overflow-x: auto; padding: 2px 2px 4px;
  scrollbar-width: none;
}
.category-chips::-webkit-scrollbar { display: none; }
.category-chip {
  flex-shrink: 0; white-space: nowrap;
  padding: 6px 11px; border-radius: var(--radius-pill);
  font-size: 13px; font-weight: 600;
  background: var(--surface); color: var(--text-soft);
  box-shadow: var(--shadow-sm);
}
.category-chip.active { background: var(--primary-soft); color: var(--primary); }
.chip-count {
  font-size: 11px; margin-left: 3px;
  color: var(--text-faint); font-variant-numeric: tabular-nums;
}
.category-chip.active .chip-count { color: var(--primary); }
.manage-cat { flex-shrink: 0; font-size: 13px; }

/* 分类选择 */
.field label { display: flex; align-items: center; gap: 8px; }
.select-input {
  width: 100%; box-sizing: border-box;
  border: 1px solid var(--separator); border-radius: var(--radius-input);
  padding: 8px 11px; font-size: 14px;
  background: var(--surface); color: var(--text); outline: none;
}
.select-input:focus { border-color: var(--link); }
.field-tip { font-size: 11px; color: var(--text-faint); margin-top: 5px; }

/* 卡片分类标签 */
.log-meta { display: flex; align-items: center; gap: 8px; min-width: 0; flex-wrap: wrap; }
.cat-badge {
  flex-shrink: 0; font-size: 11px; font-weight: 600;
  color: var(--primary); background: var(--primary-soft);
  padding: 3px 8px; border-radius: var(--radius-pill);
}
.cat-badge.muted { color: var(--text-soft); background: var(--surface-2); }

/* 分类配置弹窗 */
.cat-tip {
  font-size: 12px; line-height: 1.6; color: var(--text-soft);
  background: var(--surface-2); border-radius: var(--radius-sm);
  padding: 10px 12px; margin-bottom: 12px;
}
.cat-list { display: flex; flex-direction: column; gap: 7px; }
.cat-row {
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
}
.cat-index {
  flex-shrink: 0; width: 18px; text-align: center;
  font-size: 12px; font-weight: 600; color: var(--text-faint);
}
.cat-input {
  flex: 1; min-width: 100px; box-sizing: border-box;
  border: 1px solid var(--separator); border-radius: var(--radius-input);
  padding: 7px 10px; font-size: 14px;
  background: var(--surface); color: var(--text); outline: none;
}
.cat-input:focus { border-color: var(--link); }
.cat-row .row-actions { margin-left: auto; }
.text-action:disabled { opacity: 0.35; }
.cat-empty { font-size: 12px; color: var(--text-faint); padding: 6px 2px; }
.cat-add { display: flex; gap: 8px; margin-top: 12px; }
.cat-add .btn { flex-shrink: 0; }
.form-card { animation: rise 0.22s ease; margin-bottom: 18px; }
@keyframes rise { from { opacity: 0; transform: translateY(-6px); } to { opacity: 1; transform: translateY(0); } }
.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0 14px; }
.form-actions { display: flex; justify-content: flex-end; gap: 10px; }
.load-error { font-size: 12px; color: var(--danger); margin-bottom: 10px; }
.row-actions { display: flex; gap: 5px; flex-shrink: 0; }
.log-card { padding: 14px 16px; }
.log-top { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.log-time { font-size: 12px; font-weight: 600; color: var(--primary); font-variant-numeric: tabular-nums; }
.log-title { font-size: 16px; font-weight: 600; margin-top: 7px; line-height: 1.4; }
.log-desc { font-size: 13px; color: var(--text-soft); margin-top: 6px; white-space: pre-wrap; line-height: 1.6; }

/* 全部记录：按日期分组 */
.log-group { margin-bottom: 18px; }
.group-date {
  display: flex; align-items: center; gap: 8px;
  font-size: 13px; font-weight: 600; color: var(--text-soft);
  margin-bottom: 9px; padding-left: 2px;
}
.group-date .date-tag { font-size: 10px; }

/* 记录编辑弹窗：固定一屏，描述区占中间，整体不滚动 */
.modal-sheet.log-preview {
  width: 80vw; max-width: 80vw;
  height: 88vh; max-height: 88vh;
  overflow: hidden;
}
.log-preview .modal-body {
  flex: 1; min-height: 0;
  display: flex; flex-direction: column;
  padding: 22px 26px;
}
.log-preview .field { margin-bottom: 0; }
.log-preview .field label { font-size: 13px; margin-bottom: 8px; }
.log-preview .field input,
.log-preview .field select { font-size: 15px; padding: 11px 18px; }
.log-preview .title-field { flex-shrink: 0; margin-bottom: 16px; }
.log-preview .title-field .field,
.log-preview .meta-row .field { min-width: 0; }
.log-preview .meta-row {
  flex-shrink: 0;
  display: grid; grid-template-columns: minmax(140px, 1.4fr) 1fr 1fr;
  gap: 14px; margin-bottom: 18px;
}
.log-preview .desc-field { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.log-preview .desc-field textarea {
  flex: 1; min-height: 0; resize: none;
  font-size: 16px; padding: 16px 18px; line-height: 1.8;
}
/* 描述里识别出的链接：描述框下方的小标签，点一下新窗口打开 */
.link-chips {
  flex-shrink: 0;
  display: flex; flex-wrap: wrap; align-items: center; gap: 7px;
  margin-top: 10px;
}
.link-chip {
  display: inline-flex; align-items: center; gap: 4px;
  max-width: 240px;
  padding: 5px 11px;
  border-radius: var(--radius-pill);
  background: var(--primary-soft);
  color: var(--link);
  font-size: 12px; font-weight: 500;
  text-decoration: none; white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis;
  transition: background var(--dur-2) ease, transform var(--dur-2) var(--ease);
}
.link-chip::before { content: '↗'; font-size: 12px; line-height: 1; }
.link-chip:hover { background: var(--link); color: #fff; transform: translateY(-1px); }
.dirty-dot {
  display: inline-block; width: 7px; height: 7px; border-radius: 50%;
  background: var(--warning); margin-left: 8px; vertical-align: middle;
}

@media (max-width: 560px) {
  .form-grid { grid-template-columns: 1fr; }
  .modal-sheet.log-preview { width: 100%; max-width: 100%; height: 92vh; max-height: 92vh; }
  .log-preview .modal-body { padding: 16px; }
  .log-preview .meta-row { grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 14px; }
  .log-preview .meta-row .field:first-child { grid-column: 1 / -1; }
}
</style>
