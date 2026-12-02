<script setup>
import { useRoute } from 'vue-router'
const route = useRoute()
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <router-link to="/" class="brand">
        <span class="brand-mark">进</span>
        <span>我的进度管理</span>
      </router-link>
      <nav class="nav">
        <router-link to="/" :class="{ active: route.path === '/' }">概览</router-link>
        <router-link to="/projects" :class="{ active: route.path.startsWith('/projects') }">项目</router-link>
        <router-link to="/reviews" :class="{ active: route.path.startsWith('/reviews') }">复盘</router-link>
      </nav>
    </header>
    <main>
      <router-view />
    </main>
  </div>
</template>

<style scoped>
.app-shell {
  min-height: 100vh;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  height: 56px;
  padding: 0 20px;
  background: var(--surface);
  border-bottom: 1px solid var(--border);
}

.brand {
  display: flex;
  align-items: center;
  gap: 9px;
  font-weight: 600;
  font-size: 16px;
  white-space: nowrap;
}

.brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 7px;
  background: var(--primary);
  color: #fff;
  font-size: 14px;
}

.nav {
  display: flex;
  gap: 4px;
}

.nav a {
  padding: 6px 14px;
  border-radius: 6px;
  color: var(--text-soft);
  white-space: nowrap;
}

.nav a:hover {
  background: var(--bg);
}

.nav a.active {
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 500;
}

@media (max-width: 560px) {
  .topbar {
    padding: 0 12px;
  }
  .brand span:last-child {
    display: none;
  }
  .nav a {
    padding: 6px 11px;
  }
}
</style>
