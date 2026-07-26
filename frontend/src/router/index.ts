import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { ElMessageBox } from 'element-plus'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'Login',
      component: () => import('../views/Login.vue')
    },
    {
      path: '/',
      redirect: '/generate/functional',
      meta: { requiresAuth: true }
    },
    {
      path: '/dashboard',
      redirect: '/generate/functional',
      meta: { requiresAuth: true }
    },
    {
      path: '/generate/functional',
      name: 'GenerateFunctional',
      component: () => import('../views/GenerateTest.vue'),
      meta: { requiresAuth: true, testType: 'functional' }
    },
    {
      path: '/generate/stress',
      name: 'GenerateStress',
      component: () => import('../views/GenerateTest.vue'),
      meta: { requiresAuth: true, testType: 'stress' }
    },
    {
      path: '/generate/api',
      name: 'GenerateAPI',
      component: () => import('../views/GenerateTest.vue'),
      meta: { requiresAuth: true, testType: 'api' }
    },
    {
      path: '/generate/ui',
      name: 'GenerateUI',
      component: () => import('../views/GenerateTest.vue'),
      meta: { requiresAuth: true, testType: 'ui' }
    },
    {
      path: '/generate/security',
      name: 'GenerateSecurity',
      component: () => import('../views/GenerateTest.vue'),
      meta: { requiresAuth: true, testType: 'security' }
    },
    {
      path: '/deep-analysis',
      name: 'DeepAnalysis',
      component: () => import('../views/RequirementWorkflow.vue'),
      meta: { requiresAuth: true }
    },
    {
      path: '/testcases',
      name: 'TestCases',
      component: () => import('../views/TestCases.vue'),
      meta: { requiresAuth: true }
    },
    {
      path: '/testcases/:id',
      name: 'TestCaseDetail',
      component: () => import('../views/TestCaseDetail.vue'),
      meta: { requiresAuth: true }
    },
    {
      path: '/profile',
      name: 'Profile',
      component: () => import('../views/Profile.vue'),
      meta: { requiresAuth: true }
    },
    {
      path: '/verification',
      name: 'TestVerification',
      component: () => import('../views/TestVerification.vue'),
      meta: { requiresAuth: true }
    }
  ]
})

router.beforeEach(async (to, _, next) => {
  const userStore = useUserStore()
  
  // 从本地存储恢复登录状态（处理页面刷新和直接输入地址）
  userStore.initFromStorage()
  
  if (to.meta.requiresAuth && !userStore.isLoggedIn) {
    // 弹出提示框告知用户未登录
    await ElMessageBox.alert('您尚未登录，请先登录后再访问该页面', '未登录', {
      confirmButtonText: '前往登录',
      type: 'warning',
      closeOnPressEscape: true
    })
    next('/login')
  } else if (to.path === '/login' && userStore.isLoggedIn) {
    next('/generate/functional')
  } else {
    next()
  }
})

export default router