<script setup lang="ts">
/**
 * 应用入口组件
 * 只负责：Element Plus 语言上下文、登录页与主布局的分流、当前用户信息刷新。
 */
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import AppLayout from '@/layouts/AppLayout.vue'
import { elementLocale } from '@/i18n'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const userStore = useUserStore()

const isBlankPage = computed(() => route.meta.blank === true)

onMounted(() => {
  userStore.fetchCurrentUser()
})
</script>

<template>
  <el-config-provider :locale="elementLocale">
    <router-view v-if="isBlankPage" />
    <AppLayout v-else />
  </el-config-provider>
</template>
