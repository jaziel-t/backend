import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import './style.css'
import { restReminder } from './utils/restReminder'
import api from './api'

createApp(App).use(createPinia()).use(router).mount('#app')

// 全局唯一定时器，切到任何页面都会提醒
restReminder.start()

// 打开页面时补偿一次微信休息提醒，防止服务器休眠期间漏推。
// 后端有幂等去重，重复打开不会重复推送。
api.post('/push/check').catch(() => {})
