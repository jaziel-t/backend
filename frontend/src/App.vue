<script setup>
import { computed, ref, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import AiPet from './components/AiPet.vue'
const route = useRoute()

// 顶部导航的滑动指示块：跟随当前路由，尺寸按激活项实测，切页时平滑滑过去
const navRef = ref(null)
const indicator = ref({ left: 0, width: 0, ready: false })
const navLinks = [
  { to: '/', label: '概览', match: (p) => p === '/' },
  { to: '/projects', label: '项目', match: (p) => p.startsWith('/projects') },
  { to: '/study', label: '学习', match: (p) => p.startsWith('/study') },
  { to: '/logs', label: '记录', match: (p) => p.startsWith('/logs') },
  { to: '/reviews', label: '复盘', match: (p) => p.startsWith('/reviews') },
]
const activeIndex = computed(() => navLinks.findIndex((l) => l.match(route.path)))

async function syncIndicator(animate = true) {
  await nextTick()
  const nav = navRef.value
  if (!nav) return
  const activeEl = nav.querySelectorAll('.nav-link')[activeIndex.value]
  if (!activeEl) return
  const prevReady = indicator.value.ready
  indicator.value = {
    left: activeEl.offsetLeft,
    width: activeEl.offsetWidth,
    ready: animate ? prevReady : false,
  }
  if (!prevReady) requestAnimationFrame(() => { indicator.value.ready = true })
}

watch(() => route.path, () => syncIndicator())
onMounted(() => {
  syncIndicator(false)
  window.addEventListener('resize', syncIndicator)
})
onUnmounted(() => window.removeEventListener('resize', syncIndicator))
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <router-link to="/" class="brand">
        <span class="brand-mark">进</span>
        <span class="brand-name">我的进度</span>
      </router-link>
      <nav ref="navRef" class="segmented nav">
        <span
          class="nav-indicator"
          :style="{ transform: `translateX(${indicator.left}px)`, width: indicator.width + 'px', opacity: indicator.ready ? 1 : 0 }"
        ></span>
        <router-link v-for="l in navLinks" :key="l.to" :to="l.to" class="nav-link" :class="{ active: l.match(route.path) }">{{ l.label }}</router-link>
      </nav>
    </header>
    <main>
      <router-view v-slot="{ Component }">
        <transition name="page" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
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
  position: relative;
}

.nav-indicator {
  position: absolute;
  top: 2px;
  bottom: 2px;
  left: 0;
  border-radius: 7px;
  background: var(--surface);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.12), 0 1px 1px rgba(0, 0, 0, 0.04);
  pointer-events: none;
  transition: transform var(--dur-2) var(--ease), width var(--dur-2) var(--ease), opacity var(--dur-2) ease;
}

.nav a.nav-link {
  position: relative;
  z-index: 1;
  padding: 7px 16px;
  border-radius: 7px;
  font-size: 13px;
  font-weight: 500;
  color: var(--text-soft);
  white-space: nowrap;
  transition: color var(--dur-2) ease;
}

.nav a.nav-link:active {
  opacity: 0.6;
}

.nav a.nav-link.active {
  color: var(--text);
  font-weight: 600;
}

@media (max-width: 560px) {
  .topbar {
    padding: 0 12px;
    padding-top: env(safe-area-inset-top);
  }
  .brand-name {
    display: none;
  }
  .nav a.nav-link {
    padding: 7px 13px;
  }
}
</style>
