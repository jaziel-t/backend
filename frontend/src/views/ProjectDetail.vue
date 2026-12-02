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
      <div class="page-header">
        <div>
          <router-link to="/projects" class="back-link">← 返回项目列表</router-link>
          <h1 class="page-title">{{ project.name }}</h1>
        </div>
        <button class="btn btn-sm btn-danger" @click="removeProject">删除项目</button>
      </div>

      <div class="card">
        <div class="info-row">
          <span class="tag tag-gray">{{ project.status }}</span>
          <span class="tag tag-gray">{{ project.priority }}优先级</span>
          <span class="muted" v-if="project.start_date">开始 {{ project.start_date }}</span>
          <span class="muted" v-if="project.target_date">目标 {{ project.target_date }}</span>
        </div>
        <p v-if="project.description" class="desc">{{ project.description }}</p>
        <div class="progress-row">
          <div class="progress-bar"><div class="progress-fill" :style="{ width: progress + '%' }"></div></div>
          <span class="progress-text">{{ progress }}%</span>
        </div>
        <div class="muted progress-hint">已完成 {{ project.milestones.filter(m => m.status === '完成').length }} / {{ project.milestones.length }} 个节点</div>
      </div>

      <div class="section-title">
        进度节点
        <button class="btn btn-sm btn-primary" @click="showMilestoneForm = !showMilestoneForm">
          {{ showMilestoneForm ? '收起' : '+ 添加节点' }}
        </button>
      </div>

      <div v-if="showMilestoneForm" class="card">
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
.back-link {
  display: inline-block;
  color: var(--text-soft);
  font-size: 13px;
  margin-bottom: 4px;
}

.back-link:hover {
  color: var(--primary);
}

.info-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  font-size: 13px;
}

.desc {
  color: var(--text-soft);
  margin: 10px 0 0;
  white-space: pre-wrap;
}

.progress-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 14px;
}

.progress-bar {
  flex: 1;
  height: 8px;
  background: var(--bg);
  border-radius: 20px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: var(--success);
  border-radius: 20px;
  transition: width 0.2s;
}

.progress-text {
  font-size: 13px;
  color: var(--text-soft);
  width: 36px;
  text-align: right;
}

.progress-hint {
  font-size: 12px;
  margin-top: 6px;
}

.section-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 15px;
  font-weight: 600;
  margin: 24px 0 12px;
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
