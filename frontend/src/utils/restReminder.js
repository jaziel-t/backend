import { ref, computed } from 'vue'

const STORAGE_KEY = 'today_rest_v1'
export const REMIND_HOURS = [10, 11, 14, 15, 16, 17] // 跳过 12/13 午休，18 点下班不提醒
const FIRE_WINDOW_MIN = 5 // 整点后 5 分钟内可触发，容忍定时器漂移与后台节流

// 本地日期键。不能用 toISOString()，那是 UTC，UTC+8 凌晨会算成前一天
function localDateKey(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

// 一天分 7 段：首次提醒前，以及每次提醒之后。每段只能手动记一次休息。
function currentCycle(now = new Date()) {
  return REMIND_HOURS.reduce((n, h) => n + (now.getHours() >= h ? 1 : 0), 0)
}

function freshState(now) {
  return { date: localDateKey(now), firedHours: [], count: 0, markedCycle: null }
}

function readState(now = new Date()) {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null')
    if (!parsed || parsed.date !== localDateKey(now) ||
        !Array.isArray(parsed.firedHours) || typeof parsed.count !== 'number') {
      const s = freshState(now)
      localStorage.setItem(STORAGE_KEY, JSON.stringify(s))
      return s
    }
    if (!('markedCycle' in parsed)) parsed.markedCycle = null
    return parsed
  } catch {
    const s = freshState(now)
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(s)) } catch {}
    return s
  }
}

function writeState(s) {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(s)) } catch {}
}

const state = readState()
const todayCount = ref(state.count)
const markedCycle = ref(state.markedCycle)
const cycle = ref(currentCycle())
const nextReminderAt = ref(null)
const permission = ref(typeof Notification === 'undefined' ? 'unsupported' : Notification.permission)
// 绿灯总数按提醒时间点算：10/11/14/15/16/17 共 6 个
export const totalLights = REMIND_HOURS.length
const canMark = computed(() => cycle.value !== markedCycle.value)
let timer = null

function computeNext(now, s = readState(now)) {
  for (const h of REMIND_HOURS) {
    if (s.firedHours.includes(h)) continue
    const d = new Date(now)
    d.setHours(h, 0, 0, 0)
    if (d.getTime() + FIRE_WINDOW_MIN * 60000 > now.getTime()) return d
  }
  // 今天没有了，取明天第一个
  const d = new Date(now)
  d.setDate(d.getDate() + 1)
  d.setHours(REMIND_HOURS[0], 0, 0, 0)
  return d
}

function refreshView(now = new Date()) {
  const s = readState(now)
  todayCount.value = s.count
  markedCycle.value = s.markedCycle ?? null
  cycle.value = currentCycle(now)
  nextReminderAt.value = computeNext(now, s)
  if (typeof Notification !== 'undefined') permission.value = Notification.permission
}

// now 可注入，方便验证：check(new Date('2026-12-03T10:00:30'))
function check(now = new Date()) {
  const s = readState(now)
  const h = now.getHours()
  const m = now.getMinutes()
  if (REMIND_HOURS.includes(h) && m < FIRE_WINDOW_MIN && !s.firedHours.includes(h)) {
    if (typeof Notification !== 'undefined' && Notification.permission === 'granted') {
      try {
        new Notification('该休息一下了', {
          body: '喝水 · 站立 · 远眺，起来活动一下吧',
          tag: 'today-rest',
        })
      } catch {}
    }
    s.firedHours.push(h)
    writeState(s)
  }
  refreshView(now)
}

async function requestPermission() {
  if (typeof Notification === 'undefined') return
  try {
    permission.value = await Notification.requestPermission()
  } catch {}
}

function markRest() {
  if (!canMark.value) return false
  const s = readState()
  s.count += 1
  s.markedCycle = currentCycle()
  writeState(s)
  refreshView()
  return true
}

function start() {
  if (timer) return
  check()
  timer = setInterval(() => check(), 60 * 1000)
}

function stop() {
  if (timer) clearInterval(timer)
  timer = null
}

export const restReminder = {
  todayCount,
  totalLights,
  markedCycle,
  cycle,
  canMark,
  nextReminderAt,
  permission,
  start,
  stop,
  check,
  refreshView,
  requestPermission,
  markRest,
}

// 开发模式暴露调试入口，验证时不用等整点
if (import.meta.env.DEV) {
  window.__restReminderDebug = { checkAt: check, readState, computeNext, currentCycle, canMark, markRest }
}
if (import.meta.hot) import.meta.hot.dispose(() => stop())
