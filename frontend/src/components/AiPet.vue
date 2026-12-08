<script setup>
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import AiBrief from './AiBrief.vue'
import AiAssistant from './AiAssistant.vue'

const router = useRouter()
const open = ref(false)
const root = ref(null)
const inputRef = ref(null)

function toggle() {
  open.value = !open.value
  if (open.value) {
    nextTick(() => {
      const el = root.value?.querySelector('.ai-input')
      if (el) el.focus()
    })
  }
}

function close() {
  open.value = false
}

function onDocClick(e) {
  if (open.value && root.value && !root.value.contains(e.target)) close()
}
function onKeydown(e) {
  if (e.key === 'Escape') close()
}

onMounted(() => {
  document.addEventListener('click', onDocClick)
  document.addEventListener('keydown', onKeydown)
})
onUnmounted(() => {
  document.removeEventListener('click', onDocClick)
  document.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <div ref="root" class="ai-pet-root">
    <transition name="pet-panel">
      <div v-if="open" class="pet-panel" role="dialog" aria-label="AI 助手">
        <div class="pet-head">
          <span class="pet-avatar">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><circle cx="10.5" cy="11" r="0.9" fill="currentColor" stroke="none"/><circle cx="13.5" cy="11" r="0.9" fill="currentColor" stroke="none"/></svg>
          </span>
          <span class="pet-name">AI 小助手</span>
          <div class="pet-head-actions">
            <button class="pet-head-btn" title="AI 设定" @click="router.push('/ai-config'); close()">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
            </button>
            <button class="pet-head-btn" title="收起" @click="close">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18"/></svg>
            </button>
          </div>
        </div>
        <div class="pet-body">
          <AiBrief variant="bubble" />
          <AiAssistant />
        </div>
      </div>
    </transition>

    <button class="pet-fab" :class="{ open }" @click="toggle" :title="open ? '收起 AI 小助手' : '打开 AI 小助手'" :aria-expanded="open">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="m12 3 1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/>
        <circle cx="10.4" cy="10.6" r="0.95" fill="currentColor" stroke="none"/>
        <circle cx="13.6" cy="10.6" r="0.95" fill="currentColor" stroke="none"/>
        <path d="M10.8 13.2c.8.5 1.6.5 2.4 0"/>
      </svg>
      <span v-if="!open" class="pet-dot"></span>
    </button>
  </div>
</template>

<style scoped>
.ai-pet-root {
  position: fixed;
  right: 20px;
  bottom: calc(20px + env(safe-area-inset-bottom));
  z-index: 100;
}

.pet-fab {
  position: relative;
  width: 52px; height: 52px; margin-left: auto;
  border-radius: 50%;
  background: var(--btn-primary-bg);
  color: var(--on-primary);
  border: 1px solid var(--btn-primary-border);
  display: flex; align-items: center; justify-content: center;
  box-shadow: var(--btn-primary-shadow);
  transition: transform var(--dur-2) var(--ease), box-shadow var(--dur-2) ease;
  animation: pet-breathe 3.6s ease-in-out infinite;
}
.pet-fab svg { width: 27px; height: 27px; }
.pet-fab:hover { animation: none; transform: translateY(-2px); box-shadow: var(--btn-primary-shadow-hover); }
.pet-fab:active { animation: none; transform: translateY(2px) scale(0.96); box-shadow: var(--btn-primary-shadow-active); }
.pet-fab.open { animation: none; transform: rotate(12deg); box-shadow: var(--btn-primary-shadow-active); }
.pet-dot {
  position: absolute; top: 1px; right: 1px;
  width: 9px; height: 9px; border-radius: 50%;
  background: var(--success); border: 2px solid var(--surface);
}
@keyframes pet-breathe {
  0%, 100% { box-shadow: var(--btn-primary-shadow); }
  50% { box-shadow: var(--btn-primary-shadow-hover); }
}
@media (prefers-reduced-motion: reduce) {
  .pet-fab { animation: none; }
}

.pet-panel {
  position: absolute;
  right: 0;
  bottom: 64px;
  width: 380px;
  max-height: min(68vh, 620px);
  display: flex; flex-direction: column;
  background: var(--surface);
  border-radius: var(--radius-lg);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-lg);
  overflow: hidden;
}
.pet-head {
  flex-shrink: 0;
  display: flex; align-items: center; gap: 9px;
  padding: 13px 13px 11px;
  border-bottom: 1px solid var(--border);
  background: var(--surface-3);
}
.pet-avatar {
  width: 30px; height: 30px; border-radius: var(--radius-xs); flex-shrink: 0;
  background: var(--primary);
  color: var(--on-primary); display: flex; align-items: center; justify-content: center;
}
.pet-avatar svg { width: 18px; height: 18px; }
.pet-name { flex: 1; font-size: 14px; font-weight: 600; color: var(--text); }
.pet-head-actions { display: flex; gap: 2px; }
.pet-head-btn {
  width: 28px; height: 28px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  color: var(--text-soft);
}
.pet-head-btn:hover { background: var(--hover-bg); }
.pet-head-btn svg { width: 15px; height: 15px; }

.pet-body {
  flex: 1; min-height: 0; overflow-y: auto;
  padding: 13px;
  display: flex; flex-direction: column;
}

.pet-panel-enter-active { transition: opacity 0.18s ease, transform 0.22s cubic-bezier(0.32, 0.72, 0, 1); }
.pet-panel-leave-active { transition: opacity 0.12s ease, transform 0.14s ease; }
.pet-panel-enter-from, .pet-panel-leave-to { opacity: 0; transform: translateY(10px) scale(0.96); }

@media (max-width: 560px) {
  .ai-pet-root { right: 12px; bottom: calc(12px + env(safe-area-inset-bottom)); }
  .pet-fab { width: 48px; height: 48px; }
  .pet-fab svg { width: 25px; height: 25px; }
  .pet-panel {
    position: fixed;
    right: 12px; left: 12px; bottom: calc(70px + env(safe-area-inset-bottom));
    width: auto;
    max-height: 68vh;
  }
}
</style>
