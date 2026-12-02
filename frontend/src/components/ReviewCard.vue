<script setup>
import MarkdownIt from 'markdown-it'
const md = new MarkdownIt({ breaks: true, linkify: true })
defineProps({ review: { type: Object, required: true } })

const sections = [
  { key: 'summary', label: '总结' },
  { key: 'achievements', label: '完成事项' },
  { key: 'blockers', label: '遇到的问题' },
  { key: 'next_steps', label: '下一步计划' },
]

function moodClass(m) {
  return { '好': 'tag-green', '一般': 'tag-orange', '差': 'tag-red' }[m] || 'tag-gray'
}
</script>

<template>
  <div class="card review-card">
    <div class="r-top">
      <router-link :to="`/reviews/${review.id}`" class="r-title">
        {{ review.period_date }} 的{{ review.review_type }}复盘
      </router-link>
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
</template>

<style scoped>
.review-card {
  transition: transform 0.12s;
}

.r-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.r-title {
  font-size: 17px;
  font-weight: 600;
  letter-spacing: -0.3px;
}

.chevron {
  flex-shrink: 0;
  width: 16px;
  height: 16px;
  color: #c7c7cc;
}

.r-tags {
  display: flex;
  gap: 7px;
  margin-top: 10px;
}

.r-section {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 0.5px solid var(--separator);
}

.r-section:first-of-type {
  border-top: none;
  padding-top: 0;
}

.r-label {
  font-size: 12px;
  color: var(--text-soft);
  margin-bottom: 6px;
  font-weight: 600;
  letter-spacing: 0.2px;
}
</style>
