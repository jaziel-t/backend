<script setup>
import { computed } from 'vue'
import { restReminder } from '../utils/restReminder'

const { todayCount, nextReminderAt, permission } = restReminder

const nextLabel = computed(() => {
  const d = nextReminderAt.value
  if (!d) return '—'
  const time = `${String(d.getHours()).padStart(2, '0')}:00`
  return d.toDateString() === new Date().toDateString() ? `今天 ${time}` : `明天 ${time}`
})

const permText = computed(() => ({
  granted: '通知已开启',
  denied: '通知被拦截，请在浏览器设置中开启',
  default: '开启通知',
  unsupported: '当前浏览器不支持系统通知',
})[permission.value] || '开启通知')

function onEnable() {
  if (permission.value === 'default') restReminder.requestPermission()
}
function onMark() {
  restReminder.markRest()
}
</script>

<template>
  <div class="widget widget-stat rest-widget">
    <div class="w-stat-label">今日休息</div>
    <div class="rest-num">{{ todayCount }}<span>次</span></div>
    <div class="rest-next">下次提醒 {{ nextLabel }}</div>
    <div class="rest-tips">喝水 · 站立 · 远眺</div>
    <button
      class="rest-enable"
      :class="{ on: permission === 'granted' }"
      :disabled="permission === 'granted' || permission === 'unsupported'"
      @click="onEnable"
    >{{ permText }}</button>
    <button class="rest-mark" @click="onMark">记一次休息</button>
    <div class="rest-note">提醒仅在页面打开时生效，关闭页面后不会通知</div>
  </div>
</template>

<style scoped>
/* Dashboard 的 .widget/.widget-stat 是 scoped，子组件拿不到，这里复制一份 */
.rest-widget {
  grid-column: span 1;
  display: flex; flex-direction: column;
  min-height: 130px;
  background: var(--surface);
  border-radius: 20px;
  padding: 18px;
  box-shadow: var(--shadow);
  min-width: 0;
}
.w-stat-label { font-size: 13px; font-weight: 600; color: var(--text-soft); margin-bottom: 10px; }
.rest-num { font-size: 38px; font-weight: 700; line-height: 1; letter-spacing: -1px; font-variant-numeric: tabular-nums; }
.rest-num span { font-size: 13px; font-weight: 600; color: var(--text-soft); margin-left: 3px; }
.rest-next { font-size: 12px; color: var(--text-soft); margin-top: 6px; font-weight: 500; }
.rest-tips { font-size: 12px; color: var(--primary); font-weight: 500; margin-top: 4px; }
.rest-enable, .rest-mark {
  min-height: 34px;
  border-radius: 10px;
  font-size: 12px;
  font-weight: 600;
  margin-top: 9px;
  transition: opacity 0.15s;
}
.rest-enable {
  background: var(--surface-2);
  color: var(--primary);
  border: 1px solid var(--separator);
}
.rest-enable.on { color: var(--success); }
.rest-enable:disabled { opacity: 0.7; }
.rest-mark { background: var(--primary); color: #fff; border: none; }
.rest-enable:active, .rest-mark:active { opacity: 0.7; }
.rest-note { font-size: 10px; color: var(--text-soft); line-height: 1.35; margin-top: 8px; }

@media (max-width: 640px) {
  .rest-widget { padding: 15px; border-radius: 18px; min-height: 118px; }
  .rest-enable, .rest-mark { min-height: 40px; }
}
</style>
