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
      <div class="r-tags">
        <span v-if="review.mood" class="tag" :class="moodClass(review.mood)">{{ review.mood }}</span>
        <span class="tag tag-gray">{{ review.review_type }}</span>
      </div>
    </div>
    <div v-for="s in sections" :key="s.key" v-show="review[s.key]" class="r-section">
      <div class="r-label">{{ s.label }}</div>
      <div class="md-body" v-html="md.render(review[s.key] || '')"></div>
    </div>
    <router-link :to="`/reviews/${review.id}`" class="r-edit">编辑这条复盘 →</router-link>
  </div>
</template>

<style scoped>
.r-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.r-title {
  font-size: 16px;
  font-weight: 600;
}

.r-title:hover {
  color: var(--primary);
}

.r-tags {
  display: flex;
  gap: 6px;
}

.r-section {
  margin-top: 14px;
}

.r-label {
  font-size: 12px;
  color: var(--text-soft);
  margin-bottom: 4px;
  font-weight: 500;
}

.r-edit {
  display: inline-block;
  margin-top: 14px;
  font-size: 13px;
  color: var(--primary);
}
</style>
