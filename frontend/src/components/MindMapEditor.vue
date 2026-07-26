<template>
  <div class="mindmap-editor">
    <!-- 工具栏 -->
    <div class="editor-toolbar">
      <div class="toolbar-left">
        <el-button type="primary" size="small" @click="addRootChild">
          <el-icon><Plus /></el-icon> 添加模块
        </el-button>
        <el-button size="small" @click="expandAll">展开全部</el-button>
        <el-button size="small" @click="collapseAll">收起全部</el-button>
        <el-button size="small" type="warning" @click="resetChanges">撤销修改</el-button>
      </div>
      <div class="toolbar-right">
        <el-tag type="info">节点数: {{ totalNodes }}</el-tag>
        <el-tag type="success" v-if="modifiedCount > 0">已修改: {{ modifiedCount }}</el-tag>
        <el-button type="success" size="small" @click="saveEdits" :loading="saving">
          <el-icon><Check /></el-icon> 保存修改
        </el-button>
      </div>
    </div>

    <!-- 思维导图树形编辑器 -->
    <div class="mindmap-tree-container">
      <el-tree
        ref="treeRef"
        :data="treeData"
        :props="treeProps"
        node-key="node_id"
        default-expand-all
        :expand-on-click-node="false"
        highlight-current
        draggable
        :allow-drag="allowDrag"
        :allow-drop="allowDrop"
        @node-drop="handleDrop"
        @node-click="handleNodeClick"
      >
        <template #default="{ data }">
          <div class="tree-node-content" :class="getNodeClass(data)">
            <!-- 节点类型图标 -->
            <span class="node-icon">
              <el-icon v-if="data.node_type === 'root'" color="#409EFF"><HomeFilled /></el-icon>
              <el-icon v-else-if="data.node_type === 'module'" color="#67C23A"><Folder /></el-icon>
              <el-icon v-else-if="data.node_type === 'test_point'" color="#E6A23C"><Document /></el-icon>
              <el-icon v-else color="#909399"><Memo /></el-icon>
            </span>

            <!-- 节点标签 -->
            <span class="node-label" :title="data.label">{{ data.label }}</span>

            <!-- 优先级标签 -->
            <el-tag
              :type="getPriorityType(data.priority)"
              size="small"
              class="node-priority"
            >
              {{ data.priority }}
            </el-tag>

            <!-- 风险等级 -->
            <el-tag
              v-if="data.risk_level && data.risk_level !== 'low'"
              :type="getRiskType(data.risk_level)"
              size="small"
              class="node-risk"
            >
              {{ riskLabels[data.risk_level as keyof typeof riskLabels] || data.risk_level }}
            </el-tag>

            <!-- 修改标记 -->
            <el-tag v-if="data.is_modified" type="warning" size="small" class="node-modified">
              已修改
            </el-tag>

            <!-- 操作按钮 -->
            <span class="node-actions" @click.stop>
              <el-button link type="primary" size="small" @click="addChild(data)">
                <el-icon><Plus /></el-icon>
              </el-button>
              <el-button link type="warning" size="small" @click="editNode(data)">
                <el-icon><Edit /></el-icon>
              </el-button>
              <el-button
                v-if="data.node_type !== 'root'"
                link
                type="danger"
                size="small"
                @click="deleteNode(data)"
              >
                <el-icon><Delete /></el-icon>
              </el-button>
            </span>
          </div>
        </template>
      </el-tree>
    </div>

    <!-- 节点编辑对话框 -->
    <el-dialog
      v-model="editDialogVisible"
      :title="editMode === 'add' ? '添加节点' : '编辑节点'"
      width="500px"
      destroy-on-close
    >
      <el-form :model="editForm" label-width="100px" label-position="right">
        <el-form-item label="节点名称" required>
          <el-input v-model="editForm.label" placeholder="请输入节点名称" maxlength="100" />
        </el-form-item>
        <el-form-item label="节点类型">
          <el-select v-model="editForm.node_type" :disabled="editMode === 'edit' && editForm.node_type === 'root'">
            <el-option label="根节点" value="root" />
            <el-option label="模块" value="module" />
            <el-option label="测试点" value="test_point" />
            <el-option label="子测试点" value="sub_point" />
          </el-select>
        </el-form-item>
        <el-form-item label="优先级">
          <el-select v-model="editForm.priority">
            <el-option label="P0 - 最高" value="P0" />
            <el-option label="P1 - 高" value="P1" />
            <el-option label="P2 - 中" value="P2" />
            <el-option label="P3 - 低" value="P3" />
          </el-select>
        </el-form-item>
        <el-form-item label="推荐测试方法">
          <el-select v-model="editForm.test_method" clearable placeholder="自动推荐">
            <el-option label="等价类划分" value="equivalence_class" />
            <el-option label="边界值分析" value="boundary_value" />
            <el-option label="因果图法" value="cause_effect" />
            <el-option label="判定表法" value="decision_table" />
            <el-option label="场景法" value="scenario" />
            <el-option label="正交实验法" value="orthogonal" />
            <el-option label="状态迁移法" value="state_transition" />
          </el-select>
        </el-form-item>
        <el-form-item label="风险等级">
          <el-select v-model="editForm.risk_level">
            <el-option label="低" value="low" />
            <el-option label="中" value="medium" />
            <el-option label="高" value="high" />
            <el-option label="严重" value="critical" />
          </el-select>
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="editForm.description"
            type="textarea"
            :rows="3"
            placeholder="输入节点描述"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmEdit">
          {{ editMode === 'add' ? '添加' : '保存' }}
        </el-button>
      </template>
    </el-dialog>

    <!-- 节点详情侧边栏 -->
    <el-drawer
      v-model="detailDrawerVisible"
      title="节点详情"
      size="380px"
      direction="rtl"
    >
      <template v-if="selectedNode">
        <el-descriptions :column="1" border>
          <el-descriptions-item label="节点ID">{{ selectedNode.node_id }}</el-descriptions-item>
          <el-descriptions-item label="名称">{{ selectedNode.label }}</el-descriptions-item>
          <el-descriptions-item label="类型">{{ selectedNode.node_type }}</el-descriptions-item>
          <el-descriptions-item label="层级">{{ selectedNode.level }}</el-descriptions-item>
          <el-descriptions-item label="优先级">
            <el-tag :type="getPriorityType(selectedNode.priority)">{{ selectedNode.priority }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="推荐测试方法">
            {{ methodLabels[selectedNode.test_method as keyof typeof methodLabels] || selectedNode.test_method || '自动推荐' }}
          </el-descriptions-item>
          <el-descriptions-item label="风险等级">
            {{ riskLabels[selectedNode.risk_level as keyof typeof riskLabels] || selectedNode.risk_level }}
          </el-descriptions-item>
          <el-descriptions-item label="描述">
            {{ selectedNode.description || '无' }}
          </el-descriptions-item>
          <el-descriptions-item label="标签">
            <el-tag v-for="tag in selectedNode.tags" :key="tag" size="small">{{ tag }}</el-tag>
            <span v-if="!selectedNode.tags || selectedNode.tags.length === 0">无</span>
          </el-descriptions-item>
          <el-descriptions-item label="关联需求">{{ selectedNode.related_need_id || '无' }}</el-descriptions-item>
          <el-descriptions-item label="子节点数">{{ selectedNode.children?.length || 0 }}</el-descriptions-item>
        </el-descriptions>
      </template>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import {
  Plus, Check, Edit, Delete, HomeFilled, Folder, Document, Memo
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { MindMapNode } from '@/api/deepAnalysis'

const props = defineProps<{
  mindmapData: any
  readonly?: boolean
}>()

const emit = defineEmits<{
  (e: 'save', editedNodes: any[]): void
}>()

// 树形控件引用
const treeRef = ref()

// 树形数据
const treeData = ref<MindMapNode[]>([])

// 编辑状态
const editDialogVisible = ref(false)
const editMode = ref<'add' | 'edit'>('add')
const editForm = ref({
  node_id: '',
  label: '',
  node_type: 'test_point',
  priority: 'P2',
  test_method: '',
  risk_level: 'low',
  description: ''
})
const editingParentId = ref('')

// 详情抽屉
const detailDrawerVisible = ref(false)
const selectedNode = ref<MindMapNode | null>(null)

// 保存状态
const saving = ref(false)
const modifiedNodes = ref<Set<string>>(new Set())

// 风险等级标签
const riskLabels: Record<string, string> = {
  low: '低',
  medium: '中',
  high: '高',
  critical: '严重'
}

// 测试方法标签
const methodLabels: Record<string, string> = {
  equivalence_class: '等价类划分',
  boundary_value: '边界值分析',
  cause_effect: '因果图法',
  decision_table: '判定表法',
  scenario: '场景法',
  orthogonal: '正交实验法',
  state_transition: '状态迁移法'
}

// 树形控件属性映射
const treeProps = {
  children: 'children',
  label: 'label'
}

// 计算属性
const totalNodes = computed(() => {
  const count = (node: MindMapNode): number => {
    let c = 1
    if (node.children) {
      node.children.forEach(child => { c += count(child) })
    }
    return c
  }
  return treeData.value.reduce((sum, n) => sum + count(n), 0)
})

const modifiedCount = computed(() => modifiedNodes.value.size)

// 监视数据变化
watch(() => props.mindmapData, (newData) => {
  if (newData && newData.root_node) {
    treeData.value = [JSON.parse(JSON.stringify(newData.root_node))]
  }
}, { immediate: true, deep: true })

// 获取节点CSS类
function getNodeClass(node: MindMapNode) {
  return {
    'node-deleted': node.is_deleted,
    'node-modified': node.is_modified
  }
}

// 获取优先级标签类型
function getPriorityType(priority: string) {
  const map: Record<string, any> = { P0: 'danger', P1: 'warning', P2: 'info', P3: '' }
  return map[priority] || 'info'
}

// 获取风险等级标签类型
function getRiskType(risk: string) {
  const map: Record<string, any> = { low: 'info', medium: 'warning', high: 'danger', critical: 'danger' }
  return map[risk] || 'info'
}

// 展开全部
function expandAll() {
  const expandAllNodes = (nodes: any[]) => {
    nodes.forEach(node => {
      treeRef.value?.store?.setExpanded(node.node_id, true)
      if (node.children) expandAllNodes(node.children)
    })
  }
  expandAllNodes(treeData.value)
}

// 收起全部
function collapseAll() {
  const collapseAllNodes = (nodes: any[]) => {
    nodes.forEach(node => {
      if (node.node_type !== 'root') {
        treeRef.value?.store?.setExpanded(node.node_id, false)
      }
      if (node.children) collapseAllNodes(node.children)
    })
  }
  collapseAllNodes(treeData.value)
}

// 撤销修改
function resetChanges() {
  if (props.mindmapData && props.mindmapData.root_node) {
    treeData.value = [JSON.parse(JSON.stringify(props.mindmapData.root_node))]
    modifiedNodes.value.clear()
    ElMessage.success('已撤销所有修改')
  }
}

// 添加根级子节点
function addRootChild() {
  editMode.value = 'add'
  editForm.value = {
    node_id: '',
    label: '',
    node_type: 'module',
    priority: 'P2',
    test_method: '',
    risk_level: 'low',
    description: ''
  }
  editingParentId.value = 'root'
  editDialogVisible.value = true
}

// 添加子节点
function addChild(parent: MindMapNode) {
  editMode.value = 'add'
  editForm.value = {
    node_id: '',
    label: '',
    node_type: 'test_point',
    priority: parent.priority || 'P2',
    test_method: parent.test_method || '',
    risk_level: parent.risk_level || 'low',
    description: ''
  }
  editingParentId.value = parent.node_id
  editDialogVisible.value = true
}

// 编辑节点
function editNode(node: MindMapNode) {
  editMode.value = 'edit'
  editForm.value = {
    node_id: node.node_id,
    label: node.label,
    node_type: node.node_type,
    priority: node.priority,
    test_method: node.test_method || '',
    risk_level: node.risk_level,
    description: node.description || ''
  }
  editingParentId.value = ''
  editDialogVisible.value = true
}

// 确认编辑
function confirmEdit() {
  if (!editForm.value.label.trim()) {
    ElMessage.warning('请输入节点名称')
    return
  }

  if (editMode.value === 'add') {
    // 添加节点
    const newNode: MindMapNode = {
      node_id: `new_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`,
      parent_id: editingParentId.value,
      label: editForm.value.label,
      level: 0, // 将在查找父节点后设置
      order: 0,
      node_type: editForm.value.node_type,
      priority: editForm.value.priority,
      test_method: editForm.value.test_method || undefined,
      description: editForm.value.description || undefined,
      risk_level: editForm.value.risk_level,
      tags: [],
      is_modified: true,
      is_deleted: false,
      children: []
    }

    // 查找父节点并添加
    const findAndAdd = (nodes: MindMapNode[]): boolean => {
      for (const node of nodes) {
        if (node.node_id === editingParentId.value) {
          newNode.level = node.level + 1
          newNode.order = node.children.length + 1
          node.children.push(newNode)
          node.is_modified = true
          return true
        }
        if (node.children && findAndAdd(node.children)) return true
      }
      return false
    }

    if (!findAndAdd(treeData.value)) {
      ElMessage.error('未找到父节点')
      return
    }
    modifiedNodes.value.add(newNode.node_id)
  } else {
    // 编辑节点
    const findAndEdit = (nodes: MindMapNode[]): boolean => {
      for (const node of nodes) {
        if (node.node_id === editForm.value.node_id) {
          node.label = editForm.value.label
          node.node_type = editForm.value.node_type
          node.priority = editForm.value.priority
          node.test_method = editForm.value.test_method || undefined
          node.risk_level = editForm.value.risk_level
          node.description = editForm.value.description || undefined
          node.is_modified = true
          return true
        }
        if (node.children && findAndEdit(node.children)) return true
      }
      return false
    }

    findAndEdit(treeData.value)
    modifiedNodes.value.add(editForm.value.node_id)
  }

  editDialogVisible.value = false
  ElMessage.success(editMode.value === 'add' ? '节点已添加' : '节点已修改')
}

// 删除节点
async function deleteNode(node: MindMapNode) {
  try {
    await ElMessageBox.confirm(
      `确定要删除节点"${node.label}"及其所有子节点吗？`,
      '确认删除',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )

    const findAndDelete = (nodes: MindMapNode[]): boolean => {
      const idx = nodes.findIndex(n => n.node_id === node.node_id)
      if (idx !== -1) {
        nodes.splice(idx, 1)
        return true
      }
      for (const n of nodes) {
        if (n.children && findAndDelete(n.children)) return true
      }
      return false
    }

    if (findAndDelete(treeData.value)) {
      modifiedNodes.value.add(node.node_id)
      ElMessage.success('节点已删除')
    }
  } catch {
    // 用户取消
  }
}

// 节点点击
function handleNodeClick(data: MindMapNode) {
  selectedNode.value = data
  detailDrawerVisible.value = true
}

// 拖拽相关
function allowDrag(node: any) {
  return node.data.node_type !== 'root'
}

function allowDrop(draggingNode: any, dropNode: any, type: string) {
  // 不能拖到根节点之前
  if (dropNode.data.node_type === 'root' && type !== 'inner') {
    return false
  }
  // 不能拖到自己或子节点内部
  if (draggingNode.data.node_id === dropNode.data.node_id) {
    return false
  }
  return true
}

function handleDrop(draggingNode: any, dropNode: any, _dropType: string) {
  modifiedNodes.value.add(draggingNode.data.node_id)
  modifiedNodes.value.add(dropNode.data.node_id)
  ElMessage.success('节点已移动')
}

// 保存修改
function saveEdits() {
  const editedNodesList: any[] = []

  const collectModified = (nodes: MindMapNode[]) => {
    for (const node of nodes) {
      if (node.is_modified) {
        editedNodesList.push({
          node_id: node.node_id,
          label: node.label,
          node_type: node.node_type,
          priority: node.priority,
          test_method: node.test_method,
          description: node.description,
          risk_level: node.risk_level,
          parent_id: node.parent_id,
          is_deleted: node.is_deleted,
          is_modified: node.is_modified
        })
      }
      if (node.children) collectModified(node.children)
    }
  }
  collectModified(treeData.value)

  saving.value = true
  emit('save', editedNodesList)

  // 重置修改状态
  setTimeout(() => {
    saving.value = false
    modifiedNodes.value.clear()
    const resetModified = (nodes: MindMapNode[]) => {
      for (const node of nodes) {
        node.is_modified = false
        if (node.children) resetModified(node.children)
      }
    }
    resetModified(treeData.value)
  }, 500)
}
</script>

<style scoped>
.mindmap-editor {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: #fff;
  border-radius: 8px;
  overflow: hidden;
}

.editor-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  background: #f5f7fa;
  border-bottom: 1px solid #e4e7ed;
  flex-shrink: 0;
}

.toolbar-left,
.toolbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.mindmap-tree-container {
  flex: 1;
  overflow: auto;
  padding: 16px;
}

.tree-node-content {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 8px;
  border-radius: 4px;
  flex: 1;
  min-width: 0;
}

.tree-node-content:hover {
  background: #f0f5ff;
}

.tree-node-content.node-deleted {
  opacity: 0.4;
  text-decoration: line-through;
}

.node-icon {
  flex-shrink: 0;
  font-size: 16px;
}

.node-label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 14px;
}

.node-priority,
.node-risk,
.node-modified {
  flex-shrink: 0;
}

.node-actions {
  flex-shrink: 0;
  display: flex;
  gap: 2px;
  opacity: 0;
  transition: opacity 0.2s;
}

.tree-node-content:hover .node-actions {
  opacity: 1;
}

:deep(.el-tree-node__content) {
  height: auto;
  min-height: 36px;
  padding: 2px 0;
}

:deep(.el-tree-node__label) {
  flex: 1;
  min-width: 0;
}
</style>