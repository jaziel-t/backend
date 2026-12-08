import { createRouter, createWebHistory } from 'vue-router'
import Dashboard from '../views/Dashboard.vue'
import ProjectList from '../views/ProjectList.vue'
import ProjectDetail from '../views/ProjectDetail.vue'
import ReviewList from '../views/ReviewList.vue'
import ReviewEdit from '../views/ReviewEdit.vue'
import Study from '../views/Study.vue'
import AiConfig from '../views/AiConfig.vue'
import LogList from '../views/LogList.vue'
import LogEdit from '../views/LogEdit.vue'

const routes = [
  { path: '/', component: Dashboard, meta: { title: '概览' } },
  { path: '/projects', component: ProjectList, meta: { title: '项目' } },
  { path: '/projects/:id', component: ProjectDetail, meta: { title: '项目详情' } },
  { path: '/study', component: Study, meta: { title: '学习' } },
  { path: '/reviews', component: ReviewList, meta: { title: '复盘' } },
  { path: '/reviews/new', component: ReviewEdit, meta: { title: '写复盘' } },
  { path: '/reviews/:id', component: ReviewEdit, meta: { title: '编辑复盘' } },
  { path: '/logs', component: LogList, meta: { title: '即时记录' } },
  { path: '/logs/:id', component: LogEdit, meta: { title: '编辑记录' } },
  { path: '/ai-config', component: AiConfig, meta: { title: 'AI 设定' } },
]

export default createRouter({
  history: createWebHistory(),
  routes,
})
