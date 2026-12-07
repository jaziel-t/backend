<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import api from '../api'

const route = useRoute()

const projects = ref([])
const loading = ref(true)
const showForm = ref(false)
const editing = ref(null)
const form = ref({ name: '', description: '', status: '规划中', priority: '中', start_date: '', target_date: '' })
const filter = ref('全部')

// 预览详情窗
const preview = ref(null)
const previewEditing = ref(false)
const previewForm = ref({})
const saving = ref(false)

const filtered = computed(() => {
  if (filter.value === '全部') return projects.value
  return projects.value.filter((p) => p.status === filter.value)
})

const statusOptions = ['规划中', '进行中', '暂停', '完成', '归档']

async function changeStatus(p, newStatus) {
  if (newStatus === p.status) return
  const old = p.status
  p.status = newStatus  // 乐观更新
  try {
    await api.put(`/projects/${p.id}`, { status: newStatus })
  } catch (e) {
    p.status = old  // 失败回滚
    alert('状态更新失败，已恢复')
  }
}

function statusClass(s) {
  return { '进行中': 'tag-orange', '完成': 'tag-green', '规划中': 'tag-gray', '暂停': 'tag-red', '归档': 'tag-gray' }[s] || 'tag-gray'
}

function priorityClass(p) {
  return { '高': 'tag-red', '中': 'tag-orange', '低': 'tag-gray' }[p] || 'tag-gray'
}

async function load() {
  loading.value = true
  try {
    const { data } = await api.get('/projects')
    projects.value = data
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = null
  form.value = { name: '', description: '', status: '规划中', priority: '中', start_date: '', target_date: '' }
  showForm.value = true
}

function openEdit(p) {
  editing.value = p.id
  form.value = {
    name: p.name,
    description: p.description || '',
    status: p.status,
    priority: p.priority,
    start_date: p.start_date || '',
    target_date: p.target_date || '',
  }
  showForm.value = true
}

async function save() {
  const payload = { ...form.value }
  for (const k of ['start_date', 'target_date']) {
    if (!payload[k]) payload[k] = null
  }
  if (editing.value) {
    await api.put(`/projects/${editing.value}`, payload)
  } else {
    await api.post('/projects', payload)
  }
  showForm.value = false
  await load()
}

async function remove(p) {
  if (!confirm(`确定删除项目「${p.name}」吗？里面的节点也会一起删掉。`)) return
  await api.delete(`/projects/${p.id}`)
  await load()
}

// ---------- 预览详情窗 ----------
function openPreview(p) {
  preview.value = p
  previewEditing.value = false
  previewForm.value = {
    name: p.name,
    description: p.description || '',
    status: p.status,
    priority: p.priority,
    start_date: p.start_date || '',
    target_date: p.target_date || '',
  }
}

function closePreview() {
  if (saving.value) return
  preview.value = null
  previewEditing.value = false
}

async function savePreview() {
  if (!previewForm.value.name.trim() || saving.value) return
  saving.value = true
  try {
    const payload = { ...previewForm.value }
    for (const k of ['start_date', 'target_date']) {
      if (!payload[k]) payload[k] = null
    }
    await api.put(`/projects/${preview.value.id}`, payload)
    preview.value = null
    previewEditing.value = false
    await load()
  } catch {
    // 保留编辑态让用户看到表单
  } finally {
    saving.value = false
  }
}

async function removePreview() {
  if (!preview.value || !confirm(`确定删除项目「${preview.value.name}」吗？里面的节点也会一起删掉。`)) return
  await api.delete(`/projects/${preview.value.id}`)
  preview.value = null
  previewEditing.value = false
  await load()
}

onMounted(() => {
  load()
  if (route.query.new === '1') openCreate()
})
</script>

<template>
  <div class="page">
    <div class="page-header">
      <h1 class="page-title">项目</h1>
      <button class="btn btn-primary" @click="openCreate">+ 新建</button>
    </div>

    <div v-if="showForm" class="card form-card">
      <div class="form-title">{{ editing ? '编辑项目' : '新建项目' }}</div>
      <div class="form-grid">
        <div class="field">
          <label>项目名称 *</label>
          <input v-model="form.name" placeholder="例如：面试作品集网站" />
        </div>
        <div class="field">
          <label>状态</label>
          <select v-model="form.status">
            <option>规划中</option><option>进行中</option><option>暂停</option><option>完成</option><option>归档</option>
          </select>
        </div>
        <div class="field">
          <label>优先级</label>
          <select v-model="form.priority">
            <option>高</option><option>中</option><option>低</option>
          </select>
        </div>
        <div class="field">
          <label>开始日期</label>
          <input type="date" v-model="form.start_date" />
        </div>
        <div class="field">
          <label>目标日期</label>
          <input type="date" v-model="form.target_date" />
        </div>
      </div>
      <div class="field">
        <label>描述</label>
        <textarea v-model="form.description" placeholder="简单说说这个项目要做什么"></textarea>
      </div>
      <div class="form-actions">
        <button class="btn" @click="showForm = false">取消</button>
        <button class="btn btn-primary" @click="save" :disabled="!form.name.trim()">保存</button>
      </div>
    </div>

    <div class="filters-wrap">
      <div class="segmented filters">
        <button
          v-for="f in ['全部', '规划中', '进行中', '暂停', '完成']"
          :key="f"
          :class="{ active: filter === f }"
          @click="filter = f"
        >{{ f }}</button>
      </div>
    </div>

    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="filtered.length === 0" class="empty">这里还没有项目，点右上角新建一个吧。</div>

    <div
      v-for="p in filtered"
      :key="p.id"
      class="card project-card clickable"
      role="button"
      tabindex="0"
      @click="openPreview(p)"
      @keydown.enter.prevent="openPreview(p)"
    >
      <div class="card-top">
        <router-link :to="`/projects/${p.id}`" class="project-name" @click.stop>{{ p.name }}</router-link>
        <div class="card-actions">
          <button class="text-action" @click.stop="openEdit(p)">编辑</button>
          <button class="text-action danger" @click.stop="remove(p)">删除</button>
        </div>
      </div>
      <div class="tags">
        <select class="status-select" :class="statusClass(p.status)" :value="p.status" @click.stop @change="changeStatus(p, $event.target.value)" title="切换状态">
          <option v-for="s in statusOptions" :key="s" :value="s">{{ s }}</option>
        </select>
        <span class="tag" :class="priorityClass(p.priority)">{{ p.priority }}优先级</span>
        <span class="tag tag-gray" v-if="p.target_date">目标 {{ p.target_date }}</span>
      </div>
      <div class="muted desc">{{ p.description || '暂无描述' }}</div>
    </div>
  </div>

  <!-- 预览详情窗：点卡片打开，窗内直接编辑；标题链接仍进详情页 -->
  <Teleport to="body">
    <transition name="modal">
      <div v-if="preview" class="modal-mask" @click.self="closePreview">
        <div class="modal-sheet dialog" role="dialog" aria-modal="true" aria-label="项目详情">
          <div class="modal-head">
            <div class="modal-title">{{ previewEditing ? '编辑项目' : '项目详情' }}</div>
            <button class="modal-close" @click="closePreview" aria-label="关闭">×</button>
          </div>
          <div class="modal-body">
            <template v-if="!previewEditing">
              <div class="pv-title">{{ preview.name }}</div>
              <div class="pv-meta">
                <span class="tag" :class="statusClass(preview.status)">{{ preview.status }}</span>
                <span class="tag" :class="priorityClass(preview.priority)">{{ preview.priority }}优先级</span>
                <span v-if="preview.start_date" class="muted">开始 {{ preview.start_date }}</span>
                <span v-if="preview.target_date" class="muted">目标 {{ preview.target_date }}</span>
              </div>
              <div v-if="preview.description" class="pv-desc">{{ preview.description }}</div>
              <div v-else class="pv-empty">（暂无描述）</div>
              <router-link :to="`/projects/${preview.id}`" class="pv-detail-link" @click="closePreview">查看里程碑和详情 →</router-link>
            </template>
            <template v-else>
              <div class="form-grid">
                <div class="field">
                  <label>项目名称 *</label>
                  <input v-model="previewForm.name" placeholder="名称" />
                </div>
                <div class="field">
                  <label>状态</label>
                  <select v-model="previewForm.status">
                    <option>规划中</option><option>进行中</option><option>暂停</option><option>完成</option><option>归档</option>
                  </select>
                </div>
                <div class="field">
                  <label>优先级</label>
                  <select v-model="previewForm.priority"><option>高</option><option>中</option><option>低</option></select>
                </div>
                <div class="field">
                  <label>开始日期</label>
                  <input type="date" v-model="previewForm.start_date" />
                </div>
                <div class="field">
                  <label>目标日期</label>
                  <input type="date" v-model="previewForm.target_date" />
                </div>
              </div>
              <div class="field">
                <label>描述</label>
                <textarea v-model="previewForm.description" rows="4"></textarea>
              </div>
            </template>
          </div>
          <div class="modal-foot">
            <template v-if="!previewEditing">
              <button class="text-action danger" @click="removePreview">删除</button>
              <span class="foot-spacer"></span>
              <button class="btn" @click="closePreview">关闭</button>
              <button class="btn btn-primary" @click="previewEditing = true">编辑</button>
            </template>
            <template v-else>
              <button class="btn" @click="previewEditing = false">取消</button>
              <button class="btn btn-primary" :disabled="saving || !previewForm.name.trim()" @click="savePreview">{{ saving ? '保存中...' : '保存' }}</button>
            </template>
          </div>
        </div>
      </div>
    </transition>
  </Teleport>
</template>

<style scoped>
.form-card {
  animation: rise 0.22s ease;
}

@keyframes rise {
  from { opacity: 0; transform: translateY(-6px); }
  to { opacity: 1; transform: translateY(0); }
}

.form-title {
  font-size: 18px;
  font-weight: 700;
  letter-spacing: -0.3px;
  margin-bottom: 18px;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 16px;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 4px;
}

.filters-wrap {
  margin-bottom: 16px;
  overflow-x: auto;
  padding-bottom: 2px;
}

.filters {
  max-width: 100%;
}

.project-card {
  transition: transform 0.12s, box-shadow 0.14s;
}
.project-card.clickable { cursor: pointer; }
.project-card.clickable:hover { box-shadow: var(--shadow); transform: translateY(-1px); }
.project-card.clickable:active { transform: translateY(0); }

.card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.project-name {
  font-size: 17px;
  font-weight: 600;
  letter-spacing: -0.3px;
}

.card-actions {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 4px;
}

.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 10px;
}

.desc {
  margin-top: 10px;
  font-size: 14px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.status-select {
  appearance: none;
  -webkit-appearance: none;
  border: none;
  cursor: pointer;
  font-size: 12px;
  font-weight: 600;
  padding: 4px 20px 4px 10px;
  border-radius: 10px;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%2386868b' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 5px center;
  background-size: 11px;
}
.status-select:active { opacity: 0.7; }

/* 预览详情窗 */
.modal-mask {
  position: fixed; inset: 0; z-index: 1000;
  background: var(--mask);
  -webkit-backdrop-filter: blur(2px); backdrop-filter: blur(2px);
  display: flex; align-items: center; justify-content: center;
}
.modal-sheet {
  width: min(480px, calc(100vw - 32px));
  max-height: 84vh; overflow-y: auto;
  background: var(--surface);
  border-radius: var(--radius-lg);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-lg);
  display: flex; flex-direction: column;
}
.modal-head {
  display: flex; align-items: center; justify-content: space-between;
  padding: 16px 18px 12px;
  border-bottom: 0.5px solid var(--separator);
}
.modal-title { font-size: 16px; font-weight: 700; color: var(--text); }
.modal-close {
  flex-shrink: 0; width: 30px; height: 30px; border-radius: 50%;
  background: var(--btn-bg); color: var(--text-soft);
  border: 1px solid var(--border); box-shadow: var(--btn-shadow);
  font-size: 20px; line-height: 1;
}
.modal-body { padding: 16px 18px; }
.pv-title { font-size: 19px; font-weight: 700; letter-spacing: -0.3px; line-height: 1.4; }
.pv-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; margin-top: 10px; font-size: 12px; }
.pv-desc { font-size: 14px; color: var(--text); margin-top: 14px; white-space: pre-wrap; line-height: 1.7; }
.pv-empty { font-size: 13px; color: var(--text-faint); margin-top: 14px; }
.pv-detail-link {
  display: inline-block; margin-top: 18px;
  font-size: 13px; font-weight: 600; color: var(--primary);
}
.modal-foot {
  display: flex; align-items: center; gap: 10px;
  padding: 12px 18px calc(16px + env(safe-area-inset-bottom));
  border-top: 0.5px solid var(--separator);
}
.foot-spacer { flex: 1; }
.modal-enter-active, .modal-leave-active { transition: opacity 0.18s ease; }
.modal-enter-active .modal-sheet, .modal-leave-active .modal-sheet { transition: transform 0.18s var(--ease); }
.modal-enter-from, .modal-leave-to { opacity: 0; }
.modal-enter-from .modal-sheet, .modal-leave-to .modal-sheet { transform: translateY(12px) scale(0.98); }

@media (max-width: 560px) {
  .form-grid {
    grid-template-columns: 1fr;
  }
  .modal-mask { align-items: flex-end; }
  .modal-sheet { width: 100%; max-height: 82vh; border-radius: 20px 20px 0 0; }
}
</style>
