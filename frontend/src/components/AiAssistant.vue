<script setup>
import { ref, computed, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import api from '../api'
import MarkdownIt from 'markdown-it'
import { markDataChanged } from '../utils/dataVersion'

const emit = defineEmits(['applied'])
const router = useRouter()
const md = new MarkdownIt({ breaks: true, linkify: true })

const input = ref('')
const sending = ref(false)
const error = ref('')
const messages = ref([])  // { role, content }
const drafts = ref([])    // { id, kind, action, payload, reason, confidence, checked }
const applying = ref(false)
const applyResult = ref('')
const chatBox = ref(null)
const lastIntent = ref('')

const checkedDrafts = computed(() => drafts.value.filter((d) => d.checked))
const kindLabel = { project: '项目', milestone: '里程碑', study_task: '学习任务', note: '复盘正文', schedule_item: '排期' }
const kindColor = { project: 'blue', milestone: 'green', study_task: 'blue', note: 'orange', schedule_item: 'green' }
const intentLabel = { schedule: '排期', review: '复盘', study: '学习', bottleneck: '卡点分析', general: '一般建议' }

function localDateKey(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const todayStr = localDateKey(new Date())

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
      mode: 'auto',
      history,
    }, { timeout: 60000 })

    messages.value.push({ role: 'assistant', content: data.reply || '（没有回复）' })
    if (data.intent) lastIntent.value = intentLabel[data.intent] || data.intent

    // 自动识别为复盘时跳编辑页，草稿正文带过去
    if (data.intent === 'review') {
      const raw = (data.drafts || []).find((d) => d.kind === 'note')
      const draft = raw ? raw.payload : {}
      sessionStorage.setItem('ai_review_draft', JSON.stringify({
        summary: draft.content || data.reply || '',
        achievements: '', blockers: '', next_steps: '',
        mood: '', project_id: '',
      }))
      router.push('/reviews/new')
    } else {
      drafts.value = (data.drafts || [])
        // note 只用于复盘意图跳转，不能当作可采纳条目落库
        .filter((d) => d.kind !== 'note')
        .map((d) => {
          const payload = { ...d.payload }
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
  try {
    const { data } = await api.post('/ai/apply', { items: items.map((d) => ({ kind: d.kind, payload: d.payload })) })
    const extra = data.skipped ? `，跳过 ${data.skipped} 条重复` : ''
    applyResult.value = `已添加 ${data.count} 条${extra}`
    drafts.value = drafts.value.filter((d) => !d.checked)
    emit('applied')
    markDataChanged()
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
  <div class="ai-panel">
    <div ref="chatBox" class="ai-chat">
      <div v-if="!messages.length" class="ai-welcome">
        直接说你想做什么，我会自己判断是排期、复盘、学习还是建议
      </div>
      <div v-for="(msg, i) in messages" :key="i" class="ai-msg" :class="msg.role">
        <div v-if="msg.role === 'user'" class="bubble user-bubble">{{ msg.content }}</div>
        <div v-else class="bubble ai-bubble md-body" v-html="md.render(msg.content)"></div>
      </div>
      <div v-if="lastIntent" class="intent-hint">已识别为「{{ lastIntent }}」<span v-if="lastIntent === '排期' || lastIntent === '复盘'"> · 已按对应方式处理</span></div>
      <div v-if="sending" class="ai-typing">
        <span class="typing-dots"><i></i><i></i><i></i></span>
        <span class="typing-label">正在想</span>
      </div>
    </div>

    <div v-if="error" class="ai-error">{{ error }}</div>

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
    <div v-if="applyResult" class="apply-result">{{ applyResult }}</div>

    <div class="ai-input-row">
      <input
        v-model="input"
        class="ai-input"
        placeholder="输入你想做的事..."
        @keydown="onKeydown"
        :disabled="sending"
      />
      <button class="ai-send" :disabled="sending || !input.trim()" @click="send">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 14-7-7 14-2-5z"/></svg>
      </button>
    </div>
    <div class="ai-footnote">Ctrl + Enter 发送 · 内容会发给 AI 服务</div>
  </div>
</template>

<style scoped>
.ai-panel { display: flex; flex-direction: column; min-height: 0; }
.ai-chat {
  flex: 1; min-height: 120px; max-height: 320px; overflow-y: auto;
  display: flex; flex-direction: column; gap: 10px;
  padding: 4px 2px 8px;
}
.ai-welcome { font-size: 13px; color: var(--text-soft); text-align: center; padding: 14px 8px; line-height: 1.5; }
.ai-msg { display: flex; }
.ai-msg.user { justify-content: flex-end; }
.ai-msg.assistant { justify-content: flex-start; }
.bubble {
  max-width: 88%; padding: 9px 12px; border-radius: var(--radius-sm);
  font-size: 13px; line-height: 1.5; word-break: break-word;
}
.user-bubble { background: var(--primary-soft); color: var(--text); border-bottom-right-radius: 4px; }
.ai-bubble { background: var(--surface-2); color: var(--text); border-bottom-left-radius: 4px; }
.ai-bubble :deep(p) { margin: 0 0 6px; }
.ai-bubble :deep(p:last-child) { margin-bottom: 0; }

.intent-hint {
  align-self: center; font-size: 11px; color: var(--primary);
  background: var(--primary-soft); padding: 4px 10px; border-radius: var(--radius-sm);
}
/* 思考态：点波依次起伏 + 文字微光扫过，比干等三点更有反馈感 */
.ai-typing { display: flex; align-items: center; gap: 10px; padding: 2px 2px 4px; }
.typing-dots { display: inline-flex; align-items: center; gap: 4px; height: 14px; }
.typing-dots i {
  width: 6px; height: 6px; border-radius: 50%; background: var(--primary);
  animation: dot-wave 1.1s var(--ease) infinite;
}
.typing-dots i:nth-child(1) { animation-delay: 0s; }
.typing-dots i:nth-child(2) { animation-delay: 0.14s; }
.typing-dots i:nth-child(3) { animation-delay: 0.28s; }
@keyframes dot-wave {
  0%, 60%, 100% { transform: translateY(0) scale(0.82); opacity: 0.38; }
  30% { transform: translateY(-4px) scale(1.12); opacity: 1; }
}
.typing-label {
  font-size: var(--fs-micro); font-weight: 500; letter-spacing: 0.02em;
  background: linear-gradient(90deg, var(--text-faint) 20%, var(--primary) 50%, var(--text-faint) 80%);
  background-size: 220% 100%;
  -webkit-background-clip: text; background-clip: text;
  -webkit-text-fill-color: transparent; color: transparent;
  animation: label-shimmer 1.8s linear infinite;
}
@keyframes label-shimmer {
  0% { background-position: 120% 0; }
  100% { background-position: -120% 0; }
}

.ai-error { font-size: 12px; color: var(--danger); margin: 6px 2px; }

.draft-area {
  border-top: 0.5px solid var(--separator);
  padding-top: 12px; margin-top: 6px;
  max-height: 220px; overflow-y: auto;
}
.draft-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 9px; }
.draft-title { font-size: 13px; font-weight: 600; color: var(--text); }
.draft-tools { display: flex; gap: 12px; }
.draft-tools button { font-size: 12px; color: var(--primary); }
.draft-item {
  display: flex; gap: 10px; align-items: flex-start;
  padding: 10px; border-radius: var(--radius-sm); background: var(--surface-2);
  margin-bottom: 8px;
}
.draft-item.unchecked { opacity: 0.5; }
.draft-check { flex-shrink: 0; padding-top: 2px; cursor: pointer; }
.draft-check input { position: absolute; opacity: 0; width: 0; height: 0; }
.checkbox-box {
  display: flex; align-items: center; justify-content: center;
  width: 19px; height: 19px; border-radius: 6px;
  border: 1.5px solid var(--check-border); color: var(--on-primary); transition: all 0.15s;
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
  border: 1px solid var(--separator); border-radius: var(--radius-input);
  padding: 3px 8px; font-size: 12px; background: var(--surface); color: var(--text);
  outline: none;
}
.draft-sched .draft-date-input { flex: 1; min-width: 0; }
.draft-apply { width: 100%; margin-top: 4px; }
.apply-result { font-size: 12px; color: var(--success); text-align: center; margin-top: 8px; }

.ai-input-row { display: flex; gap: 8px; margin-top: 10px; }
.ai-input {
  flex: 1; min-width: 0;
  border: 1px solid var(--separator); border-radius: var(--radius-sm);
  padding: 10px 12px; font-size: 16px; background: var(--surface-2);
  outline: none;
}
.ai-input:focus { border-color: var(--primary); background: var(--surface); }
.ai-send {
  flex-shrink: 0; width: 38px; height: 38px; border-radius: var(--radius-sm);
  background: var(--btn-primary-bg); color: var(--on-primary);
  border: 1px solid var(--btn-primary-border);
  display: flex; align-items: center; justify-content: center;
  box-shadow: var(--btn-primary-shadow);
  transition: transform var(--dur-2) var(--ease), box-shadow var(--dur-2) var(--ease);
}
.ai-send:hover { transform: translateY(-1px); box-shadow: var(--btn-primary-shadow-hover); }
.ai-send:active { transform: translateY(1px); box-shadow: var(--btn-primary-shadow-active); }
.ai-send:disabled { opacity: 0.4; transform: none; box-shadow: var(--shadow-xs); }
.ai-send svg { width: 18px; height: 18px; }
.ai-footnote { font-size: 10px; color: var(--text-soft); text-align: center; margin-top: 8px; }
</style>
