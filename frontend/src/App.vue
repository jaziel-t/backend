<script setup>
import { useRoute } from 'vue-router'
import AiPet from './components/AiPet.vue'
const route = useRoute()
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <router-link to="/" class="brand">
        <span class="brand-mark">进</span>
        <span class="brand-name">我的进度</span>
      </router-link>
      <nav class="segmented nav">
        <router-link to="/" :class="{ active: route.path === '/' }">概览</router-link>
        <router-link to="/projects" :class="{ active: route.path.startsWith('/projects') }">项目</router-link>
        <router-link to="/study" :class="{ active: route.path.startsWith('/study') }">学习</router-link>
        <router-link to="/logs" :class="{ active: route.path.startsWith('/logs') }">记录</router-link>
        <router-link to="/reviews" :class="{ active: route.path.startsWith('/reviews') }">复盘</router-link>
      </nav>
    </header>
    <main>
      <router-view />
    </main>
    <AiPet />
  </div>
</template>

<style scoped>
.app-shell {
  min-height: 100vh;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  height: var(--nav-h);
  padding: 0 20px;
  padding-top: env(safe-area-inset-top);
  background: rgba(249, 249, 249, 0.78);
  -webkit-backdrop-filter: saturate(180%) blur(20px);
  backdrop-filter: saturate(180%) blur(20px);
  border-bottom: 0.5px solid var(--separator);
}

.brand {
  display: flex;
  align-items: center;
  gap: 9px;
  font-weight: 600;
  font-size: 16px;
  white-space: nowrap;
  letter-spacing: -0.3px;
}

.brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 29px;
  height: 29px;
  border-radius: 8px;
  background: linear-gradient(145deg, #4da2ff, #007aff);
  color: #fff;
  font-size: 15px;
  font-weight: 600;
  box-shadow: 0 2px 6px rgba(0, 122, 255, 0.28);
}

.brand-name {
  color: var(--text);
}

.nav {
  flex-shrink: 0;
}

.nav a {
  padding: 7px 16px;
  border-radius: 7px;
  font-size: 13px;
  font-weight: 500;
  color: var(--text);
  white-space: nowrap;
  transition: background 0.18s, box-shadow 0.18s;
}

.nav a:active {
  opacity: 0.6;
}

.nav a.active {
  background: var(--surface);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.12), 0 1px 1px rgba(0, 0, 0, 0.04);
  color: var(--text);
}

@media (max-width: 560px) {
  .topbar {
    padding: 0 12px;
    padding-top: env(safe-area-inset-top);
  }
  .brand-name {
    display: none;
  }
  .nav a {
    padding: 7px 13px;
  }
}
</style>
