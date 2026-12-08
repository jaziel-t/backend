<script setup>
import { computed, ref, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import AiPet from './components/AiPet.vue'
import { toggleTheme } from './utils/theme'
const route = useRoute()

const isDark = ref(document.documentElement.getAttribute('data-theme') === 'dark')
function switchTheme() {
  isDark.value = toggleTheme()
}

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
      <div class="topbar-right">
        <nav ref="navRef" class="segmented nav">
          <span
            class="nav-indicator"
            :style="{ transform: `translateX(${indicator.left}px)`, width: indicator.width + 'px', opacity: indicator.ready ? 1 : 0 }"
          ></span>
          <router-link v-for="l in navLinks" :key="l.to" :to="l.to" class="nav-link" :class="{ active: l.match(route.path) }">{{ l.label }}</router-link>
        </nav>
        <button class="theme-toggle" @click="switchTheme" :aria-label="isDark ? '切换到浅色模式' : '切换到深色模式'" :title="isDark ? '切换到浅色模式' : '切换到深色模式'">
          <svg v-if="isDark" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <circle cx="12" cy="12" r="4"></circle>
            <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"></path>
          </svg>
          <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path>
          </svg>
        </button>
      </div>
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
  background: var(--topbar-bg);
  -webkit-backdrop-filter: saturate(180%) blur(20px);
  backdrop-filter: saturate(180%) blur(20px);
  border-bottom: 1px solid var(--border);
}

.brand {
  display: flex;
  align-items: center;
  gap: 9px;
  font-family: var(--font-display);
  font-weight: 600;
  font-size: 19px;
  white-space: nowrap;
  letter-spacing: 0.228px;
}

.brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 29px;
  height: 29px;
  border-radius: var(--radius-xs);
  background: var(--primary);
  color: var(--on-primary);
  font-size: 14px;
  font-weight: 600;
  box-shadow: none;
}

.brand-name {
  color: var(--text);
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 11px;
  min-width: 0;
}

.nav {
  flex-shrink: 0;
  position: relative;
}

.theme-toggle {
  flex-shrink: 0;
  width: 32px;
  height: 32px;
  border-radius: var(--radius-pill);
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-soft);
  background: transparent;
  border: 1px solid var(--border);
  box-shadow: none;
  transition: color var(--dur-2) ease, background var(--dur-2) ease;
}
.theme-toggle svg { width: 16px; height: 16px; }
.theme-toggle:hover { color: var(--text); background: var(--hover-bg); }
.theme-toggle:active { background: var(--hover-bg-strong); }

.nav-indicator {
  position: absolute;
  top: 2px;
  bottom: 2px;
  left: 0;
  border-radius: var(--radius-pill);
  background: var(--surface);
  box-shadow: 0 0 0 1px var(--border);
  border: none;
  pointer-events: none;
  transition: transform var(--dur-2) var(--ease), width var(--dur-2) var(--ease), opacity var(--dur-2) ease;
}

.nav a.nav-link {
  position: relative;
  z-index: 1;
  padding: 6px 16px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  font-weight: 400;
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
  /* 手机端整条顶栏下移一点，顶部空白用固定背景条遮住滚动内容 */
  .app-shell::before {
    content: '';
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    height: 8px;
    background: var(--bg);
    z-index: 19;
    pointer-events: none;
  }
  .topbar {
    padding: 0 12px;
    padding-top: env(safe-area-inset-top);
    margin-top: 8px;
    top: 8px;
  }
  .brand-name {
    display: none;
  }
  .nav a.nav-link {
    padding: 7px 12px;
  }
  .topbar-right {
    gap: 6px;
  }
  .theme-toggle {
    width: 30px;
    height: 30px;
  }
}

/* PWA 主屏模式：页面延伸到状态栏下，顶栏高度要算上安全区，
   否则 padding-top 会把导航内容挤没。颜色覆盖见全局 style.css。 */
@media (display-mode: standalone) {
  .topbar {
    height: calc(var(--nav-h) + env(safe-area-inset-top));
  }
}
</style>
