<script setup>
import { ref } from 'vue'
import MarkdownIt from 'markdown-it'
import api from '../api'
const md = new MarkdownIt({ breaks: true, linkify: true })
const props = defineProps({ review: { type: Object, required: true } })
const emit = defineEmits(['changed'])

const sections = [
  { key: 'summary', label: '总结' },
  { key: 'achievements', label: '完成事项' },
  { key: 'blockers', label: '遇到的问题' },
  { key: 'next_steps', label: '下一步计划' },
]

function moodClass(m) {
  return { '好': 'tag-green', '一般': 'tag-orange', '差': 'tag-red' }[m] || 'tag-gray'
}

// ---------- 预览详情窗：点卡片打开，窗内直接编辑 ----------
const previewOpen = ref(false)
const editing = ref(false)
const saving = ref(false)
const form = ref({})

function openPreview() {
  editing.value = false
  form.value = {
    review_type: props.review.review_type || '每日',
    period_date: props.review.period_date,
    mood: props.review.mood || '',
    summary: props.review.summary || '',
    achievements: props.review.achievements || '',
    blockers: props.review.blockers || '',
    next_steps: props.review.next_steps || '',
  }
  previewOpen.value = true
}

function closePreview() {
  if (saving.value) return
  previewOpen.value = false
  editing.value = false
}

async function save() {
  if (saving.value) return
  saving.value = true
  try {
    await api.put(`/reviews/${props.review.id}`, form.value)
    previewOpen.value = false
    editing.value = false
    emit('changed')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="card review-card clickable" role="button" tabindex="0" @click="openPreview" @keydown.enter.prevent="openPreview">
    <div class="r-top">
      <router-link :to="`/reviews/${review.id}`" class="r-title" @click.stop>{{ review.period_date }} 的{{ review.review_type }}复盘</router-link>
      <svg class="chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg>
    </div>
    <div class="r-tags" v-if="review.mood || review.review_type">
      <span v-if="review.mood" class="tag" :class="moodClass(review.mood)">状态 {{ review.mood }}</span>
      <span class="tag tag-gray">{{ review.review_type }}</span>
    </div>
    <div v-for="s in sections" :key="s.key" v-show="review[s.key]" class="r-section">
      <div class="r-label">{{ s.label }}</div>
      <div class="md-body" v-html="md.render(review[s.key] || '')"></div>
    </div>
  </div>

  <!-- 预览详情窗：点卡片打开，窗内直接编辑 -->
  <Teleport to="body">
    <transition name="modal">
      <div v-if="previewOpen" class="modal-mask" @click.self="closePreview">
        <div class="modal-sheet dialog" role="dialog" aria-modal="true" aria-label="复盘详情">
          <div class="modal-head">
            <div class="modal-title">{{ editing ? '编辑复盘' : '复盘详情' }}</div>
            <button class="modal-close" @click="closePreview" aria-label="关闭">×</button>
          </div>
          <div class="modal-body">
            <template v-if="!editing">
              <div class="pv-date">{{ review.period_date }} · {{ review.review_type }}复盘</div>
              <div class="pv-title">{{ review.period_date }} 的{{ review.review_type }}复盘</div>
              <div v-if="review.mood" class="pv-tags"><span class="tag" :class="moodClass(review.mood)">状态 {{ review.mood }}</span></div>
              <div v-for="s in sections" :key="s.key" v-show="review[s.key]" class="pv-section">
                <div class="r-label">{{ s.label }}</div>
                <div class="md-body" v-html="md.render(review[s.key] || '')"></div>
              </div>
            </template>
            <template v-else>
              <div class="form-grid">
                <div class="field">
                  <label>类型</label>
                  <select v-model="form.review_type"><option>每日</option><option>每周</option></select>
                </div>
                <div class="field">
                  <label>日期</label>
                  <input v-model="form.period_date" type="date" />
                </div>
                <div class="field">
                  <label>状态</label>
                  <select v-model="form.mood"><option value="">不填</option><option>好</option><option>一般</option><option>差</option></select>
                </div>
              </div>
              <div v-for="f in [
                { key: 'summary', label: '总体总结', placeholder: '整体感觉怎么样？' },
                { key: 'achievements', label: '完成事项', placeholder: '- 做完了什么' },
                { key: 'blockers', label: '遇到的问题', placeholder: '- 卡在哪里了' },
                { key: 'next_steps', label: '下一步计划', placeholder: '- 接下来要做什么' },
              ]" :key="f.key" class="field">
                <label>{{ f.label }}</label>
                <textarea v-model="form[f.key]" rows="4" :placeholder="f.placeholder"></textarea>
              </div>
            </template>
          </div>
          <div class="modal-foot">
            <template v-if="!editing">
              <span class="foot-spacer"></span>
              <button class="btn" @click="closePreview">关闭</button>
              <button class="btn btn-primary" @click="editing = true">编辑</button>
            </template>
            <template v-else>
              <button class="btn" @click="editing = false">取消</button>
              <button class="btn btn-primary" :disabled="saving" @click="save">{{ saving ? '保存中...' : '保存' }}</button>
            </template>
          </div>
        </div>
      </div>
    </transition>
  </Teleport>
</template>

<style scoped>
.review-card { transition: transform 0.12s, box-shadow 0.14s; }
.review-card.clickable { cursor: pointer; }
.review-card.clickable:hover { box-shadow: var(--shadow); transform: translateY(-1px); }
.review-card.clickable:active { transform: translateY(0); }

.r-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.r-title { font-size: 17px; font-weight: 600; letter-spacing: -0.3px; }
.chevron { flex-shrink: 0; width: 16px; height: 16px; color: #c7c7cc; }
.r-tags { display: flex; gap: 7px; margin-top: 10px; }
.r-section { margin-top: 16px; padding-top: 14px; border-top: 0.5px solid var(--separator); }
.r-section:first-of-type { border-top: none; padding-top: 0; }
.r-label { font-size: 12px; color: var(--text-soft); margin-bottom: 6px; font-weight: 600; letter-spacing: 0.2px; }

/* 预览详情窗 */
.modal-mask {
  position: fixed; inset: 0; z-index: 1000;
  background: var(--mask);
  -webkit-backdrop-filter: blur(2px); backdrop-filter: blur(2px);
  display: flex; align-items: center; justify-content: center;
}
.modal-sheet {
  width: min(560px, calc(100vw - 32px));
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
.pv-date { font-size: 12px; font-weight: 600; color: var(--text-soft); }
.pv-title { font-size: 18px; font-weight: 700; margin-top: 6px; line-height: 1.4; }
.pv-tags { margin-top: 10px; }
.pv-section { margin-top: 16px; padding-top: 14px; border-top: 0.5px solid var(--separator); }
.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0 14px; }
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
  .form-grid { grid-template-columns: 1fr; }
  .modal-mask { align-items: flex-end; }
  .modal-sheet { width: 100%; max-height: 82vh; border-radius: 20px 20px 0 0; }
}
</style>
