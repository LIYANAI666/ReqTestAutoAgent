import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import ElementPlus from 'unplugin-element-plus/vite'
import Components from 'unplugin-vue-components/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'
import { resolve } from 'path'

// E2E 时后端端口与本地开发不同，通过环境变量覆盖
const proxyTarget = process.env.VITE_PROXY_TARGET || 'http://localhost:8000'

const proxy = {
  '/api': {
    target: proxyTarget,
    changeOrigin: true
  },
  '/health': {
    target: proxyTarget,
    changeOrigin: true
  }
}

export default defineConfig({
  plugins: [
    vue(),
    // 把 import { ElMessage } from 'element-plus' 转成按需子路径
    ElementPlus({ useSource: false }),
    // Element Plus 组件按需引入（样式仍走全量 index.css，避免样式加载顺序变化）
    Components({
      resolvers: [ElementPlusResolver({ importStyle: false })],
      dts: false
    })
  ],
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src')
    }
  },
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy
  },
  preview: {
    host: '127.0.0.1',
    port: 4173,
    proxy
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          'vendor-vue': ['vue', 'vue-router', 'pinia'],
          'vendor-axios': ['axios']
        }
      }
    }
  }
})