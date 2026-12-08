<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import api from '../api'

const router = useRouter()
const content = ref('')
const loading = ref(true)
const saving = ref(false)
const saved = ref('')
const error = ref('')

const examples = [
  '我在准备求职，目标是 AI 产品经理，面试作品集是重点',
  '我习惯早上处理难的事，晚上适合轻量整理',
  '我最近在研究 RAG 和本地大模型部署',
]

// ---- 微信推送设置 ----
const pushConfig = ref({ configured: false, enabled: false, hours: [], sent_today: [] })
const pushBusy = ref(false)
const pushMsg = ref('')

onMounted(async () => {
  try {
    const { data } = await api.get('/ai/config')
    content.value = data.content || ''
  } catch (e) {
    error.value = '配置加载失败，稍后再试'
  } finally {
    loading.value = false
  }
  loadPushConfig()
})

async function loadPushConfig() {
  try {
    const { data } = await api.get('/push/config')
    pushConfig.value = data
  } catch (e) {
    // 推送配置加载失败不阻塞 AI 设定
  }
}

async function togglePush() {
  if (pushBusy.value || !pushConfig.value.configured) return
  pushBusy.value = true
  pushMsg.value = ''
  try {
    const { data } = await api.put('/push/config', { enabled: !pushConfig.value.enabled })
    pushConfig.value = data
    pushMsg.value = data.enabled ? '已开启，到点会推到微信' : '已关闭休息提醒'
  } catch (e) {
    pushMsg.value = '保存失败，稍后再试'
  } finally {
    pushBusy.value = false
  }
}

async function sendTestPush() {
  if (pushBusy.value) return
  pushBusy.value = true
  pushMsg.value = ''
  try {
    const { data } = await api.post('/push/test')
    pushMsg.value = data.message
  } catch (e) {
    pushMsg.value = '测试发送失败，稍后再试'
  } finally {
    pushBusy.value = false
  }
}

function addExample(text) {
  content.value = content.value ? `${content.value.trim()}\n${text}` : text
}

async function save() {
  if (saving.value) return
  saving.value = true
  saved.value = ''
  error.value = ''
  try {
    await api.put('/ai/config', { content: content.value })
    saved.value = '已保存，AI 下次回答就会参考这些内容'
  } catch (e) {
    error.value = '保存失败，稍后再试'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="page config-page">
    <div class="page-header">
      <h1 class="page-title">AI 设定</h1>
    </div>

    <div class="card">
      <div class="config-intro">
        <span class="intro-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/></svg>
        </span>
        <p>写点关于你的事，让 AI 更懂你。比如正在忙什么、最近的目标、喜欢怎么安排时间。这些信息所有 AI 功能都会参考。</p>
      </div>

      <div v-if="loading" class="loading">加载中...</div>
      <template v-else>
        <div class="field">
          <label for="config-content">关于我</label>
          <textarea
            id="config-content"
            v-model="content"
            class="config-textarea"
            placeholder="用大白话写就行，想到什么写什么。例如：我在准备面试，重点关注 AI 产品方向，希望排期时多留时间做作品集。"
          ></textarea>
          <div class="char-count">{{ content.length }} 字</div>
        </div>

        <div class="examples">
          <div class="examples-label">不知道写什么？点一个加进去</div>
          <div class="examples-row">
            <button v-for="ex in examples" :key="ex" class="example-chip" @click="addExample(ex)">+ {{ ex }}</button>
          </div>
        </div>

        <div v-if="error" class="config-error">{{ error }}</div>
        <div v-if="saved" class="config-saved">{{ saved }}</div>

        <div class="config-actions">
          <button class="btn" @click="router.back()">返回</button>
          <button class="btn btn-primary" :disabled="saving" @click="save">{{ saving ? '保存中...' : '保存设定' }}</button>
        </div>
      </template>
    </div>

    <div class="card push-card">
      <div class="push-head">
        <span class="push-icon">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>
        </span>
        <div class="push-head-text">
          <div class="push-title">微信休息提醒</div>
          <div class="push-sub">到点推一条到微信，不用盯着页面</div>
        </div>
        <button
          class="switch"
          :class="{ on: pushConfig.enabled }"
          :disabled="!pushConfig.configured || pushBusy"
          role="switch"
          :aria-checked="pushConfig.enabled"
          @click="togglePush"
        ><span class="switch-knob"></span></button>
      </div>

      <div class="push-times">
        <span class="push-times-label">提醒时间</span>
        <span v-for="h in pushConfig.hours" :key="h" class="time-chip"
          :class="{ sent: pushConfig.sent_today.includes(h) }">{{ String(h).padStart(2, '0') }}:00</span>
      </div>

      <div v-if="!pushConfig.configured" class="push-warn">
        后端还没配置 PushPlus token，配置后才能开启。配置方法见 README。
      </div>

      <div class="push-footer">
        <button class="btn btn-sm" :disabled="pushBusy || !pushConfig.configured" @click="sendTestPush">
          {{ pushBusy ? '发送中...' : '发条测试消息' }}
        </button>
        <span v-if="pushMsg" class="push-msg">{{ pushMsg }}</span>
      </div>
    </div>

    <div class="tip-card">
      <div class="tip-title">这会影响哪些地方</div>
      <div class="tip-item"><span class="tip-dot"></span>首页 AI 简报</div>
      <div class="tip-item"><span class="tip-dot"></span>AI 助手的四种对话模式</div>
      <div class="tip-item"><span class="tip-dot"></span>AI 一键排期和复盘草稿</div>
      <p class="tip-foot">设定只存在你自己的数据库里，不会显示在页面上给别人看。</p>
    </div>
  </div>
</template>

<style scoped>
.config-page { max-width: 640px; }
.config-intro {
  display: flex; gap: 11px; align-items: flex-start;
  padding-bottom: 14px; margin-bottom: 16px;
  border-bottom: 0.5px solid var(--separator);
}
.intro-icon {
  flex-shrink: 0; width: 30px; height: 30px; border-radius: var(--radius-xs);
  background: var(--primary); color: var(--on-primary);
  display: flex; align-items: center; justify-content: center;
}
.intro-icon svg { width: 17px; height: 17px; }
.config-intro p { margin: 0; font-size: 13px; line-height: 1.6; color: var(--text-soft); }

.config-textarea { min-height: 200px !important; line-height: 1.7 !important; }
.char-count { text-align: right; font-size: 11px; color: var(--text-soft); margin-top: 5px; }

.examples { margin-bottom: 16px; }
.examples-label { font-size: 12px; color: var(--text-soft); margin-bottom: 8px; }
.examples-row { display: flex; flex-wrap: wrap; gap: 7px; }
.example-chip {
  font-size: 12px; color: var(--primary);
  background: var(--btn-bg);
  border: 1px solid var(--border);
  box-shadow: var(--btn-shadow);
  padding: 6px 10px; border-radius: var(--radius-xs);
  text-align: left; line-height: 1.4;
  transition: transform var(--dur-2) var(--ease), box-shadow var(--dur-2) var(--ease);
}
.example-chip:hover { transform: translateY(-1px); box-shadow: var(--btn-shadow-hover); }
.example-chip:active { transform: translateY(1px); box-shadow: var(--btn-shadow-active); }

.config-error { font-size: 12px; color: var(--danger); margin-bottom: 10px; }
.config-saved { font-size: 12px; color: var(--success); margin-bottom: 10px; }
.config-actions { display: flex; gap: 10px; justify-content: flex-end; }

.tip-card { margin-top: 14px; padding: 14px 16px; background: var(--surface); border-radius: var(--radius); box-shadow: var(--shadow); }
.tip-title { font-size: 13px; font-weight: 600; margin-bottom: 10px; }
.tip-item { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--text-soft); margin-bottom: 6px; }
.tip-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--primary); flex-shrink: 0; }
.tip-foot { font-size: 11px; color: var(--text-soft); margin: 10px 0 0; line-height: 1.5; }

/* 微信推送设置 */
.push-card { margin-top: 14px; }
.push-head { display: flex; align-items: center; gap: 11px; }
.push-icon {
  flex-shrink: 0; width: 32px; height: 32px; border-radius: var(--radius-pill);
  background: var(--primary); color: var(--on-primary);
  display: flex; align-items: center; justify-content: center;
}
.push-icon svg { width: 17px; height: 17px; }
.push-head-text { flex: 1; min-width: 0; }
.push-title { font-size: 14px; font-weight: 600; }
.push-sub { font-size: 12px; color: var(--text-soft); margin-top: 2px; }

.switch {
  flex-shrink: 0; width: 44px; height: 26px; border-radius: var(--radius-pill);
  background: var(--surface-2); border: 1px solid var(--border);
  box-shadow: none;
  padding: 2px; display: flex; align-items: center;
  transition: background var(--dur-2) var(--ease);
}
.switch.on { background: var(--primary); border-color: var(--primary); }
.switch:disabled { opacity: 0.5; cursor: not-allowed; }
.switch-knob {
  width: 20px; height: 20px; border-radius: 50%;
  background: var(--switch-knob); box-shadow: var(--shadow-sm);
  transition: transform var(--dur-2) var(--ease);
}
.switch.on .switch-knob { transform: translateX(18px); }
.switch:active .switch-knob { width: 23px; }

.push-times {
  display: flex; align-items: center; flex-wrap: wrap; gap: 6px;
  margin-top: 15px; padding-top: 14px;
  border-top: 0.5px solid var(--separator);
}
.push-times-label { font-size: 12px; color: var(--text-soft); margin-right: 3px; }
.time-chip {
  font-size: 12px; font-weight: 500; color: var(--text);
  background: var(--surface-2); border: 1px solid var(--border);
  padding: 4px 9px; border-radius: var(--radius-pill);
}
.time-chip.sent { color: var(--on-primary); background: var(--success); border-color: var(--success); }

.push-warn {
  font-size: 12px; color: var(--warning); line-height: 1.5;
  background: var(--warning-soft); padding: 9px 11px;
  border-radius: var(--radius); margin-top: 13px;
}

.push-footer {
  display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-top: 13px;
}
.push-msg { font-size: 12px; color: var(--text-soft); }
</style>
