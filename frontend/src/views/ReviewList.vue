<script setup>
import { ref, onMounted } from 'vue'
import api from '../api'
import ReviewCard from '../components/ReviewCard.vue'

const reviews = ref([])
const loading = ref(true)
const filter = ref('全部')
const createdNotice = ref('')

onMounted(() => {
  const n = Number(sessionStorage.getItem('review_created_projects') || 0)
  if (n > 0) {
    createdNotice.value = `已根据「下一步计划」自动创建 ${n} 个项目`
    sessionStorage.removeItem('review_created_projects')
  }
  load()
})

async function load() {
  loading.value = true
  try {
    const url = filter.value === '全部' ? '/reviews' : `/reviews?review_type=${filter.value}`
    const { data } = await api.get(url)
    reviews.value = data
  } finally {
    loading.value = false
  }
}

function changeFilter(f) {
  filter.value = f
  load()
}
</script>

<template>
  <div class="page">
    <div class="page-header">
      <h1 class="page-title">复盘</h1>
      <router-link to="/reviews/new" class="btn btn-primary">+ 写复盘</router-link>
    </div>

    <div class="filters-wrap">
      <div class="segmented filters">
        <button
          v-for="f in ['全部', '每日', '每周']"
          :key="f"
          :class="{ active: filter === f }"
          @click="changeFilter(f)"
        >{{ f }}</button>
      </div>
    </div>

    <div v-if="createdNotice" class="created-notice">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5L20 7"/></svg>
      {{ createdNotice }}
      <router-link to="/projects">去看看</router-link>
    </div>

    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="reviews.length === 0" class="empty">还没有复盘记录，点右上角写一篇吧。</div>
    <ReviewCard v-for="r in reviews" :key="r.id" :review="r" />
  </div>
</template>

<style scoped>
.filters-wrap {
  margin-bottom: 18px;
  overflow-x: auto;
  padding-bottom: 2px;
}
.created-notice {
  display: flex; align-items: center; gap: 8px;
  background: var(--success-soft, rgba(52, 199, 89, 0.12));
  color: var(--success); font-size: 13px; font-weight: 600;
  padding: 11px 14px; border-radius: 12px; margin-bottom: 16px;
}
.created-notice svg { width: 16px; height: 16px; flex-shrink: 0; }
.created-notice a { margin-left: auto; color: var(--primary); font-size: 12px; }
</style>
