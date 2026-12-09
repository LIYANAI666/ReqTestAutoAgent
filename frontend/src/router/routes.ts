/**
 * 路由表
 * - 新导航使用简短路径；
 * - 旧路径全部保留为可直达（不进入菜单），避免已有书签失效。
 */
import type { RouteRecordRaw } from 'vue-router'

declare module 'vue-router' {
  interface RouteMeta {
    /** 页面标题的 i18n key */
    titleKey?: string
    /** 面包屑 i18n key 列表，最后一项为当前页 */
    breadcrumbKeys?: string[]
    /** 免登录页面（登录页） */
    blank?: boolean
    /** 需要登录 */
    requiresAuth?: boolean
  }
}

export const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue'),
    meta: { blank: true, titleKey: 'nav.login' }
  },
  {
    path: '/',
    redirect: '/dashboard'
  },
  {
    path: '/dashboard',
    name: 'Dashboard',
    component: () => import('@/views/DashboardView.vue'),
    meta: { requiresAuth: true, titleKey: 'nav.dashboard' }
  },
  {
    path: '/projects',
    name: 'Projects',
    component: () => import('@/views/ProjectListView.vue'),
    meta: { requiresAuth: true, titleKey: 'nav.projects' }
  },
  {
    path: '/projects/new',
    name: 'ProjectCreate',
    component: () => import('@/views/NewProjectView.vue'),
    meta: {
      requiresAuth: true,
      titleKey: 'nav.projectCreate',
      breadcrumbKeys: ['nav.projects', 'nav.projectCreate']
    }
  },
  {
    path: '/projects/:projectId',
    name: 'ProjectDetail',
    component: () => import('@/views/ProjectDetailView.vue'),
    meta: {
      requiresAuth: true,
      titleKey: 'version.title',
      breadcrumbKeys: ['nav.projects', 'version.title']
    }
  },
  {
    path: '/analysis',
    name: 'Analysis',
    component: () => import('@/views/AnalysisView.vue'),
    meta: { requiresAuth: true, titleKey: 'nav.analysis' }
  },
  {
    path: '/mindmap',
    name: 'MindMap',
    component: () => import('@/views/MindMapView.vue'),
    meta: { requiresAuth: true, titleKey: 'nav.mindmap' }
  },
  {
    path: '/testcases',
    name: 'TestCases',
    component: () => import('@/views/TestCasesView.vue'),
    meta: { requiresAuth: true, titleKey: 'nav.cases' }
  },
  {
    path: '/test-runs',
    name: 'TestRuns',
    component: () => import('@/views/TestRunsView.vue'),
    meta: { requiresAuth: true, titleKey: 'nav.testRuns' }
  },
  {
    path: '/automation',
    name: 'Automation',
    component: () => import('@/views/AutomationView.vue'),
    meta: { requiresAuth: true, titleKey: 'nav.automation' }
  },
  {
    path: '/models',
    name: 'Models',
    component: () => import('@/views/ProviderView.vue'),
    meta: { requiresAuth: true, titleKey: 'nav.models' }
  },
  {
    path: '/demo',
    name: 'Demo',
    component: () => import('@/views/DemoView.vue'),
    meta: { requiresAuth: true, titleKey: 'demo.title' }
  },
  {
    path: '/notifications',
    name: 'Notifications',
    component: () => import('@/views/NotificationsView.vue'),
    meta: { requiresAuth: true, titleKey: 'notify.title' }
  },
  {
    path: '/guide',
    name: 'Guide',
    component: () => import('@/views/GuideView.vue'),
    meta: { requiresAuth: true, titleKey: 'nav.guide' }
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('@/views/SettingsView.vue'),
    meta: { requiresAuth: true, titleKey: 'nav.settings' }
  },

  /* ===== 旧路径兼容（不进入菜单） ===== */
  {
    path: '/deep-analysis',
    redirect: '/analysis'
  },
  {
    path: '/mindmap-poc',
    redirect: '/mindmap'
  },
  {
    path: '/testcases/:id',
    name: 'TestCaseDetail',
    component: () => import('@/views/TestCaseDetail.vue'),
    meta: {
      requiresAuth: true,
      titleKey: 'nav.cases',
      breadcrumbKeys: ['nav.cases', 'common.detail']
    }
  },
  {
    path: '/profile',
    name: 'Profile',
    component: () => import('@/views/Profile.vue'),
    meta: { requiresAuth: true, titleKey: 'top.profile' }
  },
  {
    path: '/mindmap-review',
    name: 'MindMapReview',
    component: () => import('@/views/MindMapReview.vue'),
    meta: { requiresAuth: true, titleKey: 'nav.workflow', breadcrumbKeys: ['nav.groupWork', 'nav.workflow'] }
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/dashboard'
  }
]
