<script setup>
import { ref, computed, onMounted } from 'vue'
import api from '../api'

const projects = ref([])
const reviews = ref([])
const loading = ref(true)

const activeProjects = computed(() => projects.value.filter((p) => p.status === '进行中'))
const doneMilestonesThisWeek = computed(() => {
  const now = new Date()
  const start = new Date(now)
  start.setDate(now.getDate() - 7)
  return projects.value.reduce((sum, p) => {
    const list = p.milestones || []
    return sum + list.filter((m) => m.status === '完成' && m.completed_at && new Date(m.completed_at) >= start).length
  }, 0)
})

onMounted(async () => {
  try {
    const [p, r] = await Promise.all([api.get('/projects'), api.get('/reviews')])
    projects.value = p.data
    reviews.value = r.data.slice(0, 5)
  } finally {
    loading.value = false
  }
})

function formatDate(d) {
  if (!d) return ''
  return new Date(d).toLocaleDateString('zh-CN', { month: 'long', day: 'numeric' })
}
</script>

<template>
  <div class="page">
    <div class="page-header">
      <h1 class="page-title">概览</h1>
      <router-link to="/reviews/new" class="btn btn-primary">写复盘</router-link>
    </div>

    <div v-if="loading" class="loading">加载中...</div>

    <template v-else>
      <div class="stats">
        <div class="stat-card">
          <div class="stat-num">{{ projects.length }}</div>
          <div class="stat-label">全部项目</div>
        </div>
        <div class="stat-card">
          <div class="stat-num" style="color: var(--primary)">{{ activeProjects.length }}</div>
          <div class="stat-label">进行中</div>
        </div>
        <div class="stat-card">
          <div class="stat-num" style="color: var(--success)">{{ doneMilestonesThisWeek }}</div>
          <div class="stat-label">近 7 天完成节点</div>
        </div>
        <div class="stat-card">
          <div class="stat-num">{{ reviews.length }}</div>
          <div class="stat-label">最近复盘</div>
        </div>
      </div>

      <div class="section-title">进行中的项目</div>
      <div v-if="activeProjects.length === 0" class="card muted">还没有进行中的项目，去「项目」页加一个吧。</div>
      <router-link
        v-for="p in activeProjects"
        :key="p.id"
        :to="`/projects/${p.id}`"
        class="card project-mini"
      >
        <div class="mini-top">
          <strong>{{ p.name }}</strong>
          <span class="tag tag-orange" v-if="p.priority === '高'">高优先级</span>
        </div>
        <div class="muted mini-desc">{{ p.description || '暂无描述' }}</div>
        <div class="muted mini-date" v-if="p.target_date">目标日期：{{ p.target_date }}</div>
      </router-link>

      <div class="section-title">最近复盘</div>
      <div v-if="reviews.length === 0" class="card muted">还没有复盘记录。</div>
      <router-link v-for="r in reviews" :key="r.id" :to="`/reviews/${r.id}`" class="card review-mini">
        <div class="mini-top">
          <strong>{{ r.period_date }} 的{{ r.review_type }}复盘</strong>
          <span class="tag tag-gray">{{ formatDate(r.created_at) }}</span>
        </div>
        <div class="muted mini-desc">{{ r.summary || '（无总结）' }}</div>
      </router-link>
    </template>
  </div>
</template>

<style scoped>
.stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  margin-bottom: 28px;
}

.stat-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 18px;
  box-shadow: var(--shadow);
}

.stat-num {
  font-size: 28px;
  font-weight: 600;
  line-height: 1.2;
}

.stat-label {
  color: var(--text-soft);
  font-size: 13px;
  margin-top: 4px;
}

.section-title {
  font-size: 15px;
  font-weight: 600;
  margin: 24px 0 12px;
}

.project-mini,
.review-mini {
  display: block;
  transition: border-color 0.15s;
}

.project-mini:hover,
.review-mini:hover {
  border-color: var(--primary);
}

.mini-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.mini-desc {
  margin-top: 6px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.mini-date {
  margin-top: 4px;
  font-size: 13px;
}

@media (max-width: 640px) {
  .stats {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
