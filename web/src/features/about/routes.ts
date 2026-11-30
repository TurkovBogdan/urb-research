import type { RouteRecordRaw } from 'vue-router'

export const aboutRoutes: RouteRecordRaw[] = [
  {
    path: '/about',
    name: 'about',
    component: () => import('./views/AboutView.vue'),
    meta: { scroll: 'y', title: 'about.page.title' },
  },
  // Не под `/about/`: меню подсвечивает пункт по префиксу пути и зажгло бы «Версию и обновление».
  {
    path: '/migration',
    name: 'migration',
    component: () => import('./views/MigrationView.vue'),
    meta: { scroll: 'y', title: 'about.migration.page.title' },
  },
]
