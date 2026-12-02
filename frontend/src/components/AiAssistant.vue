<script setup>
import { ref, computed, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import api from '../api'
import MarkdownIt from 'markdown-it'

const emit = defineEmits(['applied'])
const router = useRouter()
const md = new MarkdownIt({ breaks: true, linkify: true })

const expanded = ref(false)
const modes = [
  { key: 'auto', label: '自动识别' },
  { key: 'general', label: '问问 AI' },
  { key: 'learning_path', label: '学习路径' },
  { key: 'bottleneck', label: '卡点分析' },
  { key: 'review', label: '写复盘' },
]
const mode = ref('auto')
const input = ref('')
const sending = ref(false)
const error = ref('')
const messages = ref([])  // { role, content }
const drafts = ref([])    // { id, kind, action, payload, reason, confidence, checked }
const applying = ref(false)
const applyResult = ref('')
const chatBox = ref(null)
const lastIntent = ref('')  // AI 判断出的意图，仅 auto 模式显示

const checkedDrafts = computed(() => drafts.value.filter((d) => d.checked))
const kindLabel = { project: '项目', milestone: '里程碑', study_task: '学习任务', skill: '技能', note: '笔记', schedule_item: '排期' }
const kindColor = { project: 'blue', milestone: 'green', study_task: 'blue', skill: 'purple', note: 'orange', schedule_item: 'green' }
const intentLabel = { schedule: '排期', review: '复盘', study: '学习', bottleneck: '卡点分析', general: '一般建议' }
const todayStr = new Date().toISOString().slice(0, 10)

function expand() {
  expanded.value = true
  nextTick(() => input.value && input.value.focus && input.value.focus())
}
function collapse() {
  expanded.value = false
}
function switchMode(key) {
  mode.value = key
  error.value = ''
  lastIntent.value = ''
  if (key === 'review') {
    input.value = input.value || '帮我根据最近的进展写一份复盘'
  }
}

function errorText(err) {
  const code = err.response?.data?.detail?.code
  const map = {
    ai_not_configured: '还没开通 AI 功能，在后端配一下 MOONSHOT_API_KEY 就好',
    quota_exceeded: 'AI 额度用完了，去 Kimi 平台充一下',
    rate_limited: '请求太频繁，歇一下再试',
    timeout: '网络开小差了，点重试',
    parse_failed: 'AI 这次没说清楚，再问一次',
  }
  return map[code] || err.response?.data?.detail?.message || '出问题了，稍后再试'
}

async function send() {
  const text = input.value.trim()
  if (!text || sending.value) return
  sending.value = true
  error.value = ''
  applyResult.value = ''
  lastIntent.value = ''
  input.value = ''
  messages.value.push({ role: 'user', content: text })
  const history = messages.value.slice(-5, -1).map((m) => ({ role: m.role, content: m.content }))

  try {
    const { data } = await api.post('/ai/chat', {
      message: text,
      mode: mode.value,
      history,
    }, { timeout: 60000 })

    messages.value.push({ role: 'assistant', content: data.reply || '（没有回复）' })

    // 意图提示：仅自动模式显示，让用户知道 AI 听懂成什么了
    if (mode.value === 'auto' && data.intent) {
      lastIntent.value = intentLabel[data.intent] || data.intent
    }

    // 复盘：手动选「写复盘」或自动模式识别为 review，都跳编辑页
    if (mode.value === 'review' || (mode.value === 'auto' && data.intent === 'review')) {
      const raw = (data.drafts || []).find((d) => d.kind === 'note')
      const draft = raw ? raw.payload : {}
      sessionStorage.setItem('ai_review_draft', JSON.stringify({
        summary: draft.content || data.reply || '',
        achievements: '', blockers: '', next_steps: '',
        mood: '', project_id: '',
      }))
      router.push('/reviews/new')
    } else {
      drafts.value = (data.drafts || []).map((d) => {
        const payload = { ...d.payload }
        // 排期草稿补默认日期和时段，避免采纳时校验失败
        if (d.kind === 'schedule_item') {
          if (!payload.schedule_date) payload.schedule_date = todayStr
          if (!['morning', 'afternoon', 'evening'].includes(payload.slot)) payload.slot = 'morning'
        }
        return { ...d, payload, checked: d.confidence !== 'low' }
      })
    }
  } catch (e) {
    error.value = errorText(e)
    messages.value.push({ role: 'assistant', content: `抱歉，${error.value}` })
  } finally {
    sending.value = false
    await nextTick()
    if (chatBox.value) chatBox.value.scrollTop = chatBox.value.scrollHeight
  }
}

async function applyDrafts() {
  const items = checkedDrafts.value
  if (!items.length || applying.value) return
  applying.value = true
  applyResult.value = ''
  const payload = items.map((d) => ({ kind: d.kind, payload: d.payload }))
  try {
    const { data } = await api.post('/ai/apply', { items: payload })
    applyResult.value = `已添加 ${data.count} 条`
    drafts.value = drafts.value.filter((d) => !d.checked)
    emit('applied')
  } catch (e) {
    applyResult.value = errorText(e)
  } finally {
    applying.value = false
  }
}

function onKeydown(e) {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
    e.preventDefault()
    send()
  }
}
</script>

<template>
  <div class="widget ai-widget" :class="{ expanded }">
    <!-- 收起态 -->
    <template v-if="!expanded">
      <div class="ai-collapsed">
        <div class="ai-collapsed-top" @click="expand">
          <div class="w-label">
            <span class="w-icon ai-icon">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 17.5 19.8 20l2.2.8-2.2.8L19 24l-.8-2.4-2.2-.8 2.2-.8z"/></svg>
            </span>
            AI 助手
          </div>
        </div>
        <div class="ai-hint" @click="expand">给建议、安排计划，生成草稿确认后才写入</div>
        <div class="ai-fake-input" @click="expand">
          <span>问点什么，比如「帮我安排这周的学习」</span>
          <span class="ai-fake-send">→</span>
        </div>
        <button class="ai-settings-link" @click="router.push('/ai-config')">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
          AI 设定
        </button>
      </div>
    </template>

    <!-- 展开态 -->
    <template v-else>
      <div class="ai-head">
        <div class="w-label">
          <span class="w-icon ai-icon">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 17.5 19.8 20l2.2.8-2.2.8L19 24l-.8-2.4-2.2-.8 2.2-.8z"/></svg>
          </span>
          AI 助手
        </div>
        <div class="ai-head-actions">
          <button class="ai-head-btn" @click="router.push('/ai-config')" title="AI 设定">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
          </button>
          <button class="ai-close" @click="collapse" title="收起">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18"/></svg>
          </button>
        </div>
      </div>

      <div class="segmented ai-modes">
        <button v-for="m in modes" :key="m.key" :class="{ active: mode === m.key }" @click="switchMode(m.key)">{{ m.label }}</button>
      </div>

      <div ref="chatBox" class="ai-chat">
        <div v-if="!messages.length" class="ai-welcome">
          {{ mode === 'auto' ? '直接说你想做什么，我会自己判断是排期、复盘还是建议' : mode === 'review' ? '点发送就根据最近的进展起草一篇复盘' : mode === 'bottleneck' ? '我帮你看看哪些事拖久了' : mode === 'learning_path' ? '说说你想学什么，或者我直接给建议' : '有什么想做的、想学的，直接说' }}
        </div>
        <div v-for="(msg, i) in messages" :key="i" class="ai-msg" :class="msg.role">
          <div v-if="msg.role === 'user'" class="bubble user-bubble">{{ msg.content }}</div>
          <div v-else class="bubble ai-bubble md-body" v-html="md.render(msg.content)"></div>
        </div>
        <div v-if="lastIntent" class="intent-hint">已识别为「{{ lastIntent }}」<span v-if="lastIntent === '排期' || lastIntent === '复盘'"> · 已按对应方式处理</span></div>
        <div v-if="sending" class="ai-typing"><span></span><span></span><span></span></div>
      </div>

      <div v-if="error" class="ai-error">{{ error }}</div>

      <!-- 草稿卡片 -->
      <div v-if="drafts.length" class="draft-area">
        <div class="draft-head">
          <span class="draft-title">建议草稿 · {{ drafts.length }} 条</span>
          <span class="draft-tools">
            <button @click="drafts.forEach(d => d.checked = true)">全选</button>
            <button @click="drafts.forEach(d => d.checked = false)">清空</button>
          </span>
        </div>
        <div v-for="d in drafts" :key="d.id" class="draft-item" :class="{ unchecked: !d.checked }">
          <label class="draft-check">
            <input type="checkbox" v-model="d.checked" />
            <span class="checkbox-box"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5L20 7"/></svg></span>
          </label>
          <div class="draft-body">
            <div class="draft-top">
              <span class="tag" :class="`tag-${kindColor[d.kind] || 'gray'}`">{{ kindLabel[d.kind] || d.kind }}</span>
              <span v-if="d.confidence === 'low'" class="draft-low">建议再想想</span>
            </div>
            <input class="draft-title-input" v-model="d.payload.title" placeholder="标题" />
            <div v-if="d.kind === 'schedule_item'" class="draft-sched">
              <select class="draft-slot" v-model="d.payload.slot">
                <option value="morning">上午</option>
                <option value="afternoon">下午</option>
                <option value="evening">晚上</option>
              </select>
              <input class="draft-date-input" type="date" v-model="d.payload.schedule_date" />
            </div>
            <input v-else-if="d.payload.due_date !== undefined" class="draft-date-input" type="date" v-model="d.payload.due_date" />
            <div v-if="d.reason" class="draft-reason">{{ d.reason }}</div>
          </div>
        </div>
        <button class="btn btn-primary draft-apply" :disabled="!checkedDrafts.length || applying" @click="applyDrafts">
          {{ applying ? '写入中...' : `采纳 ${checkedDrafts.length} 条` }}
        </button>
      </div>
      <!-- 反馈放在草稿区外面，采纳后草稿清空了也能看到结果 -->
      <div v-if="applyResult" class="apply-result">{{ applyResult }}</div>

      <div class="ai-input-row">
        <input
          v-model="input"
          class="ai-input"
          :placeholder="mode === 'review' ? '帮我写复盘' : '输入你想做的事...'"
          @keydown="onKeydown"
          :disabled="sending"
        />
        <button class="ai-send" :disabled="sending || !input.trim()" @click="send">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 14-7-7 14-2-5z"/></svg>
        </button>
      </div>
      <div class="ai-footnote">Ctrl + Enter 发送 · 内容会发给 AI 服务</div>
    </template>
  </div>
</template>

<style scoped>
/* 组件自包含：Dashboard 的 .widget/.w-label/.w-icon 是 scoped，子组件拿不到，这里补一份 */
.ai-widget {
  grid-column: span 4;
  background: var(--surface);
  border-radius: 20px;
  padding: 18px;
  box-shadow: var(--shadow);
  min-width: 0;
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

.ai-collapsed { cursor: pointer; }
.ai-collapsed:hover .ai-fake-input { border-color: var(--primary); }
.ai-collapsed-top { cursor: pointer; }
.ai-collapsed-top .w-label { margin-bottom: 14px; }
.ai-collapsed .ai-hint, .ai-collapsed .ai-fake-input { cursor: pointer; }
.ai-settings-link {
  display: inline-flex; align-items: center; gap: 4px;
  margin-top: 11px; font-size: 11px; color: var(--text-soft);
  transition: color 0.15s;
}
.ai-settings-link:hover { color: var(--primary); }
.ai-settings-link svg { width: 13px; height: 13px; }

.ai-icon { background: linear-gradient(135deg, #007aff, #af52de); color: #fff; }

.ai-hint { font-size: 13px; color: var(--text-soft); margin: -6px 0 14px; }
.ai-fake-input {
  display: flex; align-items: center; justify-content: space-between;
  border: 1px solid var(--separator); border-radius: 12px;
  padding: 11px 13px; font-size: 13px; color: var(--text-soft);
  background: var(--surface-2); transition: border-color 0.15s;
}
.ai-fake-send {
  width: 22px; height: 22px; border-radius: 50%;
  background: var(--primary); color: #fff;
  display: flex; align-items: center; justify-content: center;
  font-size: 14px; flex-shrink: 0;
}

.ai-head { display: flex; align-items: center; justify-content: space-between; }
.ai-head .w-label { margin-bottom: 10px; }
.ai-head-actions { display: flex; align-items: center; gap: 2px; }
.ai-head-btn, .ai-close {
  width: 26px; height: 26px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  color: var(--text-soft); transition: background 0.15s;
}
.ai-head-btn:hover, .ai-close:hover { background: rgba(118, 118, 128, 0.1); }
.ai-head-btn svg { width: 14px; height: 14px; }
.ai-close svg { width: 15px; height: 15px; }

.ai-modes { margin-bottom: 12px; }
.ai-modes button { padding: 7px 4px; font-size: 12px; }

.ai-chat {
  max-height: 260px; overflow-y: auto;
  display: flex; flex-direction: column; gap: 10px;
  padding: 4px 2px 8px;
}
.ai-welcome { font-size: 13px; color: var(--text-soft); text-align: center; padding: 14px 0; }
.ai-msg { display: flex; }
.ai-msg.user { justify-content: flex-end; }
.ai-msg.assistant { justify-content: flex-start; }
.bubble {
  max-width: 88%; padding: 9px 12px; border-radius: 14px;
  font-size: 13px; line-height: 1.5; word-break: break-word;
}
.user-bubble { background: var(--primary-soft); color: var(--text); border-bottom-right-radius: 4px; }
.ai-bubble { background: var(--surface-2); color: var(--text); border-bottom-left-radius: 4px; }
.ai-bubble :deep(p) { margin: 0 0 6px; }
.ai-bubble :deep(p:last-child) { margin-bottom: 0; }

.intent-hint {
  align-self: center; font-size: 11px; color: var(--primary);
  background: var(--primary-soft); padding: 4px 10px; border-radius: 12px;
}
.ai-typing { display: flex; gap: 4px; padding: 6px 2px; }
.ai-typing span {
  width: 6px; height: 6px; border-radius: 50%; background: var(--text-soft);
  animation: blink 1.2s infinite;
}
.ai-typing span:nth-child(2) { animation-delay: 0.2s; }
.ai-typing span:nth-child(3) { animation-delay: 0.4s; }
@keyframes blink { 0%, 60%, 100% { opacity: 0.3; } 30% { opacity: 1; } }

.ai-error { font-size: 12px; color: var(--danger); margin: 6px 2px; }

.draft-area {
  border-top: 0.5px solid var(--separator);
  padding-top: 12px; margin-top: 6px;
}
.draft-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 9px; }
.draft-title { font-size: 13px; font-weight: 600; color: var(--text); }
.draft-tools { display: flex; gap: 12px; }
.draft-tools button { font-size: 12px; color: var(--primary); }
.draft-item {
  display: flex; gap: 10px; align-items: flex-start;
  padding: 10px; border-radius: 12px; background: var(--surface-2);
  margin-bottom: 8px;
}
.draft-item.unchecked { opacity: 0.5; }
.draft-check { flex-shrink: 0; padding-top: 2px; cursor: pointer; }
.draft-check input { position: absolute; opacity: 0; width: 0; height: 0; }
.checkbox-box {
  display: flex; align-items: center; justify-content: center;
  width: 19px; height: 19px; border-radius: 6px;
  border: 1.5px solid #c7c7cc; color: #fff; transition: all 0.15s;
}
.checkbox-box svg { width: 12px; height: 12px; opacity: 0; }
.draft-check input:checked + .checkbox-box { background: var(--primary); border-color: var(--primary); }
.draft-check input:checked + .checkbox-box svg { opacity: 1; }
.draft-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 6px; }
.draft-top { display: flex; align-items: center; gap: 8px; }
.draft-low { font-size: 11px; color: var(--warning); }
.draft-title-input, .draft-date-input {
  width: 100%; border: none; background: transparent;
  font-size: 13px; color: var(--text); font-weight: 500;
  padding: 2px 0; border-bottom: 0.5px solid var(--separator);
  outline: none;
}
.draft-title-input:focus, .draft-date-input:focus { border-bottom-color: var(--primary); }
.draft-date-input { font-size: 12px; color: var(--text-soft); font-weight: 400; }
.draft-reason { font-size: 11px; color: var(--text-soft); line-height: 1.4; }
.draft-sched { display: flex; align-items: center; gap: 8px; }
.draft-slot {
  border: 1px solid var(--separator); border-radius: 8px;
  padding: 3px 8px; font-size: 12px; background: var(--surface); color: var(--text);
  outline: none;
}
.draft-sched .draft-date-input { flex: 1; min-width: 0; }
.draft-apply { width: 100%; margin-top: 4px; }
.apply-result { font-size: 12px; color: var(--success); text-align: center; margin-top: 8px; }

.ai-input-row { display: flex; gap: 8px; margin-top: 10px; }
.ai-input {
  flex: 1; min-width: 0;
  border: 1px solid var(--separator); border-radius: 12px;
  padding: 10px 12px; font-size: 16px; background: var(--surface-2);
  outline: none;
}
.ai-input:focus { border-color: var(--primary); background: #fff; }
.ai-send {
  flex-shrink: 0; width: 38px; height: 38px; border-radius: 12px;
  background: var(--primary); color: #fff;
  display: flex; align-items: center; justify-content: center;
  transition: opacity 0.15s;
}
.ai-send:disabled { opacity: 0.4; }
.ai-send svg { width: 18px; height: 18px; }
.ai-footnote { font-size: 10px; color: var(--text-soft); text-align: center; margin-top: 8px; }

@media (max-width: 640px) {
  .ai-widget { grid-column: span 2; }
  .ai-chat { max-height: 220px; }
}
</style>
