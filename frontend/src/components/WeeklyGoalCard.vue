<script setup>
import { ref, computed, onMounted } from 'vue'
import api from '../api'

function localDateKey(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
function mondayOf(d) {
  const x = new Date(d)
  const day = x.getDay()
  x.setDate(x.getDate() + (day === 0 ? -6 : 1 - day))
  return localDateKey(x)
}

const weekStart = mondayOf(new Date())
const goals = ref([])
const loading = ref(true)
const error = ref('')
const doneCount = computed(() => goals.value.filter((g) => g.status === '完成').length)

const pickerOpen = ref(false)
const pickerLoading = ref(false)
const pickerBusy = ref(false)
const pickerError = ref('')
const candidates = ref({ projects: [], tasks: [] })

async function load() {
  loading.value = true
  error.value = ''
  try {
    const { data } = await api.get('/goals', { params: { week_start: weekStart } })
    goals.value = data
  } catch {
    error.value = '目标加载失败，稍后再试'
  } finally {
    loading.value = false
  }
}

async function openPicker() {
  pickerOpen.value = true
  pickerError.value = ''
  pickerLoading.value = true
  candidates.value = { projects: [], tasks: [] }
  try {
    const [p, t] = await Promise.all([
      api.get('/projects'),
      api.get('/study/tasks'),
    ])
    candidates.value = {
      projects: p.data.filter((x) => x.status === '进行中' || x.status === '规划中'),
      tasks: t.data.filter((x) => x.status !== '完成'),
    }
  } catch {
    pickerError.value = '候选加载失败，关掉重试'
  } finally {
    pickerLoading.value = false
  }
}

function closePicker() {
  if (pickerBusy.value) return
  pickerOpen.value = false
}

async function addGoal(kind, item) {
  if (pickerBusy.value) return
  pickerBusy.value = true
  pickerError.value = ''
  try {
    const { data } = await api.post('/goals', {
      week_start: weekStart,
      source_type: kind === 'project' ? 'project' : 'study_task',
      source_id: item.id,
      title: kind === 'project' ? item.name : item.title,
      status: '待办',
      sort_order: goals.value.length,
    })
    goals.value.push(data)
    pickerOpen.value = false
  } catch {
    pickerError.value = '添加失败，稍后再试'
  } finally {
    pickerBusy.value = false
  }
}

async function toggleGoal(goal) {
  const next = goal.status === '完成' ? '待办' : '完成'
  const backup = goal.status
  goal.status = next
  try {
    const { data } = await api.put(`/goals/${goal.id}`, { status: next })
    Object.assign(goal, data)
  } catch {
    goal.status = backup
    error.value = '更新失败，已恢复'
  }
}

async function removeGoal(goal) {
  if (!confirm(`从本周目标里移除「${goal.title}」？`)) return
  const backup = goals.value.slice()
  goals.value = goals.value.filter((x) => x.id !== goal.id)
  try {
    await api.delete(`/goals/${goal.id}`)
  } catch {
    goals.value = backup
    error.value = '删除失败，已恢复'
  }
}

onMounted(load)
</script>

<template>
  <div class="widget week-goal-widget">
    <div class="goal-head">
      <div class="w-stat-label">本周目标 <span v-if="goals.length" class="goal-count">{{ doneCount }}/{{ goals.length }}</span></div>
      <button class="goal-add" @click="openPicker" title="添加本周目标" aria-label="添加本周目标">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>
      </button>
    </div>
    <div v-if="error" class="goal-error">{{ error }}</div>
    <div v-if="loading" class="goal-empty">加载中...</div>
    <div v-else-if="goals.length === 0" class="goal-empty">点右上角 +，从项目或学习里挑</div>
    <div v-else class="goal-list">
      <div v-for="g in goals" :key="g.id" class="goal-item" :class="{ done: g.status === '完成' }">
        <button class="goal-check" :class="{ checked: g.status === '完成' }" @click="toggleGoal(g)" aria-label="切换完成状态">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5L20 7"/></svg>
        </button>
        <span class="goal-title">{{ g.title }}</span>
        <span class="goal-badge" :class="g.source_type">{{ g.source_type === 'project' ? '项目' : '学习' }}</span>
        <button class="goal-del" @click="removeGoal(g)" aria-label="移除">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18"/></svg>
        </button>
      </div>
    </div>

    <Teleport to="body">
      <transition name="modal">
        <div v-if="pickerOpen" class="picker-mask" @click.self="closePicker">
        <div class="picker-sheet dialog" role="dialog" aria-modal="true" aria-label="添加本周目标">
          <div class="picker-head">
            <div>
              <div class="picker-title">添加本周目标</div>
              <div class="picker-sub">从项目 / 学习任务里选，可多选，下次点开继续加</div>
            </div>
            <button class="picker-close" @click="closePicker" aria-label="关闭">×</button>
          </div>
          <div class="picker-body">
            <div v-if="pickerLoading" class="picker-loading">加载中...</div>
            <template v-else>
              <div v-if="pickerError" class="picker-error">{{ pickerError }}</div>
              <div class="picker-group">
                <div class="picker-group-title">项目 <span>{{ candidates.projects.length }}</span></div>
                <button
                  v-for="p in candidates.projects" :key="p.id"
                  class="picker-item" :disabled="pickerBusy"
                  @click="addGoal('project', p)"
                >
                  <span class="picker-dot project"></span>
                  <span class="picker-item-name">{{ p.name }}</span>
                  <span class="picker-badge">项目</span>
                </button>
                <div v-if="!candidates.projects.length" class="picker-empty">暂无可选项目</div>
              </div>
              <div class="picker-group">
                <div class="picker-group-title">学习任务 <span>{{ candidates.tasks.length }}</span></div>
                <button
                  v-for="t in candidates.tasks" :key="t.id"
                  class="picker-item" :disabled="pickerBusy"
                  @click="addGoal('study_task', t)"
                >
                  <span class="picker-dot task"></span>
                  <span class="picker-item-name">{{ t.title }}</span>
                  <span class="picker-badge">学习</span>
                </button>
                <div v-if="!candidates.tasks.length" class="picker-empty">暂无未完成学习任务</div>
              </div>
            </template>
          </div>
          <div class="picker-foot">
            <button class="picker-cancel" :disabled="pickerBusy" @click="closePicker">完成</button>
          </div>
        </div>
        </div>
      </transition>
    </Teleport>
  </div>
</template>

<style scoped>
/* Dashboard 的 .widget 是 scoped，子组件继承不到，这里复制一份 */
.week-goal-widget {
  grid-column: span 1;
  display: flex; flex-direction: column;
  min-height: 146px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg); padding: 18px;
  box-shadow: var(--shadow-xs); min-width: 0;
}
.goal-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
.w-stat-label { font-size: 13px; font-weight: 600; color: var(--text-soft); }
.goal-count { color: var(--success); margin-left: 4px; font-variant-numeric: tabular-nums; }
.goal-add {
  flex-shrink: 0; width: 24px; height: 24px; border-radius: var(--radius-xs);
  background: var(--btn-bg); color: var(--text-soft);
  border: 1px solid var(--border);
  display: flex; align-items: center; justify-content: center;
  box-shadow: var(--btn-shadow);
  transition: transform var(--dur-2) var(--ease), box-shadow var(--dur-2) var(--ease);
}
.goal-add svg { width: 14px; height: 14px; }
.goal-add:hover { transform: translateY(-1px); box-shadow: var(--btn-shadow-hover); }
.goal-add:active { transform: translateY(1px); box-shadow: var(--btn-shadow-active); }
.goal-error { font-size: 11px; color: var(--danger); margin-top: 5px; }
.goal-empty { font-size: 12px; color: var(--text-soft); padding-top: 12px; line-height: 1.4; }
.goal-list { display: flex; flex-direction: column; gap: 8px; margin-top: 10px; }
.goal-item { display: flex; align-items: center; gap: 7px; min-width: 0; }
.goal-check {
  flex-shrink: 0; width: 17px; height: 17px; border-radius: 5px;
  border: 1.5px solid var(--check-border); color: var(--on-primary);
  display: flex; align-items: center; justify-content: center;
  transition: background var(--dur-1) ease, border-color var(--dur-1) ease, transform var(--dur-1) var(--ease);
}
.goal-check.checked { background: var(--success); border-color: var(--success); }
.goal-check:active { transform: scale(0.86); }
.goal-check svg { width: 11px; height: 11px; opacity: 0; }
.goal-check.checked svg { opacity: 1; animation: check-pop var(--dur-3) var(--ease-out); }
.goal-title { flex: 1; min-width: 0; font-size: 13px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.goal-item.done .goal-title { text-decoration: line-through; color: var(--text-soft); }
.goal-badge { flex-shrink: 0; font-size: 10px; font-weight: 600; padding: 1px 6px; border-radius: var(--radius-xs); background: var(--surface-2); color: var(--text-soft); }
.goal-del { flex-shrink: 0; width: 16px; height: 16px; display: flex; align-items: center; justify-content: center; color: var(--text-faint); }
.goal-del svg { width: 12px; height: 12px; }

.picker-mask {
  position: fixed; inset: 0; z-index: 1000;
  background: var(--mask);
  -webkit-backdrop-filter: blur(2px);
  backdrop-filter: blur(2px);
  display: flex; align-items: center; justify-content: center;
}
.picker-sheet {
  width: min(420px, calc(100vw - 32px)); max-height: 80vh;
  background: var(--surface); border-radius: var(--radius-lg);
  border: 1px solid var(--border);
  display: flex; flex-direction: column; overflow: hidden;
  box-shadow: var(--shadow-lg);
}
.picker-head { display: flex; align-items: flex-start; justify-content: space-between; padding: 18px 18px 12px; border-bottom: 0.5px solid var(--separator); }
.picker-title { font-size: 17px; font-weight: 600; color: var(--text); }
.picker-sub { font-size: 12px; color: var(--text-soft); margin-top: 3px; }
.picker-close { flex-shrink: 0; width: 30px; height: 30px; border-radius: 50%; background: var(--btn-bg); color: var(--text-soft); border: 1px solid var(--border); box-shadow: var(--btn-shadow); font-size: 20px; line-height: 1; transition: transform var(--dur-2) var(--ease), box-shadow var(--dur-2) var(--ease); }
.picker-close:hover { transform: translateY(-1px); box-shadow: var(--btn-shadow-hover); }
.picker-close:active { transform: translateY(1px); box-shadow: var(--btn-shadow-active); }
.picker-body { overflow-y: auto; -webkit-overflow-scrolling: touch; padding: 6px 18px 12px; }
.picker-loading { font-size: 13px; color: var(--text-soft); text-align: center; padding: 28px 0; }
.picker-error { font-size: 12px; color: var(--danger); padding: 8px 0; }
.picker-group { margin-top: 12px; }
.picker-group-title { display: flex; align-items: center; gap: 7px; font-size: 12px; font-weight: 600; color: var(--text-soft); margin-bottom: 7px; }
.picker-group-title span { font-size: 11px; font-weight: 600; color: var(--primary); background: var(--primary-soft); padding: 1px 7px; border-radius: var(--radius-xs); }
.picker-item { width: 100%; min-height: 44px; display: flex; align-items: center; gap: 10px; padding: 10px 12px; margin-bottom: 6px; border-radius: var(--radius-sm); background: var(--surface-2); text-align: left; }
.picker-item:disabled { opacity: 0.5; }
.picker-item:active { background: var(--primary-soft); }
.picker-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; background: var(--text-faint); }
.picker-item-name { flex: 1; min-width: 0; font-size: 13px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.picker-item .picker-badge { color: var(--text-soft); }
.picker-empty { font-size: 12px; color: var(--text-soft); padding: 8px 2px; }
.picker-foot { padding: 12px 18px calc(16px + env(safe-area-inset-bottom)); border-top: 0.5px solid var(--separator); }
.picker-cancel { width: 100%; min-height: 40px; border-radius: var(--radius-sm); background: var(--btn-bg); color: var(--text); border: 1px solid var(--border); box-shadow: var(--btn-shadow); font-size: 13px; font-weight: 600; transition: transform var(--dur-2) var(--ease), box-shadow var(--dur-2) var(--ease); }
.picker-cancel:hover { transform: translateY(-1px); box-shadow: var(--btn-shadow-hover); }
.picker-cancel:active { transform: translateY(1px); box-shadow: var(--btn-shadow-active); }
.picker-cancel:disabled { opacity: 0.5; transform: none; box-shadow: var(--shadow-xs); }

@media (max-width: 640px) {
  .week-goal-widget { padding: 15px; border-radius: var(--radius); min-height: 134px; }
  .picker-mask { align-items: flex-end; }
  .picker-sheet { width: 100%; max-height: 78vh; border-radius: var(--radius) var(--radius) 0 0; }
}
</style>
