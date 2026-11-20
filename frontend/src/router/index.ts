import { createRouter, createWebHistory } from 'vue-router'
import { watch } from 'vue'
import { useUserStore } from '@/stores/user'
import { ElMessageBox } from 'element-plus'
import { routes } from './routes'
import { locale, t } from '@/i18n'

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 })
})

router.beforeEach(async (to, _, next) => {
  const userStore = useUserStore()

  // 从本地存储恢复登录状态（处理页面刷新和直接输入地址）
  userStore.initFromStorage()

  if (to.meta.requiresAuth && !userStore.isLoggedIn) {
    // 弹出提示框告知用户未登录
    await ElMessageBox.alert(t('auth.needLogin'), t('auth.needLoginTitle'), {
      confirmButtonText: t('auth.goLogin'),
      type: 'warning',
      closeOnPressEscape: true
    })
    next('/login')
  } else if (to.path === '/login' && userStore.isLoggedIn) {
    next('/dashboard')
  } else {
    next()
  }
})

router.afterEach((to) => {
  const title = to.meta.titleKey ? t(to.meta.titleKey) : t('app.name')
  document.title = title === t('app.name') ? title : `${title} · ${t('app.name')}`
})

// 切换语言后同步更新浏览器标题，无需再次导航
watch(locale, () => {
  const current = router.currentRoute.value
  const title = current.meta.titleKey ? t(String(current.meta.titleKey)) : t('app.name')
  document.title = title === t('app.name') ? title : `${title} · ${t('app.name')}`
})

export default router
