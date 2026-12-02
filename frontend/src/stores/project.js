import { defineStore } from 'pinia'
import api from '../api'

export const useProjectStore = defineStore('project', {
  state: () => ({
    projects: [],
    current: null,
    loading: false,
  }),
  actions: {
    async fetchProjects() {
      this.loading = true
      try {
        const { data } = await api.get('/projects')
        this.projects = data
      } finally {
        this.loading = false
      }
    },
    async fetchDetail(id) {
      const { data } = await api.get(`/projects/${id}`)
      this.current = data
      return data
    },
    async createProject(payload) {
      const { data } = await api.post('/projects', payload)
      this.projects.unshift(data)
      return data
    },
    async updateProject(id, payload) {
      const { data } = await api.put(`/projects/${id}`, payload)
      const index = this.projects.findIndex((p) => p.id === id)
      if (index !== -1) this.projects[index] = data
      return data
    },
    async deleteProject(id) {
      await api.delete(`/projects/${id}`)
      this.projects = this.projects.filter((p) => p.id !== id)
    },
  },
})
