<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { icons } from '@/icons'
import { message } from '@/utils/message'
import { runApi } from '@/api/testcase'
import type { TestRun } from '@/types'

const runs = ref<TestRun[]>([])
const total = ref(0)
const page = ref(1)
const size = ref(10)
const dialogVisible = ref(false)

const form = ref({
  id: 0,
  name: '',
  description: '',
  suite_id: null as number | null,
  status: '待执行'
})

const statusMap: Record<string, 'primary' | 'success' | 'warning' | 'info' | 'danger'> = {
  '待执行': 'warning',
  '执行中': 'info',
  '已完成': 'success',
  '失败': 'danger'
}

const loadData = async () => {
  const result = await runApi.getList({ page: page.value, size: size.value })
  runs.value = result.items
  total.value = result.total
}

onMounted(loadData)

const handleCreate = () => {
  form.value = {
    id: 0,
    name: '',
    description: '',
    suite_id: null,
    status: '待执行'
  }
  dialogVisible.value = true
}

const handleExecute = async (id: number) => {
  await runApi.execute(id)
  message.success('测试已启动')
  loadData()
}

const handleSubmit = async () => {
  await runApi.create(form.value)
  message.success('创建成功')
  dialogVisible.value = false
  loadData()
}
</script>

<template>
  <div class="testruns">
    <div class="search-bar">
      <el-button type="success" :icon="icons.PlusIcon" @click="handleCreate">新建执行计划</el-button>
      <el-button :icon="icons.RefreshIcon" style="margin-left: 10px;" @click="loadData">刷新</el-button>
    </div>

    <el-table :data="runs" border style="margin-top: 20px;">
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="name" label="执行计划名称" />
      <el-table-column prop="description" label="描述" />
      <el-table-column prop="status" label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="statusMap[row.status]">{{ row.status }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="passed_count" label="通过" width="80" />
      <el-table-column prop="failed_count" label="失败" width="80" />
      <el-table-column prop="total_cases" label="总数" width="80" />
      <el-table-column prop="created_at" label="创建时间" width="180" />
      <el-table-column label="操作" width="180">
        <template #default="{ row }">
          <el-button size="small" type="primary" :icon="icons.PlayCircleIcon" v-if="row.status === '待执行'" @click="handleExecute(row.id)">执行</el-button>
          <span v-else class="text-gray-400">已执行</span>
        </template>
      </el-table-column>
    </el-table>

    <el-pagination
      :current-page="page"
      :page-size="size"
      :total="total"
      @current-change="(val: number) => { page = val; loadData(); }"
      @size-change="(val: number) => { size = val; loadData(); }"
      style="margin-top: 20px; text-align: right;"
    />

    <el-dialog :visible="dialogVisible" title="新建执行计划" @close="dialogVisible = false">
      <el-form :model="form" label-width="80px">
        <el-form-item label="计划名称">
          <el-input v-model="form.name" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input type="textarea" v-model="form.description" rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.testruns {
  padding: 24px;
  max-width: 1200px;
  margin: 0 auto;
  animation: run-fade-in 0.35s ease both;
}
@keyframes run-fade-in {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.search-bar {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.search-bar .el-button {
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}
.search-bar .el-button:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

.text-gray-400 {
  color: #94a3b8;
  font-size: 13px;
}
</style>