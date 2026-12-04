import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'
import ConclusionView from '@/views/ConclusionView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    // 实验结论有独立的项目归属 + 跨页送审工作台；静态路径优先于通配模块路由。
    { path: '/conclusion', name: 'conclusion-workbench', component: ConclusionView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
