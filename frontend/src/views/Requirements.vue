<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { icons } from '@/icons'
import { message } from '@/utils/message'
import { requirementApi } from '@/api/requirement'
import type { Requirement } from '@/types'

const router = useRouter()
const requirements = ref<Requirement[]>([])
const total = ref(0)
const page = ref(1)
const size = ref(10)
const keyword = ref('')
const dialogVisible = ref(false)
const isEdit = ref(false)

const form = ref({
  id: 0,
  req_id: '',
  title: '',
  description: '',
  prd_content: '',
  status: '待评审'
})

const statusMap: Record<string, 'primary' | 'success' | 'warning' | 'info' | 'danger'> = {
  '待评审': 'warning',
  '已通过': 'success',
  '已拒绝': 'danger'
}

const loadData = async () => {
  const result = await requirementApi.getList({ page: page.value, size: size.value, keyword: keyword.value })
  requirements.value = result.items
  total.value = result.total
}

onMounted(loadData)

const handleSearch = () => {
  page.value = 1
  loadData()
}

const handleCreate = () => {
  isEdit.value = false
  form.value = {
    id: 0,
    req_id: '',
    title: '',
    description: '',
    prd_content: '',
    status: '待评审'
  }
  dialogVisible.value = true
}

const handleEdit = (row: Requirement) => {
  isEdit.value = true
  form.value = { ...row }
  dialogVisible.value = true
}

const handleDelete = async (id: number) => {
  await requirementApi.delete(id)
  message.success('删除成功')
  loadData()
}

const handleView = (id: number) => {
  router.push(`/requirements/${id}`)
}

const handleSubmit = async () => {
  if (isEdit.value) {
    await requirementApi.update(form.value.id, form.value)
    message.success('更新成功')
  } else {
    await requirementApi.create(form.value)
    message.success('创建成功')
  }
  dialogVisible.value = false
  loadData()
}
</script>

<template>
  <div class="requirements">
    <div class="search-bar">
      <el-input 
        v-model="keyword" 
        placeholder="搜索需求标题" 
        style="width: 300px;"
        @keyup.enter="handleSearch"
      />
      <el-button type="primary" style="margin-left: 10px;" @click="handleSearch">搜索</el-button>
      <el-button type="success" :icon="icons.PlusIcon" style="margin-left: 10px;" @click="handleCreate">新建需求</el-button>
      <el-button :icon="icons.RefreshIcon" style="margin-left: 10px;" @click="loadData">刷新</el-button>
    </div>

    <el-table :data="requirements" border style="margin-top: 20px;">
      <el-table-column prop="req_id" label="需求编号" width="120" />
      <el-table-column prop="title" label="需求标题" />
      <el-table-column prop="status" label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="statusMap[row.status]">{{ row.status }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="180" />
      <el-table-column label="操作" width="220">
        <template #default="{ row }">
          <el-button size="small" :icon="icons.EyeIcon" style="margin-right: 5px;" @click="handleView(row.id)">查看</el-button>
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

    <el-dialog :visible="dialogVisible" :title="isEdit ? '编辑需求' : '新建需求'" width="600px" @close="dialogVisible = false">
      <el-form :model="form" label-width="100px">
        <el-form-item label="需求编号">
          <el-input v-model="form.req_id" placeholder="如：REQ-001" />
        </el-form-item>
        <el-form-item label="需求标题">
          <el-input v-model="form.title" />
        </el-form-item>
        <el-form-item label="需求描述">
          <el-input type="textarea" v-model="form.description" rows="2" />
        </el-form-item>
        <el-form-item label="PRD内容">
          <el-input type="textarea" v-model="form.prd_content" rows="4" />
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
.requirements {
  padding: 24px;
  max-width: 1200px;
  margin: 0 auto;
  animation: req-fade-in 0.35s ease both;
}
@keyframes req-fade-in {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.search-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.search-bar .el-button {
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}
.search-bar .el-button:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}
</style>