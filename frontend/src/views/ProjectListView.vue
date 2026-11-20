<script setup lang="ts">
/**
 * 我的项目
 * 数据源：GET /api/v1/projects/stats（真实聚合统计）
 * 支持搜索、状态筛选、创建时间筛选、编辑、删除、查看处理进度。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import {
  Delete,
  Edit,
  FolderOpened,
  Plus,
  Refresh,
  RefreshLeft,
  Search,
  Tickets,
  UserFilled
} from '@element-plus/icons-vue'
import AppCard from '@/components/ui/AppCard.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import StatusTag from '@/components/ui/StatusTag.vue'
import { projectApi, type ProjectStatsItem } from '@/api/project'
import { formatDate, formatDateTime } from '@/utils/format'
import { t } from '@/i18n'

const router = useRouter()

const loading = ref(true)
const loadError = ref('')
const projects = ref<ProjectStatsItem[]>([])

const keyword = ref('')
const statusFilter = ref('')
const createdRange = ref<[string, string] | null>(null)

const statusOptions = computed(() => [
  { value: 'active', label: t('status.active') },
  { value: 'draft', label: t('status.draft') },
  { value: 'completed', label: t('status.completed') },
  { value: 'archived', label: t('status.archived') }
])

const hasActiveFilter = computed(
  () => Boolean(keyword.value.trim()) || Boolean(statusFilter.value) || Boolean(createdRange.value)
)

const filteredProjects = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return projects.value.filter((project) => {
    if (kw) {
      const name = project.name.toLowerCase()
      const description = (project.description || '').toLowerCase()
      if (!name.includes(kw) && !description.includes(kw)) return false
    }
    if (statusFilter.value && project.status !== statusFilter.value) return false
    if (createdRange.value) {
      const created = formatDate(project.created_at)
      if (!created || created < createdRange.value[0] || created > createdRange.value[1]) {
        return false
      }
    }
    return true
  })
})

function resolveError(error: unknown): string {
  const detail = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
  return detail || t('projects.loadError')
}

async function loadProjects() {
  loading.value = true
  loadError.value = ''
  try {
    const result = await projectApi.getStats()
    projects.value = result.items
  } catch (error) {
    projects.value = []
    loadError.value = resolveError(error)
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  keyword.value = ''
  statusFilter.value = ''
  createdRange.value = null
}

function openProject(project: ProjectStatsItem) {
  router.push({ path: '/analysis', query: { project_id: project.project_id } })
}

/* ===== 编辑 ===== */
const editVisible = ref(false)
const editSaving = ref(false)
const editFormRef = ref<FormInstance>()
const editForm = reactive({ project_id: '', name: '', description: '' })

const editRules: FormRules = {
  name: [
    { required: true, message: t('projects.nameRequired'), trigger: 'blur' },
    { max: 200, message: t('projects.nameTooLong'), trigger: 'blur' }
  ]
}

function openEdit(project: ProjectStatsItem) {
  editForm.project_id = project.project_id
  editForm.name = project.name
  editForm.description = project.description || ''
  editVisible.value = true
}

async function submitEdit() {
  const form = editFormRef.value
  if (!form) return
  const valid = await form.validate().catch(() => false)
  if (!valid) return

  editSaving.value = true
  try {
    await projectApi.update(editForm.project_id, {
      name: editForm.name.trim(),
      description: editForm.description.trim()
    })
    ElMessage.success(t('projects.updateSuccess'))
    editVisible.value = false
    await loadProjects()
  } catch (error) {
    ElMessage.error(resolveError(error))
  } finally {
    editSaving.value = false
  }
}

/* ===== 删除 ===== */
async function handleDelete(project: ProjectStatsItem) {
  try {
    await ElMessageBox.confirm(t('projects.deleteConfirm'), t('projects.deleteTitle'), {
      confirmButtonText: t('common.confirm'),
      cancelButtonText: t('common.cancel'),
      type: 'warning'
    })
  } catch {
    return
  }

  try {
    await projectApi.delete(project.project_id)
    ElMessage.success(t('projects.deleteSuccess'))
    await loadProjects()
  } catch (error) {
    ElMessage.error(resolveError(error))
  }
}

/* ===== 处理进度 ===== */
const progressVisible = ref(false)
const progressProject = ref<ProjectStatsItem | null>(null)

function openProgress(project: ProjectStatsItem) {
  progressProject.value = project
  progressVisible.value = true
}

onMounted(loadProjects)
</script>

<template>
  <div class="rt-page">
    <PageHeader :title="t('nav.projects')" :description="t('projects.desc')">
      <template #actions>
        <el-button @click="loadProjects">
          <el-icon class="btn-icon"><Refresh /></el-icon>
          {{ t('common.refresh') }}
        </el-button>
        <el-button type="primary" @click="router.push('/projects/new')">
          <el-icon class="btn-icon"><Plus /></el-icon>
          {{ t('nav.projectCreate') }}
        </el-button>
      </template>
    </PageHeader>

    <AppCard class="filters">
      <div class="filters__row">
        <el-input
          v-model="keyword"
          class="filters__search"
          :placeholder="t('projects.searchPlaceholder')"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>

        <el-select
          v-model="statusFilter"
          class="filters__status"
          :placeholder="t('projects.statusFilter')"
          clearable
        >
          <el-option
            v-for="option in statusOptions"
            :key="option.value"
            :label="option.label"
            :value="option.value"
          />
        </el-select>

        <el-date-picker
          v-model="createdRange"
          class="filters__date"
          type="daterange"
          value-format="YYYY-MM-DD"
          :start-placeholder="t('common.startDate')"
          :end-placeholder="t('common.endDate')"
          unlink-panels
        />

        <el-button v-if="hasActiveFilter" link type="primary" @click="resetFilters">
          <el-icon class="btn-icon"><RefreshLeft /></el-icon>
          {{ t('projects.reset') }}
        </el-button>

        <span class="filters__count">{{ t('projects.total', { count: filteredProjects.length }) }}</span>
      </div>
    </AppCard>

    <LoadingState v-if="loading" variant="skeleton" :rows="6" />

    <AppCard v-else-if="loadError">
      <ErrorState :message="loadError" show-retry @retry="loadProjects" />
    </AppCard>

    <AppCard v-else-if="projects.length === 0">
      <EmptyState
        :title="t('projects.emptyTitle')"
        :description="t('projects.emptyDesc')"
        :action-text="t('nav.projectCreate')"
        @action="router.push('/projects/new')"
      />
    </AppCard>

    <AppCard v-else-if="filteredProjects.length === 0">
      <EmptyState :title="t('projects.noMatchTitle')" :action-text="t('projects.reset')" @action="resetFilters" />
    </AppCard>

    <section v-else class="project-grid">
      <article v-for="project in filteredProjects" :key="project.project_id" class="project-card">
        <header class="project-card__head">
          <span class="project-card__icon">
            <el-icon><FolderOpened /></el-icon>
          </span>
          <div class="project-card__title-group">
            <h3 class="project-card__title" :title="project.name">{{ project.name }}</h3>
            <p class="project-card__id">{{ project.project_id }}</p>
          </div>
          <StatusTag :value="project.status" kind="project" dot />
        </header>

        <p class="project-card__desc" :class="{ 'is-empty': !project.description }">
          {{ project.description || t('common.noDescription') }}
        </p>

        <div class="project-card__metrics">
          <div class="metric">
            <span class="metric__value">{{ project.requirement_count }}</span>
            <span class="metric__label">{{ t('projects.requirementCount') }}</span>
          </div>
          <div class="metric">
            <span class="metric__value">{{ project.testcase_count }}</span>
            <span class="metric__label">{{ t('projects.testcaseCount') }}</span>
          </div>
          <div class="metric" :title="t('projects.mindmapUnavailable')">
            <span class="metric__value metric__value--muted">—</span>
            <span class="metric__label">{{ t('projects.mindmap') }}</span>
          </div>
        </div>

        <div class="project-card__stage">
          <span class="stage-chip" :class="`stage-chip--${project.stage}`">
            {{ t(`projects.stage.${project.stage}`) }}
          </span>
          <span class="project-card__time">
            {{ t('common.updatedAt') }} {{ formatDateTime(project.updated_at) }}
          </span>
        </div>

        <footer class="project-card__footer">
          <el-button type="primary" plain size="small" @click="openProject(project)">
            {{ t('projects.open') }}
          </el-button>
          <el-button link size="small" @click="openProgress(project)">
            <el-icon class="btn-icon"><Tickets /></el-icon>
            {{ t('projects.progress') }}
          </el-button>
          <span class="project-card__spacer"></span>
          <el-tooltip :content="t('common.edit')" placement="top">
            <el-button link size="small" @click="openEdit(project)">
              <el-icon><Edit /></el-icon>
            </el-button>
          </el-tooltip>
          <el-tooltip :content="t('common.delete')" placement="top">
            <el-button link size="small" type="danger" @click="handleDelete(project)">
              <el-icon><Delete /></el-icon>
            </el-button>
          </el-tooltip>
        </footer>
      </article>
    </section>

    <!-- 编辑弹窗 -->
    <el-dialog
      v-model="editVisible"
      :title="t('projects.editTitle')"
      width="520px"
      align-center
      destroy-on-close
    >
      <el-form ref="editFormRef" :model="editForm" :rules="editRules" label-position="top">
        <el-form-item :label="t('projects.nameLabel')" prop="name">
          <el-input v-model="editForm.name" maxlength="200" show-word-limit />
        </el-form-item>
        <el-form-item :label="t('projects.descLabel')" prop="description">
          <el-input
            v-model="editForm.description"
            type="textarea"
            :rows="4"
            maxlength="500"
            show-word-limit
            :placeholder="t('projects.descPlaceholder')"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="editSaving" @click="submitEdit">
          {{ t('common.save') }}
        </el-button>
      </template>
    </el-dialog>

    <!-- 处理进度抽屉 -->
    <el-drawer
      v-model="progressVisible"
      :title="t('projects.progressTitle')"
      size="420px"
      destroy-on-close
    >
      <div v-if="progressProject" class="progress">
        <div class="progress__section">
          <p class="progress__label">{{ t('projects.basicInfo') }}</p>
          <div class="progress__row">
            <span>{{ t('projects.nameLabel') }}</span>
            <span class="progress__value">{{ progressProject.name }}</span>
          </div>
          <div class="progress__row">
            <span>ID</span>
            <span class="progress__value">{{ progressProject.project_id }}</span>
          </div>
          <div class="progress__row">
            <span>{{ t('common.status') }}</span>
            <StatusTag :value="progressProject.status" kind="project" dot />
          </div>
          <div class="progress__row">
            <span>{{ t('common.createdAt') }}</span>
            <span class="progress__value">{{ formatDateTime(progressProject.created_at) }}</span>
          </div>
          <div class="progress__row">
            <span>{{ t('common.updatedAt') }}</span>
            <span class="progress__value">{{ formatDateTime(progressProject.updated_at) }}</span>
          </div>
        </div>

        <div class="progress__section">
          <p class="progress__label">{{ t('projects.assetsTitle') }}</p>
          <div class="progress__stats">
            <div class="progress-stat">
              <span class="progress-stat__value">{{ progressProject.requirement_count }}</span>
              <span class="progress-stat__label">{{ t('projects.requirementCount') }}</span>
            </div>
            <div class="progress-stat">
              <span class="progress-stat__value">{{ progressProject.testcase_count }}</span>
              <span class="progress-stat__label">{{ t('projects.testcaseCount') }}</span>
            </div>
          </div>
          <p class="progress__hint">
            <el-icon><UserFilled /></el-icon>
            {{ t('projects.mindmapHint') }}
          </p>
        </div>

        <div class="progress__section">
          <p class="progress__label">{{ t('projects.stageTitle') }}</p>
          <span class="stage-chip" :class="`stage-chip--${progressProject.stage}`">
            {{ t(`projects.stage.${progressProject.stage}`) }}
          </span>
          <p class="progress__hint">
            {{ t('common.updatedAt') }} {{ formatDateTime(progressProject.last_activity_at) }}
          </p>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.filters {
  margin-bottom: 16px;
}

.filters__row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.filters__search {
  width: 260px;
}

.filters__status {
  width: 160px;
}

.filters__date {
  width: 260px;
}

.filters__count {
  margin-left: auto;
  font-size: 12px;
  color: var(--rt-text-3);
}

.btn-icon {
  margin-right: 4px;
}

.project-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(330px, 1fr));
  gap: 14px;
}

.project-card {
  display: flex;
  flex-direction: column;
  padding: 18px;
  border: 1px solid var(--rt-border);
  border-radius: var(--rt-radius-lg);
  background: var(--rt-surface);
  box-shadow: var(--rt-shadow-sm);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.project-card:hover {
  border-color: var(--rt-primary-light);
  box-shadow: var(--rt-shadow-md);
}

.project-card__head {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.project-card__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border-radius: var(--rt-radius-md);
  background: var(--rt-primary-soft);
  color: var(--rt-primary);
  font-size: 17px;
  flex-shrink: 0;
}

.project-card__title-group {
  flex: 1;
  min-width: 0;
}

.project-card__title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--rt-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.project-card__id {
  margin: 2px 0 0;
  font-size: 11.5px;
  color: var(--rt-text-3);
  font-family: var(--rt-font-mono);
}

.project-card__desc {
  margin: 12px 0 0;
  font-size: 12.5px;
  line-height: 1.65;
  color: var(--rt-text-2);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: 40px;
}

.project-card__desc.is-empty {
  color: var(--rt-text-3);
}

.project-card__metrics {
  display: flex;
  gap: 10px;
  margin-top: 14px;
}

.metric {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 10px 12px;
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface-muted);
}

.metric__value {
  font-size: 18px;
  font-weight: 600;
  color: var(--rt-text);
  line-height: 1.2;
}

.metric__value--muted {
  color: var(--rt-text-3);
}

.metric__label {
  font-size: 11.5px;
  color: var(--rt-text-3);
}

.project-card__stage {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 12px;
}

.project-card__time {
  font-size: 11.5px;
  color: var(--rt-text-3);
  margin-left: auto;
}

.stage-chip {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: var(--rt-radius-pill);
  font-size: 11.5px;
  font-weight: 500;
  background: var(--rt-primary-soft);
  color: var(--rt-primary);
}

.stage-chip--awaiting_requirement {
  background: var(--rt-warning-soft);
  color: var(--rt-warning-text);
}

.stage-chip--cases_ready {
  background: var(--rt-success-soft);
  color: var(--rt-success);
}

.project-card__footer {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--rt-border-soft);
}

.project-card__spacer {
  flex: 1;
}

/* 抽屉 */
.progress__section + .progress__section {
  margin-top: 20px;
  padding-top: 18px;
  border-top: 1px solid var(--rt-border-soft);
}

.progress__label {
  margin: 0 0 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--rt-text-3);
  letter-spacing: 0.3px;
}

.progress__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 7px 0;
  font-size: 13px;
  color: var(--rt-text-2);
}

.progress__value {
  color: var(--rt-text);
  text-align: right;
  word-break: break-all;
}

.progress__stats {
  display: flex;
  gap: 12px;
}

.progress-stat {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 14px;
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface-muted);
}

.progress-stat__value {
  font-size: 22px;
  font-weight: 600;
  color: var(--rt-text);
}

.progress-stat__label {
  font-size: 12px;
  color: var(--rt-text-3);
}

.progress__hint {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin: 12px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--rt-text-3);
}

@media (max-width: 900px) {
  .filters__search,
  .filters__status,
  .filters__date {
    width: 100%;
  }

  .filters__count {
    margin-left: 0;
  }

  .project-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
