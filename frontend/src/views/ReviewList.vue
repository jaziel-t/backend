<script setup>
import { ref, computed, onMounted } from 'vue'
import api from '../api'
import ReviewCard from '../components/ReviewCard.vue'

const reviews = ref([])
const loading = ref(true)
const filter = ref('全部')

const filtered = computed(() => {
  if (filter.value === '全部') return reviews.value
  return reviews.value.filter((r) => r.review_type === filter.value)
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

onMounted(load)
</script>

<template>
  <div class="page">
    <div class="page-header">
      <h1 class="page-title">复盘</h1>
      <router-link to="/reviews/new" class="btn btn-primary">+ 写复盘</router-link>
    </div>

    <div class="filters">
      <button
        v-for="f in ['全部', '每日', '每周']"
        :key="f"
        class="filter-btn"
        :class="{ active: filter === f }"
        @click="changeFilter(f)"
      >{{ f }}</button>
    </div>

    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="filtered.length === 0" class="empty">还没有复盘记录，点右上角写一篇吧。</div>
    <ReviewCard v-for="r in filtered" :key="r.id" :review="r" />
  </div>
</template>

<style scoped>
.filters {
  display: flex;
  gap: 6px;
  margin-bottom: 16px;
}

.filter-btn {
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text-soft);
  border-radius: 20px;
  padding: 5px 16px;
}

.filter-btn.active {
  background: var(--primary);
  border-color: var(--primary);
  color: #fff;
}
</style>
