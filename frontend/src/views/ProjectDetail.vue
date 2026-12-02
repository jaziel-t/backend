<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import api from '../api'
import MilestoneItem from '../components/MilestoneItem.vue'

const route = useRoute()
const router = useRouter()
const project = ref(null)
const loading = ref(true)
const showMilestoneForm = ref(false)
const milestoneForm = ref({ title: '', description: '', due_date: '', status: '待办' })

const progress = computed(() => {
  const list = project.value?.milestones || []
  if (!list.length) return 0
  return Math.round((list.filter((m) => m.status === '完成').length / list.length) * 100)
})

const sortedMilestones = computed(() => {
  const list = project.value?.milestones || []
  return [...list].sort((a, b) => {
    if (a.status === '完成' && b.status !== '完成') return 1
    if (a.status !== '完成' && b.status === '完成') return -1
    return a.sort_order - b.sort_order
  })
})

async function load() {
  loading.value = true
  try {
    const { data } = await api.get(`/projects/${route.params.id}`)
    project.value = data
  } catch (e) {
    if (e.response?.status === 404) router.push('/projects')
  } finally {
    loading.value = false
  }
}

async function addMilestone() {
  await api.post(`/projects/${route.params.id}/milestones`, {
    ...milestoneForm.value,
    due_date: milestoneForm.value.due_date || null,
  })
  milestoneForm.value = { title: '', description: '', due_date: '', status: '待办' }
  showMilestoneForm.value = false
  await load()
}

async function removeProject() {
  if (!confirm(`确定删除项目「${project.value.name}」吗？`)) return
  await api.delete(`/projects/${route.params.id}`)
  router.push('/projects')
}

onMounted(load)
</script>

<template>
  <div class="page">
    <div v-if="loading" class="loading">加载中...</div>

    <template v-else-if="project">
      <div class="page-header detail-header">
        <div class="header-left">
          <router-link to="/projects" class="back-link">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m15 6-6 6 6 6"/></svg>
            项目
          </router-link>
          <h1 class="page-title">{{ project.name }}</h1>
        </div>
        <button class="btn btn-sm btn-danger" @click="removeProject">删除</button>
      </div>

      <div class="card progress-card">
        <div class="info-row">
          <span class="tag tag-gray">{{ project.status }}</span>
          <span class="tag tag-gray">{{ project.priority }}优先级</span>
          <span class="muted" v-if="project.start_date">开始 {{ project.start_date }}</span>
          <span class="muted" v-if="project.target_date">目标 {{ project.target_date }}</span>
        </div>
        <p v-if="project.description" class="desc">{{ project.description }}</p>
        <div class="progress-head">
          <span class="progress-label">整体进度</span>
          <span class="progress-pct">{{ progress }}%</span>
        </div>
        <div class="progress-bar"><div class="progress-fill" :style="{ width: progress + '%' }"></div></div>
        <div class="muted progress-hint">已完成 {{ project.milestones.filter(m => m.status === '完成').length }} / {{ project.milestones.length }} 个节点</div>
      </div>

      <div class="section-title">
        进度节点
        <button class="btn btn-sm btn-primary" @click="showMilestoneForm = !showMilestoneForm">
          {{ showMilestoneForm ? '收起' : '+ 添加' }}
        </button>
      </div>

      <div v-if="showMilestoneForm" class="card form-card">
        <div class="field">
          <label>节点标题 *</label>
          <input v-model="milestoneForm.title" placeholder="例如：完成 PRD 初稿" @keyup.enter="addMilestone" />
        </div>
        <div class="edit-row">
          <div class="field">
            <label>预计日期</label>
            <input type="date" v-model="milestoneForm.due_date" />
          </div>
          <div class="field">
            <label>状态</label>
            <select v-model="milestoneForm.status">
              <option>待办</option><option>进行中</option><option>完成</option><option>跳过</option>
            </select>
          </div>
        </div>
        <div class="field">
          <label>说明（支持 Markdown，可选）</label>
          <textarea v-model="milestoneForm.description" rows="3"></textarea>
        </div>
        <div class="edit-actions">
          <button class="btn btn-primary" @click="addMilestone" :disabled="!milestoneForm.title.trim()">添加</button>
        </div>
      </div>

      <div v-if="sortedMilestones.length === 0" class="empty">还没有进度节点，添加一个开始追踪吧。</div>
      <MilestoneItem
        v-for="m in sortedMilestones"
        :key="m.id"
        :milestone="m"
        :project-id="project.id"
        @changed="load"
        @deleted="load"
      />
    </template>
  </div>
</template>

<style scoped>
.detail-header {
  align-items: flex-end;
}

.header-left {
  min-width: 0;
}

.back-link {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  color: var(--primary);
  font-size: 14px;
  font-weight: 500;
  margin-bottom: 6px;
}

.back-link svg {
  width: 17px;
  height: 17px;
}

.page-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.info-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.desc {
  color: var(--text-soft);
  margin: 12px 0 0;
  white-space: pre-wrap;
  font-size: 14px;
}

.progress-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-top: 18px;
  margin-bottom: 8px;
}

.progress-label {
  font-size: 14px;
  font-weight: 600;
}

.progress-pct {
  font-size: 22px;
  font-weight: 700;
  color: var(--primary);
  letter-spacing: -0.5px;
  font-variant-numeric: tabular-nums;
}

.progress-hint {
  font-size: 12px;
  margin-top: 9px;
}

.section-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.4px;
  margin: 26px 0 12px;
  padding-left: 2px;
}

.form-card {
  animation: rise 0.22s ease;
}

@keyframes rise {
  from { opacity: 0; transform: translateY(-6px); }
  to { opacity: 1; transform: translateY(0); }
}

.edit-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.edit-actions {
  display: flex;
  justify-content: flex-end;
}

@media (max-width: 560px) {
  .edit-row {
    grid-template-columns: 1fr;
  }
}
</style>
