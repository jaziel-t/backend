<script setup>
import { computed } from 'vue'
import { restReminder } from '../utils/restReminder'

const { todayCount, nextReminderAt, permission, canMark, totalLights } = restReminder

const litCount = computed(() => Math.min(todayCount.value, totalLights))
const lights = computed(() => Array.from({ length: totalLights }, (_, i) => i < litCount.value))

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
    <div class="rest-lights">
      <span v-for="(on, i) in lights" :key="i" class="rest-light" :class="{ on }" :title="`第 ${i + 1} 次休息`"></span>
    </div>
    <div class="rest-num">{{ todayCount }}<span>/ {{ totalLights }} 次</span></div>
    <div class="rest-next">下次提醒 {{ nextLabel }}</div>
    <div class="rest-tips">喝水 · 站立 · 远眺</div>
    <button
      class="rest-enable"
      :class="{ on: permission === 'granted' }"
      :disabled="permission === 'granted' || permission === 'unsupported'"
      @click="onEnable"
    >{{ permText }}</button>
    <button class="rest-mark" :disabled="!canMark" @click="onMark">
      {{ canMark ? '记一次休息' : '下次提醒后可再记' }}
    </button>
    <div class="rest-note">每次休息点亮一个绿灯 · 每个提醒时段只能记一次</div>
  </div>
</template>

<style scoped>
/* Dashboard 的 .widget/.widget-stat 是 scoped，子组件拿不到，这里复制一份 */
.rest-widget {
  grid-column: span 1;
  display: flex; flex-direction: column;
  min-height: 146px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 18px;
  box-shadow: var(--shadow-xs);
  min-width: 0;
}
.w-stat-label { font-size: 13px; font-weight: 600; color: var(--text-soft); margin-bottom: 8px; }
.rest-lights {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 6px; margin-bottom: 9px;
}
.rest-light {
  width: 100%; max-width: 20px; aspect-ratio: 1;
  border-radius: 50%; border: 1px solid var(--border);
  background: var(--surface-2);
  transition: background 0.2s, box-shadow 0.2s;
}
.rest-light.on { background: var(--success); border-color: var(--success); box-shadow: var(--shadow-xs); }
.rest-num { font-size: 32px; font-weight: 600; line-height: 1; letter-spacing: -1px; font-variant-numeric: tabular-nums; }
.rest-num span { font-size: 13px; font-weight: 600; color: var(--text-soft); margin-left: 3px; }
.rest-next { font-size: 12px; color: var(--text-soft); margin-top: 6px; font-weight: 500; }
.rest-tips { font-size: 12px; color: var(--primary); font-weight: 500; margin-top: 4px; }
.rest-enable, .rest-mark {
  min-height: 34px;
  border-radius: var(--radius-xs);
  font-size: 12px;
  font-weight: 600;
  margin-top: 9px;
  transition: transform var(--dur-2) var(--ease), box-shadow var(--dur-2) var(--ease), background var(--dur-2) ease;
}
.rest-enable {
  background: var(--btn-bg);
  color: var(--primary);
  border: 1px solid var(--border);
  box-shadow: var(--btn-shadow);
}
.rest-enable:hover { transform: translateY(-1px); box-shadow: var(--btn-shadow-hover); }
.rest-enable:active { transform: translateY(1px); box-shadow: var(--btn-shadow-active); }
.rest-enable.on { color: var(--success); }
.rest-enable:disabled { opacity: 0.7; transform: none; box-shadow: var(--shadow-xs); }
.rest-mark {
  background: var(--btn-primary-bg); color: var(--on-primary);
  border: 1px solid var(--btn-primary-border);
  box-shadow: var(--btn-primary-shadow);
}
.rest-mark:hover { transform: translateY(-1px); box-shadow: var(--btn-primary-shadow-hover); }
.rest-mark:active { transform: translateY(1px); box-shadow: var(--btn-primary-shadow-active); }
.rest-mark:disabled { background: var(--btn-bg); color: var(--text-soft); border: 1px solid var(--border); box-shadow: var(--shadow-xs); opacity: 0.85; transform: none; }
.rest-note { font-size: 10px; color: var(--text-soft); line-height: 1.35; margin-top: 8px; }

@media (max-width: 640px) {
  .rest-widget { padding: 15px; border-radius: var(--radius); min-height: 134px; }
  .rest-lights { gap: 5px; }
  .rest-enable, .rest-mark { min-height: 40px; }
}
</style>
