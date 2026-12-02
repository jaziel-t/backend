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
      <router-link to="/reviews/new" class="btn btn-primary write-btn">写复盘</router-link>
    </div>

    <div v-if="loading" class="loading">加载中...</div>

    <template v-else>
      <div class="stats">
        <div class="stat-card">
          <div class="stat-icon blue">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7h18M3 12h18M3 17h12"/></svg>
          </div>
          <div class="stat-num">{{ projects.length }}</div>
          <div class="stat-label">全部项目</div>
        </div>
        <div class="stat-card">
          <div class="stat-icon orange">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>
          </div>
          <div class="stat-num">{{ activeProjects.length }}</div>
          <div class="stat-label">进行中</div>
        </div>
        <div class="stat-card">
          <div class="stat-icon green">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>
          </div>
          <div class="stat-num">{{ doneMilestonesThisWeek }}</div>
          <div class="stat-label">近 7 天完成</div>
        </div>
        <div class="stat-card">
          <div class="stat-icon purple">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h16v14H4z"/><path d="M8 9h8M8 13h8M8 17h5"/></svg>
          </div>
          <div class="stat-num">{{ reviews.length }}</div>
          <div class="stat-label">最近复盘</div>
        </div>
      </div>

      <div class="section-title">进行中的项目</div>
      <div v-if="activeProjects.length === 0" class="card muted empty-inline">还没有进行中的项目，去「项目」页加一个吧。</div>
      <router-link
        v-for="p in activeProjects"
        :key="p.id"
        :to="`/projects/${p.id}`"
        class="card list-row"
      >
        <div class="row-icon" :style="{ background: p.priority === '高' ? 'var(--danger-soft)' : 'var(--primary-soft)', color: p.priority === '高' ? 'var(--danger)' : 'var(--primary)' }">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>
        </div>
        <div class="row-body">
          <div class="row-top">
            <strong class="row-title">{{ p.name }}</strong>
            <span class="tag tag-red" v-if="p.priority === '高'">高优先级</span>
          </div>
          <div class="muted row-desc">{{ p.description || '暂无描述' }}</div>
          <div class="muted row-date" v-if="p.target_date">目标日期 {{ p.target_date }}</div>
        </div>
        <svg class="chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg>
      </router-link>

      <div class="section-title">最近复盘</div>
      <div v-if="reviews.length === 0" class="card muted empty-inline">还没有复盘记录。</div>
      <router-link v-for="r in reviews" :key="r.id" :to="`/reviews/${r.id}`" class="card list-row">
        <div class="row-icon purple">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h16v14H4z"/><path d="M8 9h8M8 13h8M8 17h5"/></svg>
        </div>
        <div class="row-body">
          <div class="row-top">
            <strong class="row-title">{{ r.period_date }} 的{{ r.review_type }}复盘</strong>
            <span class="tag tag-gray">{{ formatDate(r.created_at) }}</span>
          </div>
          <div class="muted row-desc">{{ r.summary || '（无总结）' }}</div>
        </div>
        <svg class="chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg>
      </router-link>
    </template>
  </div>
</template>

<style scoped>
.write-btn {
  margin-bottom: 3px;
}

.stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  margin-bottom: 26px;
}

.stat-card {
  background: var(--surface);
  border-radius: var(--radius);
  padding: 15px 14px;
  box-shadow: var(--shadow);
}

.stat-icon {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 12px;
}

.stat-icon svg {
  width: 19px;
  height: 19px;
}

.stat-icon.blue { background: var(--primary-soft); color: var(--primary); }
.stat-icon.orange { background: var(--warning-soft); color: var(--warning); }
.stat-icon.green { background: var(--success-soft); color: var(--success); }
.stat-icon.purple { background: rgba(175, 82, 222, 0.13); color: #af52de; }

.stat-num {
  font-size: 27px;
  font-weight: 700;
  line-height: 1;
  letter-spacing: -0.5px;
}

.stat-label {
  color: var(--text-soft);
  font-size: 12px;
  margin-top: 6px;
  font-weight: 500;
}

.section-title {
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.4px;
  margin: 26px 0 12px;
  padding-left: 2px;
}

.list-row {
  display: flex;
  align-items: center;
  gap: 13px;
  transition: transform 0.12s, opacity 0.12s;
}

.list-row:active {
  transform: scale(0.985);
  opacity: 0.75;
}

.row-icon {
  flex-shrink: 0;
  width: 40px;
  height: 40px;
  border-radius: 11px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--primary-soft);
  color: var(--primary);
}

.row-icon.purple {
  background: rgba(175, 82, 222, 0.13);
  color: #af52de;
}

.row-icon svg {
  width: 21px;
  height: 21px;
}

.row-body {
  flex: 1;
  min-width: 0;
}

.row-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.row-title {
  font-size: 15px;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row-desc {
  margin-top: 3px;
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row-date {
  margin-top: 4px;
  font-size: 12px;
}

.chevron {
  flex-shrink: 0;
  width: 16px;
  height: 16px;
  color: #c7c7cc;
}

.empty-inline {
  font-size: 14px;
  text-align: center;
  padding: 24px 16px;
}

@media (max-width: 640px) {
  .stats {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
