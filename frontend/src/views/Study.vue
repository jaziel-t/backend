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
  { key: 'notes', label: '笔记' },
  { key: 'skills', label: '技能' },
  { key: 'checkins', label: '打卡' },
]
const tab = ref('tasks')

const tasks = ref([])
const notes = ref([])
const skills = ref([])
const checkins = ref([])
const stats = ref({})
const loading = ref(true)

const taskForm = ref({ title: '', category: '', description: '', status: '待学', progress: 0, due_date: '' })
const noteForm = ref({ title: '', source: '', category: '', content: '', tags: '' })
const skillForm = ref({ name: '', category: '', level: 1, target_level: 5, progress: 0, description: '' })
const checkinForm = ref({ checkin_date: todayStr(), duration: 30, content: '', mood: '', task_id: '', note_id: '', skill_id: '' })

const showTaskForm = ref(false)
const showNoteForm = ref(false)
const showSkillForm = ref(false)
const showCheckinForm = ref(false)
const editingTask = ref(null)
const editingNote = ref(null)
const editingSkill = ref(null)
const editingCheckin = ref(null)

async function loadAll() {
  loading.value = true
  try {
    const [t, n, s, c, st] = await Promise.all([
      api.get('/study/tasks'),
      api.get('/study/notes'),
      api.get('/study/skills'),
      api.get('/study/checkins'),
      api.get('/study/stats'),
    ])
    tasks.value = t.data
    notes.value = n.data
    skills.value = s.data
    checkins.value = c.data
    stats.value = st.data
  } finally {
    loading.value = false
  }
}

function resetForms() {
  showTaskForm.value = showNoteForm.value = showSkillForm.value = showCheckinForm.value = false
  editingTask.value = editingNote.value = editingSkill.value = editingCheckin.value = null
}

function openTask(t) {
  taskForm.value = t
    ? { ...t, due_date: t.due_date || '' }
    : { title: '', category: '', description: '', status: '待学', progress: 0, due_date: '' }
  editingTask.value = t?.id || null
  showTaskForm.value = true
}
function openNote(n) {
  noteForm.value = n ? { ...n } : { title: '', source: '', category: '', content: '', tags: '' }
  editingNote.value = n?.id || null
  showNoteForm.value = true
}
function openSkill(s) {
  skillForm.value = s ? { ...s } : { name: '', category: '', level: 1, target_level: 5, progress: 0, description: '' }
  editingSkill.value = s?.id || null
  showSkillForm.value = true
}
function openCheckin(c) {
  checkinForm.value = c
    ? { ...c, task_id: c.task_id || '', note_id: c.note_id || '', skill_id: c.skill_id || '' }
    : { checkin_date: todayStr(), duration: 30, content: '', mood: '', task_id: '', note_id: '', skill_id: '' }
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
async function saveNote() {
  if (editingNote.value) await api.put(`/study/notes/${editingNote.value}`, noteForm.value)
  else await api.post('/study/notes', noteForm.value)
  showNoteForm.value = false
  await loadAll()
}
async function saveSkill() {
  const payload = { ...skillForm.value, level: Number(skillForm.value.level), target_level: Number(skillForm.value.target_level), progress: Number(skillForm.value.progress) }
  if (editingSkill.value) await api.put(`/study/skills/${editingSkill.value}`, payload)
  else await api.post('/study/skills', payload)
  showSkillForm.value = false
  await loadAll()
}
async function saveCheckin() {
  const payload = {
    ...checkinForm.value,
    duration: Number(checkinForm.value.duration),
    task_id: checkinForm.value.task_id || null,
    note_id: checkinForm.value.note_id || null,
    skill_id: checkinForm.value.skill_id || null,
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

async function bumpSkill(s) {
  await api.put(`/study/skills/${s.id}`, { progress: Math.min(100, s.progress + 10) })
  await loadAll()
}

function fmtDate(d) {
  if (!d) return ''
  return new Date(d).toLocaleDateString('zh-CN', { month: 'long', day: 'numeric' })
}

const avgProgress = computed(() => stats.value.skill_avg_progress || 0)

// 打卡 → 关联项名称：打卡卡片上显示「关联：任务 A / 笔记 B / 技能 C」
function linkedNames(c) {
  const names = []
  const task = tasks.value.find((t) => t.id === c.task_id)
  const note = notes.value.find((n) => n.id === c.note_id)
  const skill = skills.value.find((s) => s.id === c.skill_id)
  if (task) names.push({ type: '任务', label: task.title })
  if (note) names.push({ type: '笔记', label: note.title })
  if (skill) names.push({ type: '技能', label: skill.name })
  return names
}

function linkedCheckins(kind, id) {
  const key = `${kind}_id`
  return checkins.value.filter((c) => c[key] === id)
}

onMounted(() => {
  loadAll()
  const target = route.query.new
  if (target === 'task') {
    tab.value = 'tasks'
    openTask(null)
  } else if (target === 'note') {
    tab.value = 'notes'
    openNote(null)
  } else if (target === 'skill') {
    tab.value = 'skills'
    openSkill(null)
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
        <div v-for="t in tasks" :key="t.id" class="card task-card" :class="{ done: t.status === '完成' }">
          <div class="task-top">
            <button class="check" @click="toggleTask(t)">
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
              <div v-if="linkedCheckins('task', t.id).length" class="ci-refs">
                <span class="ci-refs-label">打卡 {{ linkedCheckins('task', t.id).length }} 次</span>
                <span v-for="c in linkedCheckins('task', t.id)" :key="c.id" class="tag tag-gray">{{ c.checkin_date }}</span>
              </div>
            </div>
            <div class="row-actions">
              <button class="btn btn-sm" @click="openTask(t)">编辑</button>
              <button class="btn btn-sm btn-danger" @click="remove('tasks', t.id)">删</button>
            </div>
          </div>
        </div>
      </template>

      <!-- 笔记 -->
      <template v-else-if="tab === 'notes'">
        <button class="btn btn-primary add-btn" @click="openNote(null)">+ 写笔记</button>
        <div v-if="showNoteForm" class="card form-card">
          <div class="form-grid">
            <div class="field">
              <label>标题 *</label>
              <input v-model="noteForm.title" placeholder="笔记标题" />
            </div>
            <div class="field">
              <label>来源</label>
              <input v-model="noteForm.source" placeholder="书名 / 文章名" />
            </div>
            <div class="field">
              <label>分类</label>
              <input v-model="noteForm.category" placeholder="读书 / 文章 / 课程" />
            </div>
            <div class="field">
              <label>标签</label>
              <input v-model="noteForm.tags" placeholder="用逗号分隔" />
            </div>
          </div>
          <div class="field">
            <label>内容（支持 Markdown）</label>
            <textarea v-model="noteForm.content" rows="7"></textarea>
          </div>
          <div class="form-actions">
            <button class="btn" @click="showNoteForm = false">取消</button>
            <button class="btn btn-primary" @click="saveNote" :disabled="!noteForm.title.trim()">保存</button>
          </div>
        </div>
        <div v-if="notes.length === 0" class="empty">还没有笔记，点上面写一篇吧。</div>
        <div v-for="n in notes" :key="n.id" class="card note-card">
          <div class="note-top">
            <div class="note-heading">
              <div class="note-title">{{ n.title }}</div>
              <div class="note-sub muted" v-if="n.source || n.category">
                <span v-if="n.source">{{ n.source }}</span>
                <span v-if="n.category" class="tag tag-gray">{{ n.category }}</span>
              </div>
            </div>
            <div class="row-actions">
              <button class="btn btn-sm" @click="openNote(n)">编辑</button>
              <button class="btn btn-sm btn-danger" @click="remove('notes', n.id)">删</button>
            </div>
          </div>
          <div v-if="n.tags" class="note-tags">
            <span v-for="tag in n.tags.split(/[,，]/).map(t => t.trim()).filter(Boolean)" :key="tag" class="tag tag-gray">{{ tag }}</span>
          </div>
          <div v-if="n.content" class="md-body note-content" v-html="md.render(n.content || '')"></div>
          <div v-if="linkedCheckins('note', n.id).length" class="ci-refs">
            <span class="ci-refs-label">打卡 {{ linkedCheckins('note', n.id).length }} 次</span>
            <span v-for="c in linkedCheckins('note', n.id)" :key="c.id" class="tag tag-gray">{{ c.checkin_date }}</span>
          </div>
          <div class="note-date muted">{{ fmtDate(n.created_at) }}</div>
        </div>
      </template>

      <!-- 技能 -->
      <template v-else-if="tab === 'skills'">
        <button class="btn btn-primary add-btn" @click="openSkill(null)">+ 添加技能</button>
        <div v-if="showSkillForm" class="card form-card">
          <div class="form-grid">
            <div class="field">
              <label>技能名称 *</label>
              <input v-model="skillForm.name" placeholder="例如：英语口语" />
            </div>
            <div class="field">
              <label>分类</label>
              <input v-model="skillForm.category" placeholder="语言 / 技术 / 产品" />
            </div>
            <div class="field">
              <label>当前等级</label>
              <input type="number" min="1" max="10" v-model="skillForm.level" />
            </div>
            <div class="field">
              <label>目标等级</label>
              <input type="number" min="1" max="10" v-model="skillForm.target_level" />
            </div>
          </div>
          <div class="field">
            <label>进度 %</label>
            <input type="number" min="0" max="100" v-model="skillForm.progress" />
          </div>
          <div class="field">
            <label>备注</label>
            <textarea v-model="skillForm.description" rows="2"></textarea>
          </div>
          <div class="form-actions">
            <button class="btn" @click="showSkillForm = false">取消</button>
            <button class="btn btn-primary" @click="saveSkill" :disabled="!skillForm.name.trim()">保存</button>
          </div>
        </div>
        <div v-if="skills.length === 0" class="empty">还没有技能记录，点上面添加一个吧。</div>
        <div v-for="s in skills" :key="s.id" class="card skill-card">
          <div class="skill-top">
            <div class="skill-heading">
              <div class="skill-name">{{ s.name }}</div>
              <div class="skill-level">Lv {{ s.level }} / {{ s.target_level }}</div>
            </div>
            <div class="row-actions">
              <button class="btn btn-sm" @click="openSkill(s)">编辑</button>
              <button class="btn btn-sm btn-danger" @click="remove('skills', s.id)">删</button>
            </div>
          </div>
          <div class="skill-tags" v-if="s.category"><span class="tag tag-gray">{{ s.category }}</span></div>
          <div class="progress-row">
            <div class="progress-bar"><div class="progress-fill" :style="{ width: s.progress + '%' }"></div></div>
            <span class="progress-text">{{ s.progress }}%</span>
          </div>
          <div class="skill-desc muted" v-if="s.description">{{ s.description }}</div>
          <div v-if="linkedCheckins('skill', s.id).length" class="ci-refs">
            <span class="ci-refs-label">打卡 {{ linkedCheckins('skill', s.id).length }} 次</span>
            <span v-for="c in linkedCheckins('skill', s.id)" :key="c.id" class="tag tag-gray">{{ c.checkin_date }}</span>
          </div>
          <button class="bump-btn" @click="bumpSkill(s)">+ 10% 进度</button>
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
          <div class="form-grid">
            <div class="field">
              <label>关联学习任务</label>
              <select v-model="checkinForm.task_id">
                <option value="">不关联</option>
                <option v-for="t in tasks" :key="t.id" :value="t.id">{{ t.title }}</option>
              </select>
            </div>
            <div class="field">
              <label>关联笔记</label>
              <select v-model="checkinForm.note_id">
                <option value="">不关联</option>
                <option v-for="n in notes" :key="n.id" :value="n.id">{{ n.title }}</option>
              </select>
            </div>
            <div class="field">
              <label>关联技能</label>
              <select v-model="checkinForm.skill_id">
                <option value="">不关联</option>
                <option v-for="s in skills" :key="s.id" :value="s.id">{{ s.name }}</option>
              </select>
            </div>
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
        <div v-for="c in checkins" :key="c.id" class="card checkin-card">
          <div class="ci-top">
            <div class="ci-date-wrap">
              <div class="ci-date">{{ c.checkin_date }}</div>
              <div class="ci-dur">{{ c.duration }} 分钟</div>
            </div>
            <div class="row-actions">
              <button class="btn btn-sm" @click="openCheckin(c)">编辑</button>
              <button class="btn btn-sm btn-danger" @click="remove('checkins', c.id)">删</button>
            </div>
          </div>
          <div v-if="linkedNames(c).length" class="ci-links">
            <span v-for="item in linkedNames(c)" :key="item.type" class="tag tag-gray">{{ item.type }} · {{ item.label }}</span>
          </div>
          <div v-if="c.content" class="ci-content md-body" v-html="md.render(c.content || '')"></div>
          <span v-if="c.mood" class="tag" :class="c.mood === '好' ? 'tag-green' : c.mood === '一般' ? 'tag-orange' : 'tag-red'">{{ c.mood }}</span>
        </div>
      </template>
    </template>
  </div>
</template>

<style scoped>
.tabs-wrap {
  margin-bottom: 22px;
  overflow-x: auto;
  padding-bottom: 2px;
}
.tabs { width: max-content; }

.add-btn {
  margin-bottom: 16px;
}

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

/* 笔记 */
.note-card { padding: 16px; }
.note-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.note-heading { min-width: 0; }
.note-title { font-size: 17px; font-weight: 600; letter-spacing: -0.3px; }
.note-sub { display: flex; align-items: center; gap: 8px; margin-top: 5px; font-size: 13px; }
.note-tags { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.note-content { margin-top: 12px; padding-top: 12px; border-top: 0.5px solid var(--separator); }
.note-date { font-size: 12px; margin-top: 12px; }

/* 技能 */
.skill-card { padding: 16px; }
.skill-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.skill-heading { min-width: 0; }
.skill-name { font-size: 17px; font-weight: 600; letter-spacing: -0.3px; }
.skill-level { font-size: 13px; color: var(--primary); font-weight: 600; margin-top: 4px; font-variant-numeric: tabular-nums; }
.skill-tags { margin-top: 8px; }
.skill-desc { font-size: 13px; margin-top: 10px; white-space: pre-wrap; }
.bump-btn {
  margin-top: 13px; padding: 6px 13px; border-radius: 8px;
  background: var(--btn-bg); color: var(--primary);
  border: 1px solid var(--border);
  box-shadow: var(--btn-shadow);
  font-size: 13px; font-weight: 600;
  transition: transform var(--dur-2) var(--ease), box-shadow var(--dur-2) var(--ease);
}
.bump-btn:hover { transform: translateY(-1px); box-shadow: var(--btn-shadow-hover); }
.bump-btn:active { transform: translateY(1px); box-shadow: var(--btn-shadow-active); }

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

/* 任务/笔记/技能卡片上反向显示被哪些打卡关联 */
.ci-refs { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 11px; padding-top: 10px; border-top: 0.5px solid var(--separator); }
.ci-refs-label { font-size: 12px; color: var(--text-soft); font-weight: 600; margin-right: 2px; }
.ci-refs .tag { margin-top: 0; font-size: 11px; }

@media (max-width: 560px) {
  .form-grid { grid-template-columns: 1fr; }
  .checkin-stats { gap: 8px; }
  .ci-num { font-size: 23px; }
}
</style>
