<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { icons } from '@/icons'
import { message } from '@/utils/message'
import { suiteApi } from '@/api/testcase'
import type { TestSuite } from '@/types'

const suites = ref<TestSuite[]>([])
const total = ref(0)
const page = ref(1)
const size = ref(10)
const dialogVisible = ref(false)
const isEdit = ref(false)

const form = ref({
  id: 0,
  name: '',
  description: '',
  status: '活跃'
})

const statusMap: Record<string, 'primary' | 'success' | 'warning' | 'info' | 'danger'> = {
  '活跃': 'success',
  '禁用': 'info'
}

const loadData = async () => {
  const result = await suiteApi.getList({ page: page.value, size: size.value })
  suites.value = result.items
  total.value = result.total
}

onMounted(loadData)

const handleCreate = () => {
  isEdit.value = false
  form.value = {
    id: 0,
    name: '',
    description: '',
    status: '活跃'
  }
  dialogVisible.value = true
}

const handleEdit = (row: TestSuite) => {
  isEdit.value = true
  form.value = { ...row }
  dialogVisible.value = true
}

const handleDelete = async (id: number) => {
  await suiteApi.delete(id)
  message.success('删除成功')
  loadData()
}

const handleSubmit = async () => {
  if (isEdit.value) {
    await suiteApi.update(form.value.id, form.value)
    message.success('更新成功')
  } else {
    await suiteApi.create(form.value)
    message.success('创建成功')
  }
  dialogVisible.value = false
  loadData()
}
</script>

<template>
  <div class="suites">
    <div class="search-bar">
      <el-button type="success" :icon="icons.PlusIcon" @click="handleCreate">新建套件</el-button>
    </div>

    <el-table :data="suites" border style="margin-top: 20px;">
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="name" label="套件名称" />
      <el-table-column prop="description" label="描述" />
      <el-table-column prop="status" label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="statusMap[row.status]">{{ row.status }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="180" />
      <el-table-column label="操作" width="180">
        <template #default="{ row }">
          <el-button size="small" type="primary" :icon="icons.EditIcon" style="margin-right: 5px;" @click="handleEdit(row)">编辑</el-button>
          <el-button size="small" type="danger" :icon="icons.DeleteIcon" @click="handleDelete(row.id)">删除</el-button>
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

    <el-dialog :visible="dialogVisible" :title="isEdit ? '编辑测试套件' : '新建测试套件'" @close="dialogVisible = false">
      <el-form :model="form" label-width="80px">
        <el-form-item label="套件名称">
          <el-input v-model="form.name" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input type="textarea" v-model="form.description" rows="3" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="form.status">
            <el-option label="活跃" value="活跃" />
            <el-option label="禁用" value="禁用" />
          </el-select>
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
.suites {
  padding: 24px;
  max-width: 1200px;
  margin: 0 auto;
  animation: suite-fade-in 0.35s ease both;
}
@keyframes suite-fade-in {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.search-bar {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}

.search-bar .el-button {
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}
.search-bar .el-button:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}
</style>