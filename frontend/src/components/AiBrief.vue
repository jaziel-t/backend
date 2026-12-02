<script setup>
import { ref, onMounted } from 'vue'
import api from '../api'

const text = ref('')
const loading = ref(true)
const failed = ref(false)

async function load(force = false) {
  loading.value = true
  failed.value = false
  try {
    const { data } = await api.get('/ai/brief', { params: force ? { force: 1 } : {} })
    text.value = data.text || ''
  } catch (e) {
    failed.value = true
    text.value = ''
  } finally {
    loading.value = false
  }
}

onMounted(() => load())
</script>

<template>
  <div class="ai-brief">
    <span class="brief-icon">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a7 7 0 0 1 7 7c0 2.4-1.2 4.5-3 5.8V17H8v-2.2A7 7 0 0 1 12 2z"/><path d="M9 20h6M10 17v3M14 17v3"/></svg>
    </span>
    <div class="brief-text">
      <template v-if="loading"><span class="brief-skeleton"></span></template>
      <template v-else-if="failed">简报暂时生成不了，点右边重试</template>
      <template v-else>{{ text || '今天先把手头的事推进一小步吧' }}</template>
    </div>
    <button class="brief-refresh" :class="{ spinning: loading }" @click="load(true)" title="刷新简报">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/></svg>
    </button>
  </div>
</template>

<style scoped>
.ai-brief {
  display: flex;
  align-items: center;
  gap: 11px;
  background: linear-gradient(135deg, #f0f6ff, #f7f3ff);
  border-radius: 16px;
  padding: 12px 14px;
  margin-bottom: 18px;
  box-shadow: var(--shadow-sm);
}
.brief-icon {
  flex-shrink: 0;
  width: 30px; height: 30px; border-radius: 9px;
  background: var(--primary); color: #fff;
  display: flex; align-items: center; justify-content: center;
}
.brief-icon svg { width: 17px; height: 17px; }
.brief-text {
  flex: 1; min-width: 0;
  font-size: 13px; font-weight: 500; color: var(--text);
  line-height: 1.45;
}
.brief-skeleton {
  display: block; width: 70%; height: 12px; border-radius: 6px;
  background: rgba(118, 118, 128, 0.12);
  animation: pulse 1.2s ease-in-out infinite;
}
@keyframes pulse { 0%, 100% { opacity: 0.5; } 50% { opacity: 1; } }
.brief-refresh {
  flex-shrink: 0;
  width: 28px; height: 28px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  color: var(--primary); transition: background 0.15s;
}
.brief-refresh:hover { background: var(--primary-soft); }
.brief-refresh svg { width: 16px; height: 16px; }
.brief-refresh.spinning svg { animation: spin 0.9s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
