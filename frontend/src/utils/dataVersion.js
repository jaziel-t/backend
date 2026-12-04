import { ref } from 'vue'

// 全局数据版本号：任何页面改了项目/学习/排期数据就 +1，
// 让挂在 App.vue 的小宠物和概览页都能感知到，不用层层传事件。
export const dataVersion = ref(0)

export function markDataChanged() {
  dataVersion.value += 1
}
