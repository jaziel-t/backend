<script setup>
import { ref, computed, onMounted } from 'vue'
import api from '../api'

const projects = ref([])
const loading = ref(true)
const showForm = ref(false)
const editing = ref(null)
const form = ref({ name: '', description: '', status: '规划中', priority: '中', start_date: '', target_date: '' })
const filter = ref('全部')

const filtered = computed(() => {
  if (filter.value === '全部') return projects.value
  return projects.value.filter((p) => p.status === filter.value)
})

function progress(p) {
  const list = p.milestones || []
  if (!list.length) return 0
  return Math.round((list.filter((m) => m.status === '完成').length / list.length) * 100)
}

function statusClass(s) {
  return { '进行中': 'tag-orange', '完成': 'tag-green', '规划中': 'tag-gray', '暂停': 'tag-red' }[s] || 'tag-gray'
}

function priorityClass(p) {
  return { '高': 'tag-red', '中': 'tag-orange', '低': 'tag-gray' }[p] || 'tag-gray'
}

async function load() {
  loading.value = true
  try {
    const { data } = await api.get('/projects')
    projects.value = data
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  form.value = { name: '', description: '', status: '规划中', priority: '中', start_date: '', target_date: '' }
  showForm.value = true
}

function openEdit(p) {
  editing.value = p.id
  form.value = {
    name: p.name,
    description: p.description || '',
    status: p.status,
    priority: p.priority,
    start_date: p.start_date || '',
    target_date: p.target_date || '',
  }
  showForm.value = true
}

async function save() {
  const payload = { ...form.value }
  for (const k of ['start_date', 'target_date']) {
    if (!payload[k]) payload[k] = null
  }
  if (editing.value) {
    await api.put(`/projects/${editing.value}`, payload)
  } else {
    await api.post('/projects', payload)
  }
  showForm.value = false
  await load()
}

async function remove(p) {
  if (!confirm(`确定删除项目「${p.name}」吗？里面的节点也会一起删掉。`)) return
  await api.delete(`/projects/${p.id}`)
  await load()
}

onMounted(load)
</script>

<template>
  <div class="page">
    <div class="page-header">
      <h1 class="page-title">项目</h1>
      <button class="btn btn-primary" @click="openCreate">+ 新建项目</button>
    </div>

    <div v-if="showForm" class="card">
      <div class="form-title">{{ editing ? '编辑项目' : '新建项目' }}</div>
      <div class="form-grid">
        <div class="field">
          <label>项目名称 *</label>
          <input v-model="form.name" placeholder="例如：面试作品集网站" />
        </div>
        <div class="field">
          <label>状态</label>
          <select v-model="form.status">
            <option>规划中</option><option>进行中</option><option>暂停</option><option>完成</option><option>归档</option>
          </select>
        </div>
        <div class="field">
          <label>优先级</label>
          <select v-model="form.priority">
            <option>高</option><option>中</option><option>低</option>
          </select>
        </div>
        <div class="field">
          <label>开始日期</label>
          <input type="date" v-model="form.start_date" />
        </div>
        <div class="field">
          <label>目标日期</label>
          <input type="date" v-model="form.target_date" />
        </div>
      </div>
      <div class="field">
        <label>描述</label>
        <textarea v-model="form.description" placeholder="简单说说这个项目要做什么"></textarea>
      </div>
      <div class="form-actions">
        <button class="btn" @click="showForm = false">取消</button>
        <button class="btn btn-primary" @click="save" :disabled="!form.name.trim()">保存</button>
      </div>
    </div>

    <div class="filters">
      <button
        v-for="f in ['全部', '规划中', '进行中', '暂停', '完成']"
        :key="f"
        class="filter-btn"
        :class="{ active: filter === f }"
        @click="filter = f"
      >{{ f }}</button>
    </div>

    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="filtered.length === 0" class="empty">这里还没有项目，点右上角新建一个吧。</div>

    <div v-for="p in filtered" :key="p.id" class="card project-card">
      <div class="card-top">
        <router-link :to="`/projects/${p.id}`" class="project-name">{{ p.name }}</router-link>
        <div class="card-actions">
          <button class="btn btn-sm" @click="openEdit(p)">编辑</button>
          <button class="btn btn-sm btn-danger" @click="remove(p)">删除</button>
        </div>
      </div>
      <div class="tags">
        <span class="tag" :class="statusClass(p.status)">{{ p.status }}</span>
        <span class="tag" :class="priorityClass(p.priority)">{{ p.priority }}优先级</span>
        <span class="tag tag-gray" v-if="p.target_date">目标 {{ p.target_date }}</span>
      </div>
      <div class="muted desc">{{ p.description || '暂无描述' }}</div>
      <div class="progress-row">
        <div class="progress-bar"><div class="progress-fill" :style="{ width: progress(p) + '%' }"></div></div>
        <span class="progress-text">{{ progress(p) }}%</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.form-title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 16px;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 16px;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.filters {
  display: flex;
  gap: 6px;
  margin-bottom: 16px;
  overflow-x: auto;
}

.filter-btn {
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text-soft);
  border-radius: 20px;
  padding: 5px 14px;
  white-space: nowrap;
}

.filter-btn.active {
  background: var(--primary);
  border-color: var(--primary);
  color: #fff;
}

.card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.project-name {
  font-size: 16px;
  font-weight: 600;
}

.project-name:hover {
  color: var(--primary);
}

.card-actions {
  display: flex;
  gap: 6px;
  flex-shrink: 0;
}

.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.desc {
  margin-top: 8px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.progress-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 12px;
}

.progress-bar {
  flex: 1;
  height: 6px;
  background: var(--bg);
  border-radius: 20px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: var(--primary);
  border-radius: 20px;
  transition: width 0.2s;
}

.progress-text {
  font-size: 12px;
  color: var(--text-soft);
  width: 36px;
  text-align: right;
}

@media (max-width: 560px) {
  .form-grid {
    grid-template-columns: 1fr;
  }
}
</style>
