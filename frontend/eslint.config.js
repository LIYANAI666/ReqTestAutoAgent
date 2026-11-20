/**
 * ESLint 9 扁平配置
 * - Vue 3 基础规则（essential，避免与现有代码风格大面积冲突）
 * - TypeScript 推荐规则
 * - 仅做静态检查，格式交由编辑器/Prettier 处理
 */
import pluginVue from 'eslint-plugin-vue'
import tseslint from 'typescript-eslint'

export default tseslint.config(
  {
    ignores: ['dist/**', 'node_modules/**', 'coverage/**', 'htmlcov/**']
  },
  ...pluginVue.configs['flat/essential'],
  ...tseslint.configs.recommended.map((config) => ({
    ...config,
    files: ['**/*.{ts,tsx}']
  })),
  {
    files: ['**/*.vue'],
    languageOptions: {
      parserOptions: {
        parser: tseslint.parser,
        extraFileExtensions: ['.vue'],
        sourceType: 'module'
      }
    }
  },
  {
    files: ['**/*.{ts,tsx,vue}'],
    plugins: {
      '@typescript-eslint': tseslint.plugin
    },
    rules: {
      // 页面组件使用单词命名（DashboardView 等），无需强制多词
      'vue/multi-word-component-names': 'off',
      // 历史代码与第三方返回结构存在 any，先不阻断
      '@typescript-eslint/no-explicit-any': 'off',
      '@typescript-eslint/no-unused-vars': [
        'warn',
        { argsIgnorePattern: '^_', varsIgnorePattern: '^_' }
      ],
      '@typescript-eslint/no-empty-object-type': 'off',
      'no-console': 'off'
    }
  }
)
