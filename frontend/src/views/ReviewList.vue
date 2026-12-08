<script setup>
import { ref, onMounted } from 'vue'
import api from '../api'
import ReviewCard from '../components/ReviewCard.vue'

const reviews = ref([])
const loading = ref(true)
const filter = ref('全部')

onMounted(load)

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
      <div class="segmented filters" v-seg-thumb>
        <button
          v-for="f in ['全部', '每日', '每周']"
          :key="f"
          :class="{ active: filter === f }"
          @click="changeFilter(f)"
        >{{ f }}</button>
      </div>
    </div>

    <div v-if="loading" class="loading">加载中...</div>
    <div v-else-if="reviews.length === 0" class="empty">还没有复盘记录，点右上角写一篇吧。</div>
    <ReviewCard v-for="r in reviews" :key="r.id" :review="r" @changed="load" />
  </div>
</template>

<style scoped>
.filters-wrap {
  margin-bottom: 18px;
  overflow-x: auto;
  padding-bottom: 2px;
}
</style>
