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
  }
})

async function save() {
  saving.value = true
  try {
    const payload = { ...form.value, project_id: form.value.project_id || null }
    if (isEdit.value) {
      await api.put(`/reviews/${route.params.id}`, payload)
    } else {
      await api.post('/reviews', payload)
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
    <div class="page-header">
      <router-link to="/reviews" class="back-link">← 返回复盘列表</router-link>
      <h1 class="page-title">{{ isEdit ? '编辑复盘' : '写复盘' }}</h1>
    </div>

    <div class="card">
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

      <div class="editor-tabs">
        <button
          v-for="f in fields"
          :key="f.key"
          class="editor-tab"
          :class="{ active: previewKey === f.key }"
          @click="previewKey = f.key"
        >{{ f.label }}</button>
      </div>

      <div class="field">
        <label>{{ fields.find(f => f.key === previewKey).label }}（支持 Markdown）</label>
        <textarea
          v-model="form[previewKey]"
          :placeholder="fields.find(f => f.key === previewKey).placeholder"
          rows="8"
        ></textarea>
      </div>

      <div class="preview-box">
        <div class="preview-label">预览</div>
        <div v-if="form[previewKey]" class="md-body" v-html="md.render(form[previewKey] || '')"></div>
        <div v-else class="muted">左边写点东西，这里会实时显示效果。</div>
      </div>

      <div class="form-actions">
        <button class="btn" @click="router.push('/reviews')">取消</button>
        <button v-if="isEdit" class="btn btn-danger" @click="remove">删除</button>
        <button class="btn btn-primary" @click="save" :disabled="saving">{{ saving ? '保存中...' : '保存' }}</button>
      </div>
    </div>

    <div class="tip card">
      <strong>Markdown 小抄</strong>
      <div class="muted"># 标题　加粗：**文字**　列表：- 项目　引用：&gt; 文字　代码：`代码`</div>
    </div>
  </div>
</template>

<style scoped>
.back-link {
  display: inline-block;
  color: var(--text-soft);
  font-size: 13px;
  margin-bottom: 4px;
}

.back-link:hover {
  color: var(--primary);
}

.basic-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 16px;
  margin-bottom: 8px;
}

.editor-tabs {
  display: flex;
  gap: 4px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 16px;
  overflow-x: auto;
}

.editor-tab {
  border: none;
  background: none;
  color: var(--text-soft);
  padding: 8px 14px;
  white-space: nowrap;
  border-bottom: 2px solid transparent;
}

.editor-tab.active {
  color: var(--primary);
  border-bottom-color: var(--primary);
  font-weight: 500;
}

.preview-box {
  border: 1px dashed var(--border);
  border-radius: 8px;
  padding: 14px;
  background: #fafbfc;
  min-height: 80px;
}

.preview-label {
  font-size: 12px;
  color: var(--text-soft);
  margin-bottom: 8px;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 18px;
}

.tip {
  font-size: 13px;
}

.tip .muted {
  margin-top: 6px;
  line-height: 2;
}

@media (max-width: 560px) {
  .basic-grid {
    grid-template-columns: 1fr;
  }
}
</style>
