<script setup>
import { ref, computed, onMounted, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import api from '../api'

const route = useRoute()
const router = useRouter()

const categories = ref([])
const loading = ref(true)
const loadError = ref('')
const saving = ref(false)
const categoryTouched = ref(false)
const original = ref('')
const form = ref({ title: '', description: '', category: null, log_date: '', log_time: '' })

function localTimeKey(d) {
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}
function fmtTime(value) {
  return localTimeKey(new Date(value))
}
function snapshot(f) {
  return JSON.stringify([f.title, f.description, f.category, f.log_date, f.log_time])
}
const dirty = computed(() => !!original.value && snapshot(form.value) !== original.value)

// 按配置顺序匹配标题，首个命中的关键词就是分类
function autoCategory(title) {
  const value = (title || '').toLowerCase()
  for (const category of categories.value) {
    const keyword = (category.name || '').trim().toLowerCase()
    if (keyword && value.includes(keyword)) return category.name
  }
  return null
}

// 标题变化时，没手动改过分类就跟着重新匹配
watch(() => form.value.title, (title) => {
  if (!categoryTouched.value) form.value.category = autoCategory(title)
})

onMounted(async () => {
  try {
    const [{ data: log }, { data: cats }] = await Promise.all([
      api.get(`/logs/${route.params.id}`),
      api.get('/logs/categories'),
    ])
    categories.value = cats
    form.value = {
      title: log.title,
      description: log.description || '',
      category: log.category || null,
      log_date: log.log_date,
      log_time: fmtTime(log.logged_at),
    }
    // 等标题自动分类的 watch 跑完再记快照，避免一打开就算成有改动
    nextTick(() => { original.value = snapshot(form.value) })
  } catch {
    loadError.value = '记录加载失败，可能已被删除。'
  } finally {
    loading.value = false
  }
})

function resetCategory() {
  categoryTouched.value = false
  form.value.category = autoCategory(form.value.title)
}

function payload() {
  return {
    title: form.value.title.trim(),
    description: form.value.description.trim() || null,
    category: form.value.category || null,
    log_date: form.value.log_date,
    logged_at: new Date(`${form.value.log_date}T${form.value.log_time}:00`).toISOString(),
  }
}

// 返回时若有未保存改动，询问：确定=保存并返回，取消=放弃并返回
function goBack() {
  if (saving.value) return
  if (dirty.value && !confirm('有未保存的修改，确定要保存吗？\n\n点「确定」保存并返回，点「取消」放弃修改并返回。')) {
    router.push('/logs')
    return
  }
  save(true)
}

async function save(backAfter = false) {
  if (!form.value.title.trim() || saving.value) return
  saving.value = true
  loadError.value = ''
  try {
    await api.put(`/logs/${route.params.id}`, payload())
    original.value = snapshot(form.value)
    if (backAfter) router.push('/logs')
  } catch {
    loadError.value = '保存失败，稍后再试'
  } finally {
    saving.value = false
  }
}

async function remove() {
  if (!confirm(`删除「${form.value.title}」？`)) return
  try {
    await api.delete(`/logs/${route.params.id}`)
    router.push('/logs')
  } catch {
    loadError.value = '删除失败，稍后再试'
  }
}
</script>

<template>
  <div class="page edit-page">
    <div class="page-header edit-header">
      <div class="header-left">
        <button class="back-link" @click="goBack">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="m15 6-6 6 6 6"/></svg>
          记录
        </button>
        <span v-if="dirty" class="save-state">未保存</span>
      </div>
      <button class="text-action danger" @click="remove">删除</button>
    </div>

    <div v-if="loading" class="loading">加载中...</div>

    <article v-else class="post">
      <!-- 标题 -->
      <h1 class="post-title-wrap">
        <input v-model="form.title" class="post-title" placeholder="标题" aria-label="标题" />
      </h1>

      <!-- 元信息：时间、分类 -->
      <div class="post-meta">
        <div class="meta-item">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="17" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/></svg>
          <input v-model="form.log_date" type="date" class="meta-input" aria-label="日期" />
          <span class="meta-sep">·</span>
          <input v-model="form.log_time" type="time" class="meta-input meta-time" aria-label="时间" />
        </div>
        <div class="meta-item">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m20.6 13.4-7.2 7.2a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8Z"/><circle cx="7.5" cy="7.5" r="1.2"/></svg>
          <select v-model="form.category" class="meta-select" @change="categoryTouched = true" aria-label="分类">
            <option :value="null">未分类</option>
            <option v-for="c in categories" :key="c.id" :value="c.name">{{ c.name }}</option>
          </select>
          <button class="text-action recalc" @click="resetCategory">按标题重算</button>
        </div>
      </div>

      <div class="post-rule"></div>

      <!-- 正文：描述 -->
      <div class="post-body-head">正文</div>
      <textarea
        v-model="form.description"
        class="post-body"
        rows="16"
        placeholder="写下这件事的经过、结果和你的想法…"
        aria-label="描述"
      ></textarea>

      <div v-if="loadError" class="load-error">{{ loadError }}</div>

      <div class="post-actions">
        <button class="btn" @click="goBack">返回</button>
        <button class="btn btn-primary" :disabled="!form.title.trim() || saving" @click="save()">{{ saving ? '保存中...' : '保存' }}</button>
      </div>
    </article>
  </div>
</template>

<style scoped>
.edit-header {
  align-items: center;
  margin-bottom: 28px;
}
.header-left { display: flex; align-items: center; gap: 12px; }
.back-link {
  display: inline-flex; align-items: center; gap: 2px;
  padding: 0; border: 0; background: transparent;
  color: var(--link); font-size: 14px; font-weight: 600;
  cursor: pointer;
}
.back-link:hover { opacity: 0.75; }
.back-link svg { width: 17px; height: 17px; }
.save-state {
  font-size: 12px; font-weight: 600; color: var(--warning);
  background: var(--warning-soft); padding: 3px 9px; border-radius: var(--radius-pill);
}

.post { max-width: 720px; margin: 0 auto; }
.post-title-wrap { margin: 0 0 18px; }
.post-title {
  display: block; width: 100%; box-sizing: border-box;
  border: 0; padding: 0; background: transparent; outline: none;
  color: var(--text); font-size: 40px; font-weight: 600;
  line-height: 1.2; letter-spacing: -0.5px;
}
.post-title::placeholder { color: var(--text-faint); }

.post-meta { display: flex; flex-wrap: wrap; gap: 10px 22px; }
.meta-item {
  display: inline-flex; align-items: center; gap: 7px;
  color: var(--text-soft); font-size: 13px;
}
.meta-item svg { width: 16px; height: 16px; flex-shrink: 0; }
.meta-input, .meta-select {
  border: 0; background: transparent; outline: none;
  color: var(--text-soft); font-size: 13px; font-weight: 600;
  padding: 2px 0; cursor: pointer;
}
.meta-input { width: 118px; }
.meta-time { width: 68px; }
.meta-select { width: auto; max-width: 160px; appearance: none; padding-right: 2px; }
.meta-select:focus, .meta-input:focus { color: var(--link); }
.meta-sep { color: var(--text-faint); }
.recalc { font-size: 12px; }

.post-rule { height: 1px; background: var(--separator); margin: 24px 0 26px; }
.post-body-head {
  font-size: 12px; font-weight: 600; color: var(--text-faint);
  margin-bottom: 10px;
}
.post-body {
  display: block; width: 100%; box-sizing: border-box;
  border: 0; background: transparent; outline: none; resize: vertical;
  color: var(--text); font-size: 17px; line-height: 1.9;
  min-height: 420px; padding: 0;
}
.post-body::placeholder { color: var(--text-faint); }

.load-error { font-size: 12px; color: var(--danger); margin-top: 12px; }
.post-actions {
  display: flex; justify-content: flex-end; gap: 10px;
  margin-top: 28px; padding-top: 22px; border-top: 1px solid var(--separator);
}

@media (max-width: 560px) {
  .post-title { font-size: 30px; }
  .post-body { font-size: 16px; line-height: 1.8; }
  .post-meta { gap: 10px 14px; }
}
</style>
