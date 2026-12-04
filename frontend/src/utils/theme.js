const STORAGE_KEY = 'progress-theme'

function safeGet() {
  try { return localStorage.getItem(STORAGE_KEY) } catch { return null }
}

function safeSet(value) {
  try { localStorage.setItem(STORAGE_KEY, value) } catch { /* 隐私模式下忽略 */ }
}

export function preferredTheme() {
  const saved = safeGet()
  if (saved === 'light' || saved === 'dark') return saved
  return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function applyTheme(theme) {
  const next = theme === 'dark' ? 'dark' : 'light'
  const root = document.documentElement
  root.setAttribute('data-theme', next)
  root.style.colorScheme = next
  const meta = document.querySelector('meta[name="theme-color"]')
  if (meta) meta.setAttribute('content', next === 'dark' ? '#18181b' : '#fafafa')
  safeSet(next)
  return next
}

export function toggleTheme() {
  const current = document.documentElement.getAttribute('data-theme') || 'light'
  return applyTheme(current === 'dark' ? 'light' : 'dark')
}
