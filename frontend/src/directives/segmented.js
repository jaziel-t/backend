// 分段控件滑动指示块：给 .segmented 容器插入一个绝对定位的 thumb，
// 测量当前 .active 按钮的位置，平滑滑动过去。参考 BoardUI 的 segmented-control。
// 用法：<div class="segmented" v-seg-thumb> ... </div>

function place(el) {
  const thumb = el.__segThumb
  const active = el.querySelector('button.active')
  if (!thumb || !active) return
  const box = el.getBoundingClientRect()
  const rect = active.getBoundingClientRect()
  thumb.style.width = `${rect.width}px`
  thumb.style.height = `${rect.height}px`
  thumb.style.transform = `translate3d(${rect.left - box.left}px, ${rect.top - box.top}px, 0)`
  thumb.classList.add('ready')
}

function makeScheduler(el) {
  return () => {
    if (el.__segRaf) cancelAnimationFrame(el.__segRaf)
    el.__segRaf = requestAnimationFrame(() => place(el))
  }
}

export default {
  mounted(el) {
    el.classList.add('seg-enabled')
    const thumb = document.createElement('span')
    thumb.className = 'seg-thumb'
    thumb.setAttribute('aria-hidden', 'true')
    el.insertBefore(thumb, el.firstChild)
    el.__segThumb = thumb

    const schedule = makeScheduler(el)
    el.__segSchedule = schedule

    // 首帧定位，避免从左上角滑入
    requestAnimationFrame(() => requestAnimationFrame(schedule))

    // 监听 active 切换与按钮增删/文案变化
    el.__segMo = new MutationObserver(schedule)
    el.__segMo.observe(el, { attributes: true, attributeFilter: ['class'], childList: true, subtree: true })

    // 监听容器和按钮尺寸变化（字体加载、换行等）
    el.__segRo = new ResizeObserver(schedule)
    el.__segRo.observe(el)
    el.querySelectorAll('button').forEach((b) => el.__segRo.observe(b))

    window.addEventListener('resize', schedule)
    el.__segResize = schedule
  },
  unmounted(el) {
    el.__segMo?.disconnect()
    el.__segRo?.disconnect()
    if (el.__segRaf) cancelAnimationFrame(el.__segRaf)
    if (el.__segResize) window.removeEventListener('resize', el.__segResize)
  },
}
