<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import api from '../api'
import MarkdownIt from 'markdown-it'

const route = useRoute()

const md = new MarkdownIt({ breaks: true, linkify: true })

function todayStr() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const tabs = [
  { key: 'tasks', label: '任务' },
  { key: 'checkins', label: '打卡' },
]
const tab = ref('tasks')

const tasks = ref([])
const checkins = ref([])
const stats = ref({})
const loading = ref(true)

const taskForm = ref({ title: '', category: '', description: '', status: '待学', progress: 0, due_date: '' })
const checkinForm = ref({ checkin_date: todayStr(), duration: 30, content: '', mood: '', task_id: '' })

const showTaskForm = ref(false)
const showCheckinForm = ref(false)
const editingTask = ref(null)
const editingCheckin = ref(null)

// 预览详情窗：点卡片打开，窗内可直接编辑
const preview = ref(null)
const previewKind = ref('')      // 'task' | 'checkin'
const previewEditing = ref(false)
const previewForm = ref({})
const saving = ref(false)

async function loadAll() {
  loading.value = true
  try {
    const [t, c, st] = await Promise.all([
      api.get('/study/tasks'),
      api.get('/study/checkins'),
      api.get('/study/stats'),
    ])
    tasks.value = t.data
    checkins.value = c.data
    stats.value = st.data
  } finally {
    loading.value = false
  }
}

function openTask(t) {
  taskForm.value = t
    ? { ...t, due_date: t.due_date || '' }
    : { title: '', category: '', description: '', status: '待学', progress: 0, due_date: '' }
  editingTask.value = t?.id || null
  showTaskForm.value = true
}
function openCheckin(c) {
  checkinForm.value = c
    ? { ...c, task_id: c.task_id || '' }
    : { checkin_date: todayStr(), duration: 30, content: '', mood: '', task_id: '' }
  editingCheckin.value = c?.id || null
  showCheckinForm.value = true
}

async function saveTask() {
  const payload = { ...taskForm.value, progress: Number(taskForm.value.progress), due_date: taskForm.value.due_date || null }
  if (editingTask.value) await api.put(`/study/tasks/${editingTask.value}`, payload)
  else await api.post('/study/tasks', payload)
  showTaskForm.value = false
  await loadAll()
}
async function saveCheckin() {
  const payload = {
    ...checkinForm.value,
    duration: Number(checkinForm.value.duration),
    task_id: checkinForm.value.task_id || null,
  }
  if (editingCheckin.value) await api.put(`/study/checkins/${editingCheckin.value}`, payload)
  else await api.post('/study/checkins', payload)
  showCheckinForm.value = false
  await loadAll()
}

async function remove(kind, id) {
  if (!confirm('确定删除这条记录吗？')) return
  await api.delete(`/study/${kind}/${id}`)
  await loadAll()
}

async function toggleTask(t) {
  const next = t.status === '完成' ? '待学' : '完成'
  await api.put(`/study/tasks/${t.id}`, { status: next, progress: next === '完成' ? 100 : 0 })
  await loadAll()
}

function fmtDate(d) {
  if (!d) return ''
  return new Date(d).toLocaleDateString('zh-CN', { month: 'long', day: 'numeric' })
}

function linkedCheckins(id) {
  return checkins.value.filter((c) => c.task_id === id)
}
function linkedTask(c) {
  return tasks.value.find((t) => t.id === c.task_id)
}

// ---------- 预览详情窗 ----------
function openPreview(kind, item) {
  preview.value = item
  previewKind.value = kind
  previewEditing.value = false
  if (kind === 'task') {
    previewForm.value = {
      title: item.title,
      category: item.category || '',
      description: item.description || '',
      status: item.status,
      progress: item.progress,
      due_date: item.due_date || '',
    }
  } else {
    previewForm.value = {
      checkin_date: item.checkin_date,
      duration: item.duration,
      content: item.content || '',
      mood: item.mood || '',
      task_id: item.task_id || '',
    }
  }
}

function closePreview() {
  if (saving.value) return
  preview.value = null
  previewEditing.value = false
}

async function savePreview() {
  if (saving.value) return
  saving.value = true
  try {
    if (previewKind.value === 'task') {
      const payload = {
        ...previewForm.value,
        progress: Number(previewForm.value.progress),
        due_date: previewForm.value.due_date || null,
      }
      if (!payload.title.trim()) return
      await api.put(`/study/tasks/${preview.value.id}`, payload)
    } else {
      const payload = {
        ...previewForm.value,
        duration: Number(previewForm.value.duration),
        task_id: previewForm.value.task_id || null,
      }
      await api.put(`/study/checkins/${preview.value.id}`, payload)
    }
    preview.value = null
    previewEditing.value = false
    await loadAll()
  } catch {
    // 让编辑态保持打开，用户能看到表单改回去
  } finally {
    saving.value = false
  }
}

async function removePreview() {
  if (!preview.value || !confirm('确定删除这条记录吗？')) return
  await api.delete(`/study/${previewKind.value === 'task' ? 'tasks' : 'checkins'}/${preview.value.id}`)
  preview.value = null
  previewEditing.value = false
  await loadAll()
}

onMounted(() => {
  loadAll()
  const target = route.query.new
  if (target === 'task') {
    tab.value = 'tasks'
    openTask(null)
  } else if (target === 'checkin') {
    tab.value = 'checkins'
    openCheckin(null)
  }
})
</script>

<template>
  <div class="page">
    <div class="page-header">
      <h1 class="page-title">学习</h1>
    </div>

    <div class="tabs-wrap">
      <div class="segmented tabs">
        <button v-for="t in tabs" :key="t.key" :class="{ active: tab === t.key }" @click="tab = t.key">{{ t.label }}</button>
      </div>
    </div>

    <div v-if="loading" class="loading">加载中...</div>

    <template v-else>
      <!-- 任务 -->
      <template v-if="tab === 'tasks'">
        <button class="btn btn-primary add-btn" @click="openTask(null)">+ 新建学习任务</button>
        <div v-if="showTaskForm" class="card form-card">
          <div class="field">
            <label>任务标题 *</label>
            <input v-model="taskForm.title" placeholder="例如：看完《Vue3 设计与实现》第 3 章" />
          </div>
          <div class="form-grid">
            <div class="field">
              <label>分类</label>
              <input v-model="taskForm.category" placeholder="技术 / 语言 / 产品" />
            </div>
            <div class="field">
              <label>状态</label>
              <select v-model="taskForm.status"><option>待学</option><option>进行中</option><option>完成</option><option>暂停</option></select>
            </div>
            <div class="field">
              <label>进度 %</label>
              <input type="number" min="0" max="100" v-model="taskForm.progress" />
            </div>
            <div class="field">
              <label>目标日期</label>
              <input type="date" v-model="taskForm.due_date" />
            </div>
          </div>
          <div class="field">
            <label>备注</label>
            <textarea v-model="taskForm.description" rows="2"></textarea>
          </div>
          <div class="form-actions">
            <button class="btn" @click="showTaskForm = false">取消</button>
            <button class="btn btn-primary" @click="saveTask" :disabled="!taskForm.title.trim()">保存</button>
          </div>
        </div>
        <div v-if="tasks.length === 0" class="empty">还没有学习任务，点上面新建一个吧。</div>
        <div
          v-for="t in tasks"
          :key="t.id"
          class="card task-card clickable"
          :class="{ done: t.status === '完成' }"
          role="button"
          tabindex="0"
          @click="openPreview('task', t)"
          @keydown.enter.prevent="openPreview('task', t)"
        >
          <div class="task-top">
            <button class="check" @click.stop="toggleTask(t)">
              <svg v-if="t.status === '完成'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>
            </button>
            <div class="task-body">
              <div class="task-title">{{ t.title }}</div>
              <div class="task-meta">
                <span v-if="t.category" class="tag tag-gray">{{ t.category }}</span>
                <span class="tag" :class="t.status === '完成' ? 'tag-green' : t.status === '进行中' ? 'tag-orange' : 'tag-gray'">{{ t.status }}</span>
                <span v-if="t.due_date" class="muted">目标 {{ t.due_date }}</span>
              </div>
              <div class="progress-row">
                <div class="progress-bar"><div class="progress-fill" :style="{ width: t.progress + '%' }"></div></div>
                <span class="progress-text">{{ t.progress }}%</span>
              </div>
              <div v-if="linkedCheckins(t.id).length" class="ci-refs">
                <span class="ci-refs-label">打卡 {{ linkedCheckins(t.id).length }} 次</span>
                <span v-for="c in linkedCheckins(t.id)" :key="c.id" class="tag tag-gray">{{ c.checkin_date }}</span>
              </div>
            </div>
            <div class="row-actions">
              <button class="text-action" @click.stop="openTask(t)">编辑</button>
              <button class="text-action danger" @click.stop="remove('tasks', t.id)">删</button>
            </div>
          </div>
        </div>
      </template>

      <!-- 打卡 -->
      <template v-else-if="tab === 'checkins'">
        <div class="checkin-stats">
          <div class="card ci-stat">
            <div class="ci-num orange">{{ stats.checkin_streak || 0 }}</div>
            <div class="ci-label">连续打卡(天)</div>
          </div>
          <div class="card ci-stat">
            <div class="ci-num blue">{{ Math.round((stats.week_minutes || 0) / 60 * 10) / 10 }}</div>
            <div class="ci-label">近 7 天(小时)</div>
          </div>
          <div class="card ci-stat">
            <div class="ci-num green">{{ stats.checkin_total || 0 }}</div>
            <div class="ci-label">累计打卡(次)</div>
          </div>
        </div>
        <button class="btn btn-primary add-btn" @click="openCheckin(null)">+ 今日打卡</button>
        <div v-if="showCheckinForm" class="card form-card">
          <div class="form-grid">
            <div class="field">
              <label>日期</label>
              <input type="date" v-model="checkinForm.checkin_date" />
            </div>
            <div class="field">
              <label>时长(分钟)</label>
              <input type="number" min="0" v-model="checkinForm.duration" />
            </div>
            <div class="field">
              <label>状态</label>
              <select v-model="checkinForm.mood"><option value="">不填</option><option>好</option><option>一般</option><option>差</option></select>
            </div>
          </div>
          <div class="field">
            <label>关联学习任务</label>
            <select v-model="checkinForm.task_id">
              <option value="">不关联</option>
              <option v-for="t in tasks" :key="t.id" :value="t.id">{{ t.title }}</option>
            </select>
          </div>
          <div class="field">
            <label>学了什么</label>
            <textarea v-model="checkinForm.content" rows="3" placeholder="今天学了..."></textarea>
          </div>
          <div class="form-actions">
            <button class="btn" @click="showCheckinForm = false">取消</button>
            <button class="btn btn-primary" @click="saveCheckin">保存</button>
          </div>
        </div>
        <div v-if="checkins.length === 0" class="empty">还没有打卡记录，点上面打第一次卡吧。</div>
        <div
          v-for="c in checkins"
          :key="c.id"
          class="card checkin-card clickable"
          role="button"
          tabindex="0"
          @click="openPreview('checkin', c)"
          @keydown.enter.prevent="openPreview('checkin', c)"
        >
          <div class="ci-top">
            <div class="ci-date-wrap">
              <div class="ci-date">{{ c.checkin_date }}</div>
              <div class="ci-dur">{{ c.duration }} 分钟</div>
            </div>
            <div class="row-actions">
              <button class="text-action" @click.stop="openCheckin(c)">编辑</button>
              <button class="text-action danger" @click.stop="remove('checkins', c.id)">删</button>
            </div>
          </div>
          <div v-if="linkedTask(c)" class="ci-links">
            <span class="tag tag-gray">任务 · {{ linkedTask(c).title }}</span>
          </div>
          <div v-if="c.content" class="ci-content md-body" v-html="md.render(c.content || '')"></div>
          <span v-if="c.mood" class="tag" :class="c.mood === '好' ? 'tag-green' : c.mood === '一般' ? 'tag-orange' : 'tag-red'">{{ c.mood }}</span>
        </div>
      </template>
    </template>

    <!-- 预览详情窗：点卡片打开，窗内直接编辑 -->
    <Teleport to="body">
      <transition name="modal">
        <div v-if="preview" class="modal-mask" @click.self="closePreview">
          <div class="modal-sheet dialog" role="dialog" aria-modal="true" :aria-label="previewKind === 'task' ? '任务详情' : '打卡详情'">
            <div class="modal-head">
              <div class="modal-title">{{ previewEditing ? '编辑' : '详情' }}</div>
              <button class="modal-close" @click="closePreview" aria-label="关闭">×</button>
            </div>
            <div class="modal-body">
              <template v-if="!previewEditing">
                <template v-if="previewKind === 'task'">
                  <div class="pv-title">{{ preview.title }}</div>
                  <div class="pv-meta">
                    <span v-if="preview.category" class="tag tag-gray">{{ preview.category }}</span>
                    <span class="tag tag-gray">{{ preview.status }}</span>
                    <span v-if="preview.due_date" class="muted">目标 {{ preview.due_date }}</span>
                  </div>
                  <div class="progress-row">
                    <div class="progress-bar"><div class="progress-fill" :style="{ width: preview.progress + '%' }"></div></div>
                    <span class="progress-text">{{ preview.progress }}%</span>
                  </div>
                  <div v-if="preview.description" class="pv-desc">{{ preview.description }}</div>
                  <div v-if="linkedCheckins(preview.id).length" class="ci-refs">
                    <span class="ci-refs-label">打卡 {{ linkedCheckins(preview.id).length }} 次</span>
                    <span v-for="c in linkedCheckins(preview.id)" :key="c.id" class="tag tag-gray">{{ c.checkin_date }}</span>
                  </div>
                </template>
                <template v-else>
                  <div class="pv-date">{{ preview.checkin_date }} · {{ preview.duration }} 分钟</div>
                  <div v-if="linkedTask(preview)" class="pv-meta"><span class="tag tag-gray">任务 · {{ linkedTask(preview).title }}</span></div>
                  <div v-if="preview.content" class="pv-desc md-body" v-html="md.render(preview.content || '')"></div>
                  <div v-else class="pv-empty">（没有学习内容）</div>
                  <span v-if="preview.mood" class="tag" :class="preview.mood === '好' ? 'tag-green' : preview.mood === '一般' ? 'tag-orange' : 'tag-red'">{{ preview.mood }}</span>
                </template>
              </template>
              <template v-else>
                <template v-if="previewKind === 'task'">
                  <div class="field">
                    <label>任务标题 *</label>
                    <input v-model="previewForm.title" placeholder="标题" />
                  </div>
                  <div class="form-grid">
                    <div class="field">
                      <label>分类</label>
                      <input v-model="previewForm.category" placeholder="分类" />
                    </div>
                    <div class="field">
                      <label>状态</label>
                      <select v-model="previewForm.status"><option>待学</option><option>进行中</option><option>完成</option><option>暂停</option></select>
                    </div>
                    <div class="field">
                      <label>进度 %</label>
                      <input type="number" min="0" max="100" v-model="previewForm.progress" />
                    </div>
                    <div class="field">
                      <label>目标日期</label>
                      <input type="date" v-model="previewForm.due_date" />
                    </div>
                  </div>
                  <div class="field">
                    <label>备注</label>
                    <textarea v-model="previewForm.description" rows="3"></textarea>
                  </div>
                </template>
                <template v-else>
                  <div class="form-grid">
                    <div class="field">
                      <label>日期</label>
                      <input type="date" v-model="previewForm.checkin_date" />
                    </div>
                    <div class="field">
                      <label>时长(分钟)</label>
                      <input type="number" min="0" v-model="previewForm.duration" />
                    </div>
                    <div class="field">
                      <label>状态</label>
                      <select v-model="previewForm.mood"><option value="">不填</option><option>好</option><option>一般</option><option>差</option></select>
                    </div>
                  </div>
                  <div class="field">
                    <label>关联学习任务</label>
                    <select v-model="previewForm.task_id">
                      <option value="">不关联</option>
                      <option v-for="t in tasks" :key="t.id" :value="t.id">{{ t.title }}</option>
                    </select>
                  </div>
                  <div class="field">
                    <label>学了什么</label>
                    <textarea v-model="previewForm.content" rows="4"></textarea>
                  </div>
                </template>
              </template>
            </div>
            <div class="modal-foot">
              <template v-if="!previewEditing">
                <button class="text-action danger" @click="removePreview">删除</button>
                <span class="foot-spacer"></span>
                <button class="btn" @click="closePreview">关闭</button>
                <button class="btn btn-primary" @click="previewEditing = true">编辑</button>
              </template>
              <template v-else>
                <button class="btn" @click="previewEditing = false">取消</button>
                <button class="btn btn-primary" :disabled="saving || (previewKind === 'task' && !previewForm.title.trim())" @click="savePreview">{{ saving ? '保存中...' : '保存' }}</button>
              </template>
            </div>
          </div>
        </div>
      </transition>
    </Teleport>
  </div>
</template>

<style scoped>
.tabs-wrap {
  margin-bottom: 22px;
  overflow-x: auto;
  padding-bottom: 2px;
}
.tabs { width: max-content; }

.add-btn { margin-bottom: 16px; }

.form-card { animation: rise 0.22s ease; margin-bottom: 18px; }
@keyframes rise { from { opacity: 0; transform: translateY(-6px); } to { opacity: 1; transform: translateY(0); } }

.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0 14px; }
.form-actions { display: flex; justify-content: flex-end; gap: 10px; }
.row-actions { display: flex; gap: 5px; flex-shrink: 0; }

.progress-row { display: flex; align-items: center; gap: 11px; margin-top: 12px; }
.progress-text { font-size: 13px; font-weight: 600; color: var(--text-soft); width: 38px; text-align: right; font-variant-numeric: tabular-nums; }

/* 任务 */
.task-card { padding: 14px 15px; }
.task-card.done { opacity: 0.62; }
.task-top { display: flex; align-items: flex-start; gap: 12px; }
.check {
  flex-shrink: 0; width: 23px; height: 23px; margin-top: 1px;
  border: 2px solid var(--check-border); border-radius: 50%; background: var(--surface); color: var(--on-primary);
  display: flex; align-items: center; justify-content: center; padding: 0;
  transition: background 0.2s, border-color 0.2s, transform 0.12s;
}
.check:active { transform: scale(0.88); }
.check svg { width: 14px; height: 14px; }
.done .check { background: var(--success); border-color: var(--success); }
.task-body { flex: 1; min-width: 0; }
.task-title { font-weight: 600; font-size: 15px; line-height: 1.4; }
.done .task-title { text-decoration: line-through; color: var(--text-soft); }
.task-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 7px; font-size: 12px; }

/* 打卡 */
.checkin-stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 11px; margin-bottom: 16px; }
.ci-stat { text-align: center; padding: 16px 8px; margin-bottom: 0; }
.ci-num { font-size: 26px; font-weight: 700; letter-spacing: -0.5px; line-height: 1; font-variant-numeric: tabular-nums; }
.ci-num.orange { color: var(--warning); }
.ci-num.blue { color: var(--primary); }
.ci-num.green { color: var(--success); }
.ci-label { font-size: 11px; color: var(--text-soft); margin-top: 7px; }
.checkin-card { padding: 15px; }
.ci-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.ci-date-wrap { min-width: 0; }
.ci-date { font-size: 16px; font-weight: 600; font-variant-numeric: tabular-nums; }
.ci-dur { font-size: 13px; color: var(--primary); font-weight: 600; margin-top: 3px; }
.ci-content { margin-top: 12px; padding-top: 12px; border-top: 0.5px solid var(--separator); }
.checkin-card .tag { margin-top: 10px; }
.ci-links { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
.ci-links .tag { margin-top: 0; }

/* 任务卡片上反向显示被哪些打卡关联 */
.ci-refs { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 11px; padding-top: 10px; border-top: 0.5px solid var(--separator); }
.ci-refs-label { font-size: 12px; color: var(--text-soft); font-weight: 600; margin-right: 2px; }
.ci-refs .tag { margin-top: 0; font-size: 11px; }

/* 可点击卡片 */
.clickable { cursor: pointer; transition: box-shadow 0.14s, transform 0.14s; }
.clickable:hover { box-shadow: var(--shadow); transform: translateY(-1px); }
.clickable:active { transform: translateY(0); }

/* 预览详情窗 */
.modal-mask {
  position: fixed; inset: 0; z-index: 1000;
  background: var(--mask);
  -webkit-backdrop-filter: blur(2px); backdrop-filter: blur(2px);
  display: flex; align-items: center; justify-content: center;
}
.modal-sheet {
  width: min(480px, calc(100vw - 32px));
  max-height: 84vh; overflow-y: auto;
  background: var(--surface);
  border-radius: var(--radius-lg);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-lg);
  display: flex; flex-direction: column;
}
.modal-head {
  display: flex; align-items: center; justify-content: space-between;
  padding: 16px 18px 12px;
  border-bottom: 0.5px solid var(--separator);
}
.modal-title { font-size: 16px; font-weight: 700; color: var(--text); }
.modal-close {
  flex-shrink: 0; width: 30px; height: 30px; border-radius: 50%;
  background: var(--btn-bg); color: var(--text-soft);
  border: 1px solid var(--border); box-shadow: var(--btn-shadow);
  font-size: 20px; line-height: 1;
}
.modal-body { padding: 16px 18px; }
.pv-date { font-size: 12px; font-weight: 600; color: var(--text-soft); font-variant-numeric: tabular-nums; }
.pv-title { font-size: 18px; font-weight: 700; margin-top: 4px; line-height: 1.4; }
.pv-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; margin-top: 10px; font-size: 12px; }
.pv-desc { font-size: 14px; color: var(--text); margin-top: 12px; white-space: pre-wrap; line-height: 1.7; }
.pv-empty { font-size: 13px; color: var(--text-faint); margin-top: 12px; }
.modal-foot {
  display: flex; align-items: center; gap: 10px;
  padding: 12px 18px calc(16px + env(safe-area-inset-bottom));
  border-top: 0.5px solid var(--separator);
}
.foot-spacer { flex: 1; }
.modal-enter-active, .modal-leave-active { transition: opacity 0.18s ease; }
.modal-enter-active .modal-sheet, .modal-leave-active .modal-sheet { transition: transform 0.18s var(--ease); }
.modal-enter-from, .modal-leave-to { opacity: 0; }
.modal-enter-from .modal-sheet, .modal-leave-to .modal-sheet { transform: translateY(12px) scale(0.98); }

@media (max-width: 560px) {
  .form-grid { grid-template-columns: 1fr; }
  .checkin-stats { gap: 8px; }
  .ci-num { font-size: 23px; }
  .modal-mask { align-items: flex-end; }
  .modal-sheet { width: 100%; max-height: 82vh; border-radius: 20px 20px 0 0; }
}
</style>
