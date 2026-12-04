import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { ElMessage } from 'element-plus'
import 'element-plus/dist/index.css'
// Element Plus 官方深色变量表：提供 --el-* 的暗色基线，
// 再由 styles/element-overrides.css 校准到本项目的海军蓝调
import 'element-plus/theme-chalk/dark/css-vars.css'

import App from './App.vue'
import router from './router'
import { t } from './i18n'
import './styles/tokens.css'
import './styles/element-overrides.css'
import './style.css'

// 深空控制台是唯一主题（无浅色模式），在挂载前锁定 dark 类，
// 避免首帧出现浅色闪烁
document.documentElement.classList.add('dark')

const app = createApp(App)
app.use(createPinia())
app.use(router)

// 兜底捕获未处理的组件异常，避免整页白屏且无反馈
app.config.errorHandler = (error, _instance, info) => {
  console.error('[app error]', error, info)
  ElMessage.error(t('common.error'))
}

app.mount('#app')
