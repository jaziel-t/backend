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

onMounted(async () => {
  try {
    const { data } = await api.get('/ai/config')
    content.value = data.content || ''
  } catch (e) {
    error.value = '配置加载失败，稍后再试'
  } finally {
    loading.value = false
  }
})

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
  flex-shrink: 0; width: 30px; height: 30px; border-radius: 9px;
  background: var(--primary); color: #fff;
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
  padding: 6px 10px; border-radius: 8px;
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
</style>
