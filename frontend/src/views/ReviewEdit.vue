<script setup>
import { ref, computed, onMounted } from 'vue'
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
const creatingProjects = ref(false)
const createdNotice = ref('')

const fields = [
  { key: 'summary', label: '总体总结', placeholder: '今天/这周整体感觉怎么样？' },
  { key: 'achievements', label: '完成事项', placeholder: '- 做完了什么\n- 推进了什么' },
  { key: 'blockers', label: '遇到的问题', placeholder: '- 卡在哪里了\n- 是什么原因' },
  { key: 'next_steps', label: '下一步计划', placeholder: '- 接下来要做什么' },
]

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
})

async function save() {
  saving.value = true
  createdNotice.value = ''
  try {
    const payload = { ...form.value, project_id: form.value.project_id || null }
    if (isEdit.value) {
      await api.put(`/reviews/${route.params.id}`, payload)
      router.push('/reviews')
      return
    }
    await api.post('/reviews', payload)
    // 新建复盘成功后再解析下一步计划建项目，编辑时不重复创建
    const steps = (form.value.next_steps || '').trim()
    if (steps) {
      creatingProjects.value = true
      try {
        const { data } = await api.post('/ai/next-steps', {
          next_steps: steps,
          period_date: form.value.period_date,
        }, { timeout: 60000 })
        const drafts = data.drafts || []
        if (drafts.length) {
          const { data: applied } = await api.post('/ai/apply', {
            items: drafts.map((d) => ({ kind: d.kind, payload: d.payload })),
          })
          // 写一个标记，列表页回来后显示提示
          sessionStorage.setItem('review_created_projects', String(applied.count || 0))
        }
      } catch (e) {
        // AI 建项目失败不影响复盘保存，静默放过
        console.warn('自动建项目失败', e)
      } finally {
        creatingProjects.value = false
      }
    }
    router.push('/reviews')
  } finally {
    saving.value = false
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
        <button class="btn" @click="router.push('/reviews')">取消</button>
        <button v-if="isEdit" class="btn btn-danger" @click="remove">删除</button>
        <button class="btn btn-primary" @click="save" :disabled="saving || creatingProjects">{{ creatingProjects ? '正在建项目...' : saving ? '保存中...' : '保存' }}</button>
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
