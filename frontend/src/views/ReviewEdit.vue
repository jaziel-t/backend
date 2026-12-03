<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import api from '../api'
import MarkdownIt from 'markdown-it'

const md = new MarkdownIt({ breaks: true, linkify: true })
const route = useRoute()
const router = useRouter()
const isEdit = computed(() => Boolean(route.params.id))

const form = ref({
  review_type: '每日',
  period_date: new Date().toISOString().slice(0, 10),
  summary: '',
  achievements: '',
  blockers: '',
  next_steps: '',
  mood: '',
  project_id: '',
})
const projects = ref([])
const previewKey = ref('summary')
const saving = ref(false)
const saved = ref(false)          // 复盘已保存，可展示下一步草稿
const planDrafts = ref([])        // 下一步计划拆出的草稿
const planLoading = ref(false)
const planError = ref('')
const planApplied = ref('')
const applyingPlan = ref(false)
const checkedDrafts = computed(() => planDrafts.value.filter((d) => d.checked))
const mergedNotice = ref('')

const fields = [
  { key: 'summary', label: '总体总结', placeholder: '今天/这周整体感觉怎么样？' },
  { key: 'achievements', label: '完成事项', placeholder: '- 做完了什么\n- 推进了什么' },
  { key: 'blockers', label: '遇到的问题', placeholder: '- 卡在哪里了\n- 是什么原因' },
  { key: 'next_steps', label: '下一步计划', placeholder: '- 接下来要做什么' },
]

// 草稿在「项目」和「学习任务」之间切换时，重建 payload
function switchDraftKind(d, kind) {
  const due = d.payload.due_date || d.payload.target_date || null
  d.kind = kind
  if (kind === 'project') {
    d.payload = { name: d.payload.title || d.payload.name || '', status: '规划中', priority: '中', target_date: due }
  } else {
    d.payload = { title: d.payload.name || d.payload.title || '', category: '', status: '待学', progress: 0, due_date: due }
  }
}

// 打开复盘时，把这一天随手记的事并进「完成事项」。
// 用固定的行前缀去重，同一条记录重复打开不会重复塞。
function logLine(log) {
  const time = new Date(log.logged_at).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false })
  return `- [即时记录 ${time}] ${log.title}`
}

async function mergeLogs(periodDate) {
  mergedNotice.value = ''
  if (!periodDate) return
  try {
    const { data } = await api.get('/logs', { params: { log_date: periodDate } })
    if (!data.length) return
    const current = String(form.value.achievements || '')
    const additions = []
    for (const log of data) {
      const line = logLine(log)
      if (current.includes(line) || additions.some((x) => x.includes(line))) continue
      const block = log.description
        ? `${line}\n  ${String(log.description).replace(/\n/g, '\n  ')}`
        : line
      additions.push(block)
    }
    if (!additions.length) return
    form.value.achievements = [current.trim(), additions.join('\n')].filter(Boolean).join('\n')
    mergedNotice.value = `已并入 ${additions.length} 条即时记录`
  } catch {
    // 记录读取失败不影响复盘本身
  }
}

watch(() => form.value.period_date, (d) => { mergeLogs(d) })

onMounted(async () => {
  const { data } = await api.get('/projects')
  projects.value = data
  if (isEdit.value) {
    const { data: review } = await api.get(`/reviews/${route.params.id}`)
    form.value = { ...review, project_id: review.project_id || '' }
  } else {
    // AI 生成的复盘草稿，读一次就清掉
    const cached = sessionStorage.getItem('ai_review_draft')
    if (cached) {
      try {
        form.value = { ...form.value, ...JSON.parse(cached) }
      } catch (e) {
        // 草稿坏了就忽略
      }
      sessionStorage.removeItem('ai_review_draft')
    }
  }
  await mergeLogs(form.value.period_date)
})

async function save() {
  saving.value = true
  planError.value = ''
  try {
    const payload = { ...form.value, project_id: form.value.project_id || null }
    if (isEdit.value) {
      await api.put(`/reviews/${route.params.id}`, payload)
    } else {
      await api.post('/reviews', payload)
    }
    // 复盘保存成功后，停在页面展示下一步计划的草稿，让用户编辑确认
    saved.value = true
    await genPlanDrafts()
  } finally {
    saving.value = false
  }
}

async function genPlanDrafts() {
  const steps = (form.value.next_steps || '').trim()
  planDrafts.value = []
  planApplied.value = ''
  if (!steps) return
  planLoading.value = true
  planError.value = ''
  try {
    const { data } = await api.post('/ai/next-steps', {
      next_steps: steps,
      period_date: form.value.period_date,
    }, { timeout: 60000 })
    planDrafts.value = (data.drafts || []).map((d) => ({
      ...d,
      checked: d.confidence !== 'low',
      title: d.kind === 'project' ? d.payload.name : d.payload.title,
      date: d.kind === 'project' ? d.payload.target_date : d.payload.due_date,
    }))
    if (!planDrafts.value.length) {
      planError.value = '没识别出需要单独跟进的目标，这条计划可以不建条目。'
    }
  } catch (e) {
    const detail = e.response?.data?.detail
    planError.value = typeof detail === 'string' ? detail : (detail?.message || '识别失败，可以手动新建')
  } finally {
    planLoading.value = false
  }
}

// 同步草稿卡片上的标题和日期输入到 payload
function syncDraft(d) {
  if (d.kind === 'project') {
    d.payload.name = d.title
    d.payload.target_date = d.date || null
  } else {
    d.payload.title = d.title
    d.payload.due_date = d.date || null
  }
}

async function applyPlan() {
  const picked = checkedDrafts.value
  if (!picked.length || applyingPlan.value) return
  picked.forEach(syncDraft)
  applyingPlan.value = true
  planError.value = ''
  try {
    const { data } = await api.post('/ai/apply', {
      items: picked.map((d) => ({ kind: d.kind, payload: d.payload })),
    })
    planDrafts.value = planDrafts.value.filter((d) => !d.checked)
    planApplied.value = `已写入 ${data.count} 条`
  } catch (e) {
    const detail = e.response?.data?.detail
    planError.value = typeof detail === 'string' ? detail : (detail?.message || '写入失败，稍后再试')
  } finally {
    applyingPlan.value = false
  }
}

async function remove() {
  if (!confirm('确定删除这条复盘吗？')) return
  await api.delete(`/reviews/${route.params.id}`)
  router.push('/reviews')
}
</script>

<template>
  <div class="page">
    <div class="page-header edit-header">
      <div class="header-left">
        <router-link to="/reviews" class="back-link">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m15 6-6 6 6 6"/></svg>
          复盘
        </router-link>
        <h1 class="page-title">{{ isEdit ? '编辑复盘' : '写复盘' }}</h1>
      </div>
    </div>

    <div class="card form-card">
      <div class="basic-grid">
        <div class="field">
          <label>类型</label>
          <select v-model="form.review_type">
            <option>每日</option><option>每周</option>
          </select>
        </div>
        <div class="field">
          <label>日期</label>
          <input type="date" v-model="form.period_date" />
        </div>
        <div class="field">
          <label>状态</label>
          <select v-model="form.mood">
            <option value="">不填</option><option>好</option><option>一般</option><option>差</option>
          </select>
        </div>
        <div class="field">
          <label>关联项目（可选）</label>
          <select v-model="form.project_id">
            <option value="">不关联</option>
            <option v-for="p in projects" :key="p.id" :value="p.id">{{ p.name }}</option>
          </select>
        </div>
      </div>

      <div class="editor-tabs-wrap">
        <div class="segmented editor-tabs">
          <button
            v-for="f in fields"
            :key="f.key"
            :class="{ active: previewKey === f.key }"
            @click="previewKey = f.key"
          >{{ f.label }}</button>
        </div>
      </div>

      <div v-if="mergedNotice" class="merged-notice">{{ mergedNotice }} · 在「完成事项」里可继续改</div>

      <div class="field">
        <label>{{ fields.find(f => f.key === previewKey).label }}（支持 Markdown）</label>
        <textarea
          v-model="form[previewKey]"
          :placeholder="fields.find(f => f.key === previewKey).placeholder"
          rows="7"
        ></textarea>
      </div>

      <div class="preview-box">
        <div class="preview-label">实时预览</div>
        <div v-if="form[previewKey]" class="md-body" v-html="md.render(form[previewKey] || '')"></div>
        <div v-else class="muted preview-empty">左边写点东西，这里会实时显示效果。</div>
      </div>

      <div class="form-actions">
        <button class="btn" @click="router.push('/reviews')">{{ saved ? '完成' : '取消' }}</button>
        <button v-if="isEdit" class="btn btn-danger" @click="remove">删除</button>
        <button v-if="!saved" class="btn btn-primary" @click="save" :disabled="saving">{{ saving ? '保存中...' : '保存' }}</button>
      </div>
    </div>

    <!-- 下一步计划草稿：保存后展示，编辑确认再写入 -->
    <div v-if="saved" class="card plan-card">
      <div class="plan-head">
        <div class="plan-title">下一步计划 · 确认后写入</div>
        <button class="btn btn-sm" :disabled="planLoading" @click="genPlanDrafts">{{ planLoading ? '识别中...' : '重新识别' }}</button>
      </div>
      <div v-if="planLoading" class="muted plan-msg">正在从你写的计划里识别目标...</div>
      <div v-if="planError" class="plan-error">{{ planError }}</div>
      <template v-if="planDrafts.length">
        <div v-for="(d, i) in planDrafts" :key="d.id" class="plan-item" :class="{ unchecked: !d.checked }">
          <label class="plan-check">
            <input type="checkbox" v-model="d.checked" />
            <span class="checkbox-box"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5L20 7"/></svg></span>
          </label>
          <div class="plan-body">
            <input class="plan-title-input" v-model="d.title" placeholder="标题" />
            <div class="plan-meta">
              <select class="plan-kind" :value="d.kind" @change="switchDraftKind(d, $event.target.value)">
                <option value="project">写入项目</option>
                <option value="study_task">写入学习任务</option>
              </select>
              <input class="plan-date" type="date" v-model="d.date" />
            </div>
            <div v-if="d.reason" class="plan-reason">{{ d.reason }}</div>
          </div>
        </div>
        <button class="btn btn-primary plan-apply" :disabled="!checkedDrafts.length || applyingPlan" @click="applyPlan">
          {{ applyingPlan ? '写入中...' : `写入选中的 ${checkedDrafts.length} 条` }}
        </button>
      </template>
      <div v-if="planApplied" class="plan-applied">{{ planApplied }}</div>
      <div class="plan-foot">
        <router-link to="/projects">去项目页</router-link>
        <router-link to="/study">去学习页</router-link>
      </div>
    </div>

    <div class="card tip">
      <div class="tip-title">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>
        Markdown 小抄
      </div>
      <div class="muted tip-body"># 标题　**加粗**　- 列表　&gt; 引用　`代码`</div>
    </div>
  </div>
</template>

<style scoped>
.edit-header {
  align-items: flex-end;
}

.header-left {
  min-width: 0;
}

.back-link {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  color: var(--primary);
  font-size: 14px;
  font-weight: 500;
  margin-bottom: 6px;
}

.back-link svg {
  width: 17px;
  height: 17px;
}

.basic-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 14px;
  margin-bottom: 8px;
}

.editor-tabs-wrap {
  overflow-x: auto;
  padding-bottom: 4px;
  margin: 6px 0 18px;
}

.editor-tabs {
  width: max-content;
}

.merged-notice {
  font-size: 12px; font-weight: 600; color: var(--success);
  background: var(--success-soft); border-radius: 10px;
  padding: 9px 12px; margin-bottom: 14px;
}
.preview-box {
  background: var(--surface-2);
  border-radius: var(--radius-sm);
  padding: 14px 15px;
  min-height: 80px;
}

.preview-label {
  font-size: 12px;
  color: var(--text-soft);
  font-weight: 600;
  margin-bottom: 10px;
  text-transform: uppercase;
  letter-spacing: 0.4px;
}

.preview-empty {
  font-size: 14px;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 20px;
}

.plan-card { margin-top: 16px; animation: rise 0.22s ease; }
@keyframes rise {
  from { opacity: 0; transform: translateY(-6px); }
  to { opacity: 1; transform: translateY(0); }
}
.plan-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px; }
.plan-title { font-size: 16px; font-weight: 700; letter-spacing: -0.3px; }
.plan-msg { font-size: 13px; padding: 10px 0; }
.plan-error { font-size: 12px; color: var(--danger); padding: 8px 0; }
.plan-item {
  display: flex; gap: 10px; align-items: flex-start;
  padding: 11px; border-radius: 12px; background: var(--surface-2);
  margin-bottom: 9px;
}
.plan-item.unchecked { opacity: 0.5; }
.plan-check { flex-shrink: 0; padding-top: 2px; cursor: pointer; }
.plan-check input { position: absolute; opacity: 0; width: 0; height: 0; }
.checkbox-box {
  display: flex; align-items: center; justify-content: center;
  width: 19px; height: 19px; border-radius: 6px;
  border: 1.5px solid #c7c7cc; color: #fff; transition: all 0.15s;
}
.checkbox-box svg { width: 12px; height: 12px; opacity: 0; }
.plan-check input:checked + .checkbox-box { background: var(--primary); border-color: var(--primary); }
.plan-check input:checked + .checkbox-box svg { opacity: 1; }
.plan-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 8px; }
.plan-title-input {
  width: 100%; border: none; border-bottom: 0.5px solid var(--separator);
  background: transparent; font-size: 14px; font-weight: 600; color: var(--text);
  padding: 2px 0; outline: none;
}
.plan-title-input:focus { border-bottom-color: var(--primary); }
.plan-meta { display: flex; gap: 8px; }
.plan-kind {
  border: 1px solid var(--separator); border-radius: 8px;
  padding: 4px 8px; font-size: 12px; background: var(--surface); color: var(--text);
  outline: none;
}
.plan-date {
  flex: 1; min-width: 0;
  border: 1px solid var(--separator); border-radius: 8px;
  padding: 4px 8px; font-size: 12px; background: var(--surface); color: var(--text-soft);
  outline: none;
}
.plan-reason { font-size: 11px; color: var(--text-soft); }
.plan-apply { width: 100%; margin-top: 4px; }
.plan-applied { font-size: 13px; color: var(--success); text-align: center; margin-top: 10px; font-weight: 600; }
.plan-foot { display: flex; justify-content: center; gap: 20px; margin-top: 14px; }
.plan-foot a { font-size: 12px; color: var(--primary); }

.tip {
  font-size: 13px;
  background: var(--primary-soft);
}

.tip-title {
  display: flex;
  align-items: center;
  gap: 7px;
  font-weight: 600;
  color: var(--primary);
}

.tip-title svg {
  width: 17px;
  height: 17px;
}

.tip-body {
  margin-top: 8px;
  font-size: 13px;
  color: var(--text-soft);
  line-height: 1.9;
}

@media (max-width: 560px) {
  .basic-grid {
    grid-template-columns: 1fr;
  }
}
</style>
