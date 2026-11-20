import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { ElMessage } from 'element-plus'
import 'element-plus/dist/index.css'

import App from './App.vue'
import router from './router'
import { t } from './i18n'
import './styles/tokens.css'
import './styles/element-overrides.css'
import './style.css'

const app = createApp(App)
app.use(createPinia())
app.use(router)

// 兜底捕获未处理的组件异常，避免整页白屏且无反馈
app.config.errorHandler = (error, _instance, info) => {
  console.error('[app error]', error, info)
  ElMessage.error(t('common.error'))
}

app.mount('#app')
