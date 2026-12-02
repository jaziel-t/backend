<script setup>
import { ref, computed, onMounted } from 'vue'
import api from '../api'

const projects = ref([])
const reviews = ref([])
const stats = ref({})
const checkins = ref([])
const skills = ref([])
const loading = ref(true)

const activeProjects = computed(() => projects.value.filter((p) => p.status === '进行中'))
const allMilestones = computed(() => projects.value.flatMap((p) => p.milestones || []))
const doneMilestones = computed(() => allMilestones.value.filter((m) => m.status === '完成').length)
const overallProgress = computed(() => {
  const total = allMilestones.value.length
  return total ? Math.round((doneMilestones.value / total) * 100) : 0
})

const doneThisWeek = computed(() => {
  const start = new Date()
  start.setDate(start.getDate() - 7)
  return allMilestones.value.filter((m) => m.status === '完成' && m.completed_at && new Date(m.completed_at) >= start).length
})

// 近 7 天打卡热力
const weekHeat = computed(() => {
  const map = new Map(checkins.value.map((c) => [c.checkin_date, c.duration]))
  const days = []
  for (let i = 6; i >= 0; i--) {
    const d = new Date()
    d.setDate(d.getDate() - i)
    const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
    days.push({ key, label: ['日', '一', '二', '三', '四', '五', '六'][d.getDay()], duration: map.get(key) || 0 })
  }
  return days
})

const topSkills = computed(() => [...skills.value].sort((a, b) => b.progress - a.progress).slice(0, 3))

const greeting = computed(() => {
  const h = new Date().getHours()
  if (h < 6) return '夜深了'
  if (h < 12) return '早上好'
  if (h < 18) return '下午好'
  return '晚上好'
})
const todayLabel = computed(() => new Date().toLocaleDateString('zh-CN', { month: 'long', day: 'numeric', weekday: 'long' }))

function ringOffset(pct) {
  const c = 2 * Math.PI * 34
  return c - (pct / 100) * c
}

onMounted(async () => {
  try {
    const [p, r, st, c, s] = await Promise.all([
      api.get('/projects'),
      api.get('/reviews'),
      api.get('/study/stats'),
      api.get('/study/checkins', { params: { limit: 7 } }),
      api.get('/study/skills'),
    ])
    projects.value = p.data
    reviews.value = r.data.slice(0, 3)
    stats.value = st.data
    checkins.value = c.data
    skills.value = s.data
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="page dashboard">
    <div class="dash-header">
      <div>
        <div class="greeting">{{ greeting }}</div>
        <h1 class="dash-title">概览</h1>
        <div class="dash-date">{{ todayLabel }}</div>
      </div>
      <router-link to="/reviews/new" class="quick-write" title="写复盘">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></svg>
      </router-link>
    </div>

    <div v-if="loading" class="loading">加载中...</div>

    <template v-else>
      <div class="widget-grid">
        <!-- 打卡主组件 -->
        <router-link to="/study" class="widget widget-hero">
          <div class="w-hero-left">
            <div class="w-label">
              <span class="w-icon orange">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2 4 14h7l-1 8 9-12h-7z"/></svg>
              </span>
              学习状态
            </div>
            <div class="hero-num">{{ stats.checkin_streak || 0 }}<span class="hero-unit">天</span></div>
            <div class="hero-sub">连续打卡中</div>
          </div>
          <div class="w-hero-right">
            <div class="heat-title">近 7 天</div>
            <div class="heat-row">
              <div v-for="(d, i) in weekHeat" :key="d.key" class="heat-cell-wrap">
                <div class="heat-cell" :class="{ active: d.duration > 0 }" :style="d.duration > 0 ? { opacity: 0.5 + Math.min(d.duration, 120) / 240 } : {}"></div>
                <span class="heat-day">{{ d.label }}</span>
              </div>
            </div>
            <div class="hero-week">本周 {{ stats.week_minutes || 0 }} 分钟</div>
          </div>
        </router-link>

        <!-- 项目进度环 -->
        <div class="widget widget-ring">
          <div class="w-label">
            <span class="w-icon blue">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>
            </span>
            项目总进度
          </div>
          <div class="ring-wrap">
            <svg class="ring" viewBox="0 0 80 80">
              <circle class="ring-bg" cx="40" cy="40" r="34" />
              <circle class="ring-fg" cx="40" cy="40" r="34" :stroke-dasharray="2 * Math.PI * 34" :stroke-dashoffset="ringOffset(overallProgress)" />
            </svg>
            <div class="ring-label">{{ overallProgress }}<span>%</span></div>
          </div>
          <div class="ring-caption">{{ doneMilestones }} / {{ allMilestones.length }} 节点完成</div>
        </div>

        <!-- 数字小组件 -->
        <div class="widget widget-stat blue-tint">
          <div class="w-stat-num">{{ projects.length }}</div>
          <div class="w-stat-label">全部项目</div>
          <div class="w-stat-foot"><span class="dot blue-dot"></span>{{ activeProjects.length }} 个进行中</div>
        </div>

        <div class="widget widget-stat green-tint">
          <div class="w-stat-num">{{ doneThisWeek }}</div>
          <div class="w-stat-label">本周完成节点</div>
          <div class="w-stat-foot"><span class="dot green-dot"></span>继续保持</div>
        </div>

        <div class="widget widget-stat purple-tint">
          <div class="w-stat-num">{{ stats.note_total || 0 }}</div>
          <div class="w-stat-label">学习笔记</div>
          <div class="w-stat-foot"><span class="dot purple-dot"></span>知识在积累</div>
        </div>

        <div class="widget widget-stat orange-tint">
          <div class="w-stat-num">{{ stats.task_in_progress || 0 }}</div>
          <div class="w-stat-label">在学任务</div>
          <div class="w-stat-foot"><span class="dot orange-dot"></span>共 {{ stats.task_total || 0 }} 个任务</div>
        </div>

        <!-- 技能进度 -->
        <router-link to="/study" class="widget widget-skills">
          <div class="w-label">
            <span class="w-icon purple">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 2 2.9 6.3 6.9.8-5 4.7 1.3 6.8L12 17.6 5.9 20.6 7.2 13.8l-5-4.7 6.9-.8z"/></svg>
            </span>
            技能进度
          </div>
          <div v-if="topSkills.length === 0" class="w-empty">还没有技能记录</div>
          <div v-else class="skill-list">
            <div v-for="s in topSkills" :key="s.id" class="skill-item">
              <div class="skill-item-top">
                <span class="skill-item-name">{{ s.name }}</span>
                <span class="skill-item-pct">{{ s.progress }}%</span>
              </div>
              <div class="progress-bar"><div class="progress-fill" :style="{ width: s.progress + '%' }"></div></div>
            </div>
          </div>
        </router-link>

        <!-- 最近复盘 -->
        <router-link to="/reviews" class="widget widget-reviews">
          <div class="w-label">
            <span class="w-icon green">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h16v14H4z"/><path d="M8 9h8M8 13h8M8 17h5"/></svg>
            </span>
            最近复盘
          </div>
          <div v-if="reviews.length === 0" class="w-empty">还没有复盘记录</div>
          <div v-else class="review-list">
            <div v-for="r in reviews" :key="r.id" class="review-item">
              <span class="review-date">{{ r.period_date }} · {{ r.review_type }}</span>
              <span class="review-summary">{{ r.summary || '（无总结）' }}</span>
            </div>
          </div>
        </router-link>

        <!-- 进行中项目 -->
        <router-link to="/projects" class="widget widget-projects">
          <div class="w-label">
            <span class="w-icon orange">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>
            </span>
            进行中的项目
          </div>
          <div v-if="activeProjects.length === 0" class="w-empty">暂无进行中的项目</div>
          <div v-else class="project-list">
            <div v-for="p in activeProjects" :key="p.id" class="project-item">
              <span class="project-item-name">{{ p.name }}</span>
              <span class="project-item-tag" v-if="p.priority === '高'">高</span>
            </div>
          </div>
        </router-link>
      </div>
    </template>
  </div>
</template>

<style scoped>
.dashboard { max-width: 820px; }

.dash-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 24px;
}

.greeting { font-size: 15px; color: var(--text-soft); font-weight: 500; }
.dash-title { margin: 2px 0 4px; font-size: 34px; font-weight: 700; letter-spacing: -0.8px; line-height: 1.15; }
.dash-date { font-size: 13px; color: var(--text-soft); }

.quick-write {
  width: 42px; height: 42px; border-radius: 50%;
  background: var(--primary); color: #fff;
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 4px 12px rgba(0, 122, 255, 0.3);
  transition: transform 0.12s, opacity 0.12s;
  margin-top: 6px;
}
.quick-write:active { transform: scale(0.9); opacity: 0.8; }
.quick-write svg { width: 22px; height: 22px; }

.widget-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px;
}

.widget {
  background: var(--surface);
  border-radius: 20px;
  padding: 18px;
  box-shadow: var(--shadow);
  min-width: 0;
  transition: transform 0.12s, opacity 0.12s;
}
.widget:active { transform: scale(0.985); }

.w-label {
  display: flex; align-items: center; gap: 8px;
  font-size: 13px; font-weight: 600; color: var(--text-soft);
  margin-bottom: 14px;
}

.w-icon {
  width: 25px; height: 25px; border-radius: 7px;
  display: flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.w-icon svg { width: 15px; height: 15px; }
.w-icon.blue { background: var(--primary-soft); color: var(--primary); }
.w-icon.orange { background: var(--warning-soft); color: var(--warning); }
.w-icon.green { background: var(--success-soft); color: var(--success); }
.w-icon.purple { background: rgba(175, 82, 222, 0.13); color: #af52de; }

.widget-hero {
  grid-column: span 2;
  grid-row: span 2;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  background: linear-gradient(145deg, #ffffff, #f7f9ff);
}
.w-hero-left { flex: 1; }
.hero-num {
  font-size: 64px; font-weight: 700; line-height: 1;
  letter-spacing: -3px; color: var(--text); margin-top: 6px;
  font-variant-numeric: tabular-nums;
}
.hero-unit { font-size: 22px; font-weight: 600; color: var(--text-soft); margin-left: 6px; letter-spacing: 0; }
.hero-sub { font-size: 14px; color: var(--text-soft); margin-top: 8px; font-weight: 500; }
.w-hero-right { margin-top: 20px; }
.heat-title { font-size: 12px; color: var(--text-soft); margin-bottom: 10px; font-weight: 600; }
.heat-row { display: flex; gap: 6px; }
.heat-cell-wrap { display: flex; flex-direction: column; align-items: center; gap: 6px; flex: 1; }
.heat-cell {
  width: 100%; aspect-ratio: 1; max-width: 26px;
  border-radius: 7px; background: rgba(118, 118, 128, 0.12);
}
.heat-cell.active { background: var(--warning); }
.heat-day { font-size: 10px; color: var(--text-soft); }
.hero-week { font-size: 13px; color: var(--text-soft); margin-top: 14px; font-weight: 500; }

.widget-ring {
  grid-column: span 2;
  display: flex; flex-direction: column; align-items: center; text-align: center;
}
.widget-ring .w-label { align-self: flex-start; }
.ring-wrap { position: relative; width: 110px; height: 110px; margin: 2px 0; }
.ring { width: 100%; height: 100%; transform: rotate(-90deg); }
.ring-bg { fill: none; stroke: rgba(118, 118, 128, 0.13); stroke-width: 8; }
.ring-fg { fill: none; stroke: var(--primary); stroke-width: 8; stroke-linecap: round; transition: stroke-dashoffset 0.6s cubic-bezier(0.32, 0.72, 0, 1); }
.ring-label {
  position: absolute; inset: 0;
  display: flex; align-items: center; justify-content: center;
  font-size: 28px; font-weight: 700; letter-spacing: -1px;
  font-variant-numeric: tabular-nums;
}
.ring-label span { font-size: 14px; font-weight: 600; color: var(--text-soft); margin-left: 1px; }
.ring-caption { font-size: 12px; color: var(--text-soft); font-weight: 500; }

.widget-stat {
  grid-column: span 1;
  display: flex; flex-direction: column; justify-content: space-between;
  min-height: 130px;
}
.w-stat-num { font-size: 40px; font-weight: 700; line-height: 1; letter-spacing: -1.5px; font-variant-numeric: tabular-nums; }
.w-stat-label { font-size: 13px; font-weight: 600; color: var(--text-soft); margin-top: 8px; }
.w-stat-foot { font-size: 11px; color: var(--text-soft); margin-top: 12px; display: flex; align-items: center; gap: 5px; }
.dot { width: 6px; height: 6px; border-radius: 50%; display: inline-block; }
.blue-dot { background: var(--primary); }
.green-dot { background: var(--success); }
.purple-dot { background: #af52de; }
.orange-dot { background: var(--warning); }
.blue-tint { background: linear-gradient(150deg, #fff, #f0f6ff); }
.green-tint { background: linear-gradient(150deg, #fff, #f0fbf4); }
.purple-tint { background: linear-gradient(150deg, #fff, #f9f2fd); }
.orange-tint { background: linear-gradient(150deg, #fff, #fff8f0); }

.widget-skills,
.widget-reviews,
.widget-projects { grid-column: span 2; }
.w-empty { font-size: 13px; color: var(--text-soft); padding: 12px 0; }

.skill-list { display: flex; flex-direction: column; gap: 14px; }
.skill-item-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 7px; }
.skill-item-name { font-size: 14px; font-weight: 500; }
.skill-item-pct { font-size: 13px; font-weight: 600; color: var(--primary); font-variant-numeric: tabular-nums; }
.skill-item .progress-bar { height: 6px; }

.review-list { display: flex; flex-direction: column; gap: 12px; }
.review-item { display: flex; flex-direction: column; gap: 3px; padding-bottom: 10px; border-bottom: 0.5px solid var(--separator); }
.review-item:last-child { border-bottom: none; padding-bottom: 0; }
.review-date { font-size: 12px; color: var(--primary); font-weight: 600; }
.review-summary { font-size: 13px; color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.project-list { display: flex; flex-direction: column; gap: 11px; }
.project-item { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 14px; font-weight: 500; }
.project-item-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.project-item-tag { font-size: 11px; font-weight: 600; color: var(--danger); background: var(--danger-soft); padding: 2px 8px; border-radius: 10px; flex-shrink: 0; }

@media (max-width: 640px) {
  .widget-grid { grid-template-columns: repeat(2, 1fr); gap: 11px; }
  .widget { padding: 15px; border-radius: 18px; }
  .widget-hero { grid-column: span 2; grid-row: auto; }
  .widget-ring { grid-column: span 2; }
  .widget-skills,
  .widget-reviews,
  .widget-projects { grid-column: span 2; }
  .hero-num { font-size: 56px; }
  .w-stat-num { font-size: 34px; }
}
</style>
