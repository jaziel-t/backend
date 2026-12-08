import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import './style.css'
import { restReminder } from './utils/restReminder'
import { preferredTheme, applyTheme } from './utils/theme'
import api from './api'
import segThumb from './directives/segmented'

// 挂载前定主题，避免深色下先闪一下白屏
applyTheme(preferredTheme())

createApp(App).use(createPinia()).use(router).directive('seg-thumb', segThumb).mount('#app')

// 生产环境注册 Service Worker，让 PWA 能离线打开外壳
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {})
  })
}

// 全局唯一定时器，切到任何页面都会提醒
restReminder.start()

// 打开页面时补偿一次微信休息提醒，防止服务器休眠期间漏推。
// 后端有幂等去重，重复打开不会重复推送。
api.post('/push/check').catch(() => {})
