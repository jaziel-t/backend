<script setup>
import { ref } from 'vue'
import api from '../api'
import MarkdownIt from 'markdown-it'

const md = new MarkdownIt({ breaks: true, linkify: true })

const props = defineProps({
  milestone: { type: Object, required: true },
  projectId: { type: String, required: true },
})
const emit = defineEmits(['changed', 'deleted'])
const editing = ref(false)
const form = ref({ ...props.milestone })

function toggleStatus() {
  const next = props.milestone.status === '完成' ? '待办' : '完成'
  api.put(`/milestones/${props.milestone.id}`, { status: next }).then(() => emit('changed'))
}

async function save() {
  const payload = {
    title: form.value.title,
    description: form.value.description,
    due_date: form.value.due_date || null,
    status: form.value.status,
  }
  await api.put(`/milestones/${props.milestone.id}`, payload)
  editing.value = false
  emit('changed')
}

async function remove() {
  if (!confirm('确定删除这个节点吗？')) return
  await api.delete(`/milestones/${props.milestone.id}`)
  emit('deleted')
}
</script>

<template>
  <div class="card milestone" :class="{ done: milestone.status === '完成' }">
    <div class="m-top">
      <button class="check" @click="toggleStatus" :title="milestone.status === '完成' ? '标记为未完成' : '标记为完成'">
        <svg v-if="milestone.status === '完成'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>
      </button>
      <template v-if="!editing">
        <div class="m-body">
          <div class="m-title">{{ milestone.title }}</div>
          <div class="m-meta">
            <span class="tag tag-gray">{{ milestone.status }}</span>
            <span v-if="milestone.due_date" class="muted">预计 {{ milestone.due_date }}</span>
            <span v-if="milestone.completed_at" class="muted">完成于 {{ new Date(milestone.completed_at).toLocaleDateString('zh-CN') }}</span>
          </div>
          <div v-if="milestone.description" class="md-body m-desc" v-html="md.render(milestone.description || '')"></div>
        </div>
        <div class="m-actions">
          <button class="btn btn-sm" @click="editing = true">编辑</button>
          <button class="btn btn-sm btn-danger" @click="remove">删</button>
        </div>
      </template>
    </div>

    <div v-if="editing" class="m-edit">
      <div class="field">
        <label>节点标题</label>
        <input v-model="form.title" />
      </div>
      <div class="edit-row">
        <div class="field">
          <label>状态</label>
          <select v-model="form.status">
            <option>待办</option><option>进行中</option><option>完成</option><option>跳过</option>
          </select>
        </div>
        <div class="field">
          <label>预计日期</label>
          <input type="date" v-model="form.due_date" />
        </div>
      </div>
      <div class="field">
        <label>说明（支持 Markdown）</label>
        <textarea v-model="form.description" rows="3"></textarea>
      </div>
      <div class="edit-actions">
        <button class="btn btn-sm" @click="editing = false">取消</button>
        <button class="btn btn-sm btn-primary" @click="save">保存</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.milestone {
  padding: 14px 15px;
  margin-bottom: 11px;
  transition: opacity 0.15s;
}

.milestone.done {
  opacity: 0.66;
}

.m-top {
  display: flex;
  align-items: flex-start;
  gap: 13px;
}

.check {
  flex-shrink: 0;
  width: 23px;
  height: 23px;
  margin-top: 1px;
  border: 2px solid var(--check-border);
  border-radius: 50%;
  background: var(--surface);
  color: var(--on-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  transition: background 0.2s, border-color 0.2s, transform 0.12s;
}

.check:active {
  transform: scale(0.88);
}

.check svg {
  width: 14px;
  height: 14px;
}

.done .check {
  background: var(--success);
  border-color: var(--success);
}

.m-body {
  flex: 1;
  min-width: 0;
}

.m-title {
  font-weight: 600;
  font-size: 15px;
  line-height: 1.4;
}

.done .m-title {
  text-decoration: line-through;
  color: var(--text-soft);
}

.m-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 9px;
  margin-top: 7px;
  font-size: 12px;
}

.m-desc {
  margin-top: 10px;
  font-size: 13px;
  color: var(--text-soft);
}

.m-actions {
  display: flex;
  gap: 5px;
  flex-shrink: 0;
}

.m-edit {
  margin-top: 14px;
  padding-top: 14px;
  border-top: 0.5px solid var(--separator);
}

.edit-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.edit-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

@media (max-width: 560px) {
  .edit-row {
    grid-template-columns: 1fr;
  }
}
</style>
