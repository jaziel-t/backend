<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import api from '../api'
import AiBrief from '../components/AiBrief.vue'
import AiAssistant from '../components/AiAssistant.vue'
import TodaySchedule from '../components/TodaySchedule.vue'
import TodayRest from '../components/TodayRest.vue'
import WeeklyGoalCard from '../components/WeeklyGoalCard.vue'

const router = useRouter()
const projects = ref([])
const reviews = ref([])
const stats = ref({})
const checkins = ref([])
const loading = ref(true)

// 加号展开菜单
const menuOpen = ref(false)
const quickActions = [
  { key: 'project', label: '新建项目', hint: '追踪一个目标', to: '/projects?new=1', color: 'blue',
    icon: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>' },
  { key: 'study', label: '新建学习', hint: '加个学习任务', to: '/study?new=task', color: 'orange',
    icon: '<path d="M4 5h16v14H4z"/><path d="M8 9h8M8 13h8"/>' },
  { key: 'log', label: '即时记录', hint: '随手记一件事', to: '/logs?new=1', color: 'purple',
    icon: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>' },
  { key: 'review', label: '写复盘', hint: '记录一下', to: '/reviews/new', color: 'green',
    icon: '<path d="M4 5h16v14H4z"/><path d="M8 9h8M8 13h8M8 17h5"/>' },
]

function runAction(action) {
  menuOpen.value = false
  router.push(action.to)
}

function onDocClick(e) {
  if (menuOpen.value && !e.target.closest('.quick-menu-wrap')) menuOpen.value = false
}
onMounted(() => document.addEventListener('click', onDocClick))
onUnmounted(() => document.removeEventListener('click', onDocClick))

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

const greeting = computed(() => {
  const h = new Date().getHours()
  if (h < 6) return '夜深了'
  if (h < 12) return '早上好'
  if (h < 18) return '下午好'
  return '晚上好'
})
const todayLabel = computed(() => new Date().toLocaleDateString('zh-CN', { month: 'long', day: 'numeric', weekday: 'long' }))

async function loadData() {
  const [p, r, st, c] = await Promise.all([
    api.get('/projects'),
    api.get('/reviews'),
    api.get('/study/stats'),
    api.get('/study/checkins', { params: { limit: 7 } }),
  ])
  projects.value = p.data
  reviews.value = r.data.slice(0, 3)
  stats.value = st.data
  checkins.value = c.data
}

onMounted(async () => {
  try {
    await loadData()
  } finally {
    loading.value = false
  }
})

async function onAiApplied() {
  try {
    await loadData()
  } catch (e) {
    // 刷新失败不影响已有数据
  }
}
</script>

<template>
  <div class="page dashboard">
    <div class="dash-header">
      <div>
        <div class="greeting">{{ greeting }}</div>
        <h1 class="dash-title">概览</h1>
        <div class="dash-date">{{ todayLabel }}</div>
      </div>
      <div class="quick-menu-wrap">
        <transition name="menu">
          <div v-if="menuOpen" class="quick-menu">
            <button v-for="a in quickActions" :key="a.key" class="quick-menu-item" @click="runAction(a)">
              <span class="qm-icon" :class="a.color">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" v-html="a.icon"></svg>
              </span>
              <span class="qm-text">
                <span class="qm-label">{{ a.label }}</span>
                <span class="qm-hint">{{ a.hint }}</span>
              </span>
              <svg class="qm-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg>
            </button>
          </div>
        </transition>
        <button class="quick-write" :class="{ open: menuOpen }" @click="menuOpen = !menuOpen" title="新建">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></svg>
        </button>
      </div>
    </div>

    <div v-if="loading" class="loading">加载中...</div>

    <template v-else>
      <div class="dash-layout">
        <AiBrief class="area-brief" />

        <div class="dash-col col-left">
          <TodayRest />
          <WeeklyGoalCard />
        </div>

        <div class="dash-col col-center">
          <TodaySchedule @changed="onAiApplied" />
          <AiAssistant @applied="onAiApplied" />
        </div>

        <div class="dash-col col-right">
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
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.dashboard { max-width: 1280px; position: relative; }

/* 背景光斑：玻璃卡片透出颜色才出效果，只在桌面显示 */
.dashboard::before {
  content: '';
  position: absolute;
  inset: -40px -20px auto -20px;
  height: 620px;
  z-index: -1;
  pointer-events: none;
  background:
    radial-gradient(ellipse 42% 55% at 18% 22%, rgba(0, 122, 255, 0.13), transparent 70%),
    radial-gradient(ellipse 38% 48% at 82% 12%, rgba(175, 82, 222, 0.11), transparent 70%),
    radial-gradient(ellipse 45% 50% at 70% 85%, rgba(52, 199, 89, 0.10), transparent 70%),
    radial-gradient(ellipse 35% 40% at 10% 88%, rgba(255, 149, 0, 0.09), transparent 70%);
  filter: blur(6px);
}

.dash-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 24px;
}

.greeting { font-size: 15px; color: var(--text-soft); font-weight: 500; }
.dash-title { margin: 2px 0 4px; font-size: 34px; font-weight: 700; letter-spacing: -0.8px; line-height: 1.15; }
.dash-date { font-size: 13px; color: var(--text-soft); }

.quick-menu-wrap { position: relative; margin-top: 6px; }

.quick-write {
  position: relative;
  z-index: 2;
  width: 42px; height: 42px; border-radius: 50%;
  background: var(--primary); color: #fff;
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 4px 12px rgba(0, 122, 255, 0.3);
  transition: transform 0.22s, background 0.2s;
  margin-left: auto;
}
.quick-write svg { width: 22px; height: 22px; transition: transform 0.25s cubic-bezier(0.32, 0.72, 0, 1); }
.quick-write.open { background: #1c1c1e; transform: rotate(90deg); }
.quick-write:active { transform: scale(0.9); }
.quick-write.open:active { transform: rotate(90deg) scale(0.9); }

.quick-menu {
  position: absolute;
  top: 50px;
  right: 0;
  width: 218px;
  background: rgba(255, 255, 255, 0.94);
  -webkit-backdrop-filter: saturate(180%) blur(20px);
  backdrop-filter: saturate(180%) blur(20px);
  border-radius: 16px;
  box-shadow: 0 8px 30px rgba(0, 0, 0, 0.16), 0 1px 3px rgba(0, 0, 0, 0.06);
  padding: 5px;
  z-index: 1;
  transform-origin: top right;
}

.quick-menu-item {
  display: flex;
  align-items: center;
  gap: 11px;
  width: 100%;
  text-align: left;
  padding: 9px 10px;
  border-radius: 11px;
  transition: background 0.14s;
}
.quick-menu-item:hover { background: rgba(118, 118, 128, 0.09); }
.quick-menu-item:active { background: rgba(118, 118, 128, 0.16); }

.qm-icon {
  flex-shrink: 0;
  width: 34px; height: 34px; border-radius: 9px;
  display: flex; align-items: center; justify-content: center;
}
.qm-icon svg { width: 18px; height: 18px; }
.qm-icon.blue { background: var(--primary-soft); color: var(--primary); }
.qm-icon.orange { background: var(--warning-soft); color: var(--warning); }
.qm-icon.green { background: var(--success-soft); color: var(--success); }
.qm-icon.purple { background: rgba(175, 82, 222, 0.13); color: #af52de; }

.qm-text { display: flex; flex-direction: column; flex: 1; min-width: 0; gap: 1px; }
.qm-label { font-size: 14px; font-weight: 600; color: var(--text); }
.qm-hint { font-size: 11px; color: var(--text-soft); }
.qm-arrow { flex-shrink: 0; width: 14px; height: 14px; color: #c7c7cc; }

.menu-enter-active { transition: opacity 0.16s ease, transform 0.2s cubic-bezier(0.32, 0.72, 0, 1); }
.menu-leave-active { transition: opacity 0.12s ease, transform 0.14s ease; }
.menu-enter-from, .menu-leave-to { opacity: 0; transform: scale(0.9) translateY(-6px); }

/* 三栏：中间放排期与 AI 助手两张大卡，两侧竖排小卡 */
.dash-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.65fr) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
.area-brief { grid-column: 1 / -1; }
.dash-col {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}
.dash-col > :deep(.widget),
.dash-col > :deep(.ai-widget) { margin-bottom: 0; }

.widget {
  background: var(--surface);
  border-radius: 20px;
  padding: 18px;
  box-shadow: var(--shadow);
  min-width: 0;
  transition: transform 0.12s, opacity 0.12s;
}
.widget:active { transform: scale(0.985); }

/* 玻璃拟态：桌面端把卡片做成半透明磨砂，透出底层光斑 */
@media (min-width: 901px) {
  .dash-layout :deep(.widget),
  .dash-layout :deep(.ai-widget) {
    background: rgba(255, 255, 255, 0.62);
    -webkit-backdrop-filter: blur(20px) saturate(170%);
    backdrop-filter: blur(20px) saturate(170%);
    border: 1px solid rgba(255, 255, 255, 0.72);
    box-shadow: 0 10px 34px rgba(0, 0, 0, 0.055), inset 0 1px 0 rgba(255, 255, 255, 0.65);
  }
  .dash-layout :deep(.ai-brief) {
    background: rgba(255, 255, 255, 0.55);
    -webkit-backdrop-filter: blur(18px) saturate(170%);
    backdrop-filter: blur(18px) saturate(170%);
    border: 1px solid rgba(255, 255, 255, 0.7);
  }
  .dash-layout :deep(.schedule-widget) { margin-bottom: 0; }
  .dash-col :deep(.widget-hero) { background: rgba(235, 244, 255, 0.66); }
  .dash-col :deep(.week-goal-widget) { background: rgba(238, 250, 242, 0.66); }
}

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

.widget-stat {
  display: flex; flex-direction: column;
  min-height: 130px;
}
.w-stat-label { font-size: 13px; font-weight: 600; color: var(--text-soft); margin-bottom: 10px; }
.w-stat-list { display: flex; flex-direction: column; gap: 9px; }
.w-stat-line { display: flex; align-items: center; gap: 7px; min-width: 0; }
.w-stat-text {
  font-size: 13px; font-weight: 500; color: var(--text);
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.w-stat-empty { font-size: 12px; color: var(--text-soft); padding-top: 4px; }
.line-dot { width: 6px; height: 6px; border-radius: 50%; display: inline-block; flex-shrink: 0; }
.dot { width: 6px; height: 6px; border-radius: 50%; display: inline-block; }
.green-dot { background: var(--success); }
.green-tint { background: linear-gradient(150deg, #fff, #f0fbf4); }

.w-empty { font-size: 13px; color: var(--text-soft); padding: 12px 0; }

.review-list { display: flex; flex-direction: column; gap: 12px; }
.review-item { display: flex; flex-direction: column; gap: 3px; padding-bottom: 10px; border-bottom: 0.5px solid var(--separator); }
.review-item:last-child { border-bottom: none; padding-bottom: 0; }
.review-date { font-size: 12px; color: var(--primary); font-weight: 600; }
.review-summary { font-size: 13px; color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.project-list { display: flex; flex-direction: column; gap: 11px; }
.project-item { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 14px; font-weight: 500; }
.project-item-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.project-item-tag { font-size: 11px; font-weight: 600; color: var(--danger); background: var(--danger-soft); padding: 2px 8px; border-radius: 10px; flex-shrink: 0; }

/* 平板与手机：回退成单列纵向排布，关掉光斑和玻璃 */
@media (max-width: 900px) {
  .dash-layout { display: flex; flex-direction: column; gap: 12px; }
  .dash-col { gap: 12px; }
  .dashboard::before { display: none; }

  /* 手机上排期和 AI 助手优先，简报始终在最前 */
  .area-brief { order: 0; }
  .col-center { order: 1; }
  .col-left { order: 2; }
  .col-right { order: 3; }
}

@media (max-width: 640px) {
  .widget { padding: 15px; border-radius: 18px; }
  .hero-num { font-size: 56px; }
  .widget-stat { min-height: 118px; }
}
</style>
