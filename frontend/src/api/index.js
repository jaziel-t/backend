import axios from 'axios'

// 本地开发时走相对路径，由 Vite 转发到后端
// 部署到 Vercel 时，把这个值填成 Render 后端地址即可，见 README
const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api',
  timeout: 30000,
})

export default api
