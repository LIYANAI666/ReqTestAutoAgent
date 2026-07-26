<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft } from '@element-plus/icons-vue'
import { testcaseApi } from '@/api/testcase'
import ErrorState from '@/components/ErrorState.vue'
import type { TestCase } from '@/types'

const route = useRoute()
const testcase = ref<TestCase | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)

const priorityMap: Record<string, 'primary' | 'success' | 'warning' | 'info' | 'danger'> = {
  P0: 'danger',
  P1: 'warning',
  P2: 'info',
  P3: 'success'
}

const statusMap: Record<string, 'primary' | 'success' | 'warning' | 'info' | 'danger'> = {
  '草稿': 'info',
  '待审核': 'warning',
  '已通过': 'success',
  '待执行': 'primary',
  '执行中': 'info',
  '已完成': 'success'
}

async function loadDetail() {
  loading.value = true
  error.value = null
  try {
    const id = Number(route.params.id)
    if (!id || isNaN(id)) {
      error.value = '无效的测试用例ID'
      return
    }
    testcase.value = await testcaseApi.get(id)
    if (!testcase.value) {
      error.value = '测试用例不存在'
    }
  } catch (e: any) {
    error.value = e?.response?.data?.detail || e?.message || '加载测试用例失败'
    testcase.value = null
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadDetail()
})

const goBack = () => {
  window.history.back()
}
</script>

<template>
  <div class="testcase-detail">
    <div class="header">
      <el-button :icon="ArrowLeft" @click="goBack">返回列表</el-button>
    </div>

    <!-- Loading Skeleton -->
    <div v-if="loading" class="detail-skeleton">
      <el-skeleton :rows="10" animated />
    </div>

    <!-- Error State -->
    <ErrorState
      v-else-if="error"
      :message="error"
      :show-retry="true"
      @retry="loadDetail"
    />

    <!-- Detail Content -->
    <el-card v-else-if="testcase" class="detail-card">
      <template #header>
        <div class="card-header">
          <span class="card-title">{{ testcase.title }}</span>
          <el-tag :type="statusMap[testcase.status] || 'info'">{{ testcase.status }}</el-tag>
        </div>
      </template>
      <el-row :gutter="24">
        <el-col :span="12">
          <el-descriptions :column="1" border size="default">
            <el-descriptions-item label="用例编号">
              <el-tag type="primary">{{ testcase.test_id }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="测试类型">{{ testcase.test_type }}</el-descriptions-item>
            <el-descriptions-item label="测试方法">{{ testcase.test_method }}</el-descriptions-item>
            <el-descriptions-item label="优先级">
              <el-tag :type="priorityMap[testcase.priority] || 'info'">{{ testcase.priority }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="所属模块">{{ testcase.module || '-' }}</el-descriptions-item>
            <el-descriptions-item label="创建时间">{{ testcase.created_at || '-' }}</el-descriptions-item>
          </el-descriptions>
        </el-col>
        <el-col :span="12">
          <el-descriptions :column="1" border size="default">
            <el-descriptions-item label="前置条件">
              <div class="text-block">{{ testcase.preconditions || '无' }}</div>
            </el-descriptions-item>
            <el-descriptions-item label="测试步骤">
              <div class="text-block">{{ testcase.test_steps || '无' }}</div>
            </el-descriptions-item>
            <el-descriptions-item label="预期结果">
              <div class="text-block">{{ testcase.expected_result || '无' }}</div>
            </el-descriptions-item>
            <el-descriptions-item label="实际结果">
              <div class="text-block">{{ testcase.actual_result || '待执行' }}</div>
            </el-descriptions-item>
          </el-descriptions>
        </el-col>
      </el-row>
      <div v-if="testcase.description" class="description-section">
        <h4>用例描述</h4>
        <p>{{ testcase.description }}</p>
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.testcase-detail {
  padding: 24px;
  max-width: 1200px;
  margin: 0 auto;
}

.header {
  margin-bottom: 20px;
}

.detail-skeleton {
  background: white;
  border-radius: 12px;
  padding: 32px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
}

.detail-card {
  border-radius: 12px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-title {
  font-size: 18px;
  font-weight: 600;
  color: #1e293b;
}

.text-block {
  white-space: pre-wrap;
  line-height: 1.6;
  color: #475569;
  font-size: 14px;
}

.description-section {
  margin-top: 24px;
  padding: 20px;
  background: #f8fafc;
  border-radius: 10px;
}

.description-section h4 {
  font-size: 15px;
  font-weight: 600;
  color: #1e293b;
  margin: 0 0 10px 0;
}

.description-section p {
  font-size: 14px;
  color: #475569;
  line-height: 1.6;
  margin: 0;
}

/* ===== Content Entrance Animation ===== */
.detail-card {
  animation: detail-fade-in 0.35s ease both;
}
@keyframes detail-fade-in {
  from { opacity: 0; transform: translateY(12px); }
  to { opacity: 1; transform: translateY(0); }
}

.description-section {
  transition: background 0.2s ease, transform 0.2s ease;
}
.description-section:hover {
  background: #f0f4f9;
  transform: translateY(-1px);
}
</style>