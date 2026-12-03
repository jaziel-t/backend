import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import './style.css'
import { restReminder } from './utils/restReminder'

createApp(App).use(createPinia()).use(router).mount('#app')

// 全局唯一定时器，切到任何页面都会提醒
restReminder.start()
