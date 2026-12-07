<script setup lang="ts">
/**
 * 项目详情：版本迭代 + 版本资产
 *
 * 一个项目下每个版本（迭代）存放本轮的需求文档与 UI 原型图，
 * 后续 AI 需求分析 / 思维导图 / 测试用例 / 测试执行都按版本生成与归档。
 */
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowLeft,
  Delete,
  Document,
  Download,
  Edit,
  MagicStick,
  Picture,
  Plus,
  Refresh,
  Tickets,
  UploadFilled,
  View
} from '@element-plus/icons-vue'
import AppCard from '@/components/ui/AppCard.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { projectApi, type ProjectInfo } from '@/api/project'
import { versionApi, type ProjectVersion, type VersionAsset } from '@/api/version'
import { workflowApi } from '@/api/workflow'
import { formatDateTime } from '@/utils/format'
import { t } from '@/i18n'

const route = useRoute()
const router = useRouter()
const projectId = computed(() => String(route.params.projectId || ''))

const project = ref<ProjectInfo | null>(null)
const versions = ref<ProjectVersion[]>([])
const selectedId = ref('')
const assets = ref<VersionAsset[]>([])
const loading = ref(true)
const assetsLoading = ref(false)
const loadError = ref('')
const generating = ref(false)
const uploading = ref(false)

const selectedVersion = computed(
  () => versions.value.find((item) => item.version_id === selectedId.value) || null
)
const requirementAssets = computed(() => assets.value.filter((item) => item.kind === 'requirement'))
const prototypeAssets = computed(() => assets.value.filter((item) => item.kind === 'prototype'))

const previewUrls = ref<Record<string, string>>({})
const previewVisible = ref(false)
const previewName = ref('')
const previewUrl = ref('')

function resolveError(error: unknown, fallback: string): string {
  const detail = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
  return detail || (error as { message?: string })?.message || fallback
}

function fileSize(size: number): string {
  if (!size) return '0 B'
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(1)} MB`
}

async function loadAll() {
  loading.value = true
  loadError.value = ''
  try {
    project.value = await projectApi.getById(projectId.value)
    const result = await versionApi.list(projectId.value)
    versions.value = result.data.items
    const queryVersion = typeof route.query.version_id === 'string' ? route.query.version_id : ''
    const target = queryVersion || selectedId.value || versions.value[0]?.version_id || ''
    if (target) {
      await selectVersion(target)
    } else {
      selectedId.value = ''
      assets.value = []
    }
  } catch (error) {
    loadError.value = resolveError(error, t('version.loadError'))
  } finally {
    loading.value = false
  }
}

async function selectVersion(versionId: string) {
  selectedId.value = versionId
  assetsLoading.value = true
  try {
    const result = await versionApi.listAssets(versionId)
    assets.value = result.data.items
    await cachePrototypeUrls(assets.value.filter((item) => item.kind === 'prototype'))
  } catch (error) {
    assets.value = []
    ElMessage.error(resolveError(error, t('version.assetsLoadError')))
  } finally {
    assetsLoading.value = false
  }
}

async function cachePrototypeUrls(items: VersionAsset[]) {
  for (const item of items) {
    if (previewUrls.value[item.asset_id]) continue
    try {
      const blob = await versionApi.assetBlob(item.asset_id)
      previewUrls.value[item.asset_id] = URL.createObjectURL(blob)
    } catch {
      // 单张预览失败不影响列表，点击时可再重试
    }
  }
}

function releaseUrls() {
  for (const url of Object.values(previewUrls.value)) URL.revokeObjectURL(url)
  previewUrls.value = {}
}

/* ===== 版本 ===== */
const versionDialogVisible = ref(false)
const versionSaving = ref(false)
const versionForm = reactive({ name: '', code: '', description: '', version_id: '' })
const editingVersion = computed(() => Boolean(versionForm.version_id))

function openCreateVersion() {
  versionForm.version_id = ''
  versionForm.name = `V1.${versions.value.length}`
  versionForm.code = `V1.${versions.value.length}`
  versionForm.description = ''
  versionDialogVisible.value = true
}

function openEditVersion(version: ProjectVersion) {
  versionForm.version_id = version.version_id
  versionForm.name = version.name
  versionForm.code = version.code || ''
  versionForm.description = version.description || ''
  versionDialogVisible.value = true
}

async function submitVersion() {
  if (!versionForm.name.trim()) {
    ElMessage.warning(t('version.nameRequired'))
    return
  }
  versionSaving.value = true
  try {
    if (editingVersion.value) {
      await versionApi.update(versionForm.version_id, {
        name: versionForm.name.trim(),
        code: versionForm.code.trim(),
        description: versionForm.description
      })
      ElMessage.success(t('version.updateSuccess'))
    } else {
      const result = await versionApi.create(projectId.value, {
        name: versionForm.name.trim(),
        code: versionForm.code.trim() || undefined,
        description: versionForm.description || undefined
      })
      ElMessage.success(t('version.createSuccess'))
      selectedId.value = result.data.version_id
    }
    versionDialogVisible.value = false
    await loadAll()
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  } finally {
    versionSaving.value = false
  }
}

async function removeVersion(version: ProjectVersion) {
  try {
    await ElMessageBox.confirm(
      t('version.deleteConfirm', { name: version.name }),
      t('common.delete'),
      { type: 'warning' }
    )
  } catch {
    return
  }
  try {
    await versionApi.remove(version.version_id)
    ElMessage.success(t('version.deleteSuccess'))
    if (selectedId.value === version.version_id) selectedId.value = ''
    await loadAll()
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  }
}

/* ===== 资产 ===== */
const requirementInput = ref<HTMLInputElement | null>(null)
const prototypeInput = ref<HTMLInputElement | null>(null)

function pickRequirement() {
  requirementInput.value?.click()
}

function pickPrototype() {
  prototypeInput.value?.click()
}

async function handleUpload(event: Event, kind: 'requirement' | 'prototype') {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || !selectedId.value) return

  uploading.value = true
  try {
    await versionApi.upload(selectedId.value, file, { kind })
    ElMessage.success(t('version.uploadSuccess'))
    await selectVersion(selectedId.value)
    await loadAll()
  } catch (error) {
    ElMessage.error(resolveError(error, t('version.uploadError')))
  } finally {
    uploading.value = false
  }
}

async function removeAsset(asset: VersionAsset) {
  try {
    await ElMessageBox.confirm(
      t('version.assetDeleteConfirm', { name: asset.file_name }),
      t('common.delete'),
      { type: 'warning' }
    )
  } catch {
    return
  }
  try {
    await versionApi.removeAsset(asset.asset_id)
    ElMessage.success(t('version.assetDeleteSuccess'))
    await selectVersion(selectedId.value)
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  }
}

async function openPreview(asset: VersionAsset) {
  previewName.value = asset.file_name
  previewVisible.value = true
  try {
    if (!previewUrls.value[asset.asset_id]) {
      const blob = await versionApi.assetBlob(asset.asset_id)
      previewUrls.value[asset.asset_id] = URL.createObjectURL(blob)
    }
    previewUrl.value = previewUrls.value[asset.asset_id]
  } catch (error) {
    previewUrl.value = ''
    ElMessage.error(resolveError(error, t('version.assetsLoadError')))
  }
}

async function downloadAsset(asset: VersionAsset) {
  try {
    const blob = await versionApi.assetBlob(asset.asset_id)
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = asset.file_name
    link.click()
    URL.revokeObjectURL(url)
  } catch (error) {
    ElMessage.error(resolveError(error, t('common.error')))
  }
}

/* ===== 生成分析 / 跳转 ===== */
async function generateAnalysis() {
  if (!selectedVersion.value) return
  if (assets.value.length === 0) {
    ElMessage.warning(t('version.needAssets'))
    return
  }
  generating.value = true
  try {
    const result = await workflowApi.generateAnalysis(projectId.value, selectedId.value)
    const analysisId = result.data?.analysis_id as string
    ElMessage.success(t('version.generateSuccess'))
    router.push({
      path: '/analysis',
      query: {
        analysis_id: analysisId,
        project_id: projectId.value,
        version_id: selectedId.value
      }
    })
  } catch (error) {
    ElMessage.error(resolveError(error, t('version.generateError')))
  } finally {
    generating.value = false
  }
}

function goAnalysis() {
  router.push({
    path: '/analysis',
    query: { project_id: projectId.value, version_id: selectedId.value }
  })
}

function goCases() {
  router.push({
    path: '/testcases',
    query: { project_id: projectId.value, version_id: selectedId.value }
  })
}

function goRuns() {
  router.push({
    path: '/test-runs',
    query: { project_id: projectId.value, version_id: selectedId.value }
  })
}

function goBack() {
  router.push('/projects')
}

onMounted(loadAll)
onBeforeUnmount(releaseUrls)
</script>

<template>
  <div class="project-detail">
    <PageHeader :title="project?.name || t('version.title')" :subtitle="project?.description || ''">
      <template #actions>
        <el-button :icon="ArrowLeft" @click="goBack">{{ t('common.back') }}</el-button>
        <el-button :icon="Refresh" :loading="loading" @click="loadAll">{{ t('common.refresh') }}</el-button>
      </template>
    </PageHeader>

    <LoadingState v-if="loading" :text="t('common.loading')" />
    <ErrorState v-else-if="loadError" :message="loadError" @retry="loadAll" />

    <div v-else class="detail-grid">
      <!-- 版本列表 -->
      <AppCard class="version-panel">
        <div class="panel-head">
          <span class="panel-title">{{ t('version.listTitle') }}</span>
          <el-button size="small" type="primary" plain :icon="Plus" @click="openCreateVersion">
            {{ t('version.create') }}
          </el-button>
        </div>

        <EmptyState
          v-if="versions.length === 0"
          :title="t('version.emptyTitle')"
          :description="t('version.emptyDesc')"
        />
        <ul v-else class="version-list">
          <li
            v-for="item in versions"
            :key="item.version_id"
            class="version-item"
            :class="{ 'is-active': item.version_id === selectedId }"
            @click="selectVersion(item.version_id)"
          >
            <div class="version-item__main">
              <span class="version-item__name">{{ item.name }}</span>
              <span v-if="item.code" class="version-item__code">{{ item.code }}</span>
            </div>
            <div class="version-item__meta">
              <span>{{ t('version.docCount', { count: item.requirement_count || 0 }) }}</span>
              <span>{{ t('version.prototypeCount', { count: item.prototype_count || 0 }) }}</span>
              <span>{{ t('version.analysisCount', { count: item.analysis_count || 0 }) }}</span>
            </div>
            <div class="version-item__actions" @click.stop>
              <el-button link size="small" :icon="Edit" @click="openEditVersion(item)" />
              <el-button link size="small" type="danger" :icon="Delete" @click="removeVersion(item)" />
            </div>
          </li>
        </ul>
      </AppCard>

      <!-- 版本内容 -->
      <div class="version-body">
        <AppCard v-if="!selectedVersion" class="placeholder">
          <EmptyState :title="t('version.selectTitle')" :description="t('version.selectDesc')" />
        </AppCard>

        <template v-else>
          <AppCard class="version-head">
            <div class="version-head__row">
              <div>
                <h3 class="version-head__title">{{ selectedVersion.name }}</h3>
                <p class="version-head__desc">
                  {{ selectedVersion.description || t('version.noDesc') }}
                </p>
              </div>
              <div class="version-head__actions">
                <el-button
                  type="primary"
                  :icon="MagicStick"
                  :loading="generating"
                  @click="generateAnalysis"
                >
                  {{ t('version.generateAnalysis') }}
                </el-button>
                <el-button :icon="Document" @click="goAnalysis">{{ t('version.goAnalysis') }}</el-button>
                <el-button :icon="Tickets" @click="goCases">{{ t('version.goCases') }}</el-button>
                <el-button :icon="View" @click="goRuns">{{ t('version.goRuns') }}</el-button>
              </div>
            </div>
          </AppCard>

          <AppCard class="asset-card">
            <div class="panel-head">
              <span class="panel-title">
                <el-icon><Document /></el-icon>
                {{ t('version.documents') }}
                <em class="count">{{ requirementAssets.length }}</em>
              </span>
              <el-button size="small" :icon="UploadFilled" :loading="uploading" @click="pickRequirement">
                {{ t('version.uploadDoc') }}
              </el-button>
              <input
                ref="requirementInput"
                type="file"
                accept=".pdf,.docx,.md,.txt"
                hidden
                @change="handleUpload($event, 'requirement')"
              />
            </div>

            <LoadingState v-if="assetsLoading" :text="t('common.loading')" />
            <EmptyState
              v-else-if="requirementAssets.length === 0"
              :title="t('version.noDocTitle')"
              :description="t('version.noDocDesc')"
            />
            <ul v-else class="asset-list">
              <li v-for="asset in requirementAssets" :key="asset.asset_id" class="asset-row">
                <el-icon class="asset-row__icon"><Document /></el-icon>
                <div class="asset-row__main">
                  <span class="asset-row__name">{{ asset.file_name }}</span>
                  <span class="asset-row__meta">
                    {{ fileSize(asset.file_size) }} · {{ formatDateTime(asset.created_at) }}
                    <span v-if="asset.has_text" class="asset-row__tag">{{ t('version.parsed') }}</span>
                  </span>
                </div>
                <div class="asset-row__actions">
                  <el-button link size="small" :icon="Download" @click="downloadAsset(asset)" />
                  <el-button link size="small" type="danger" :icon="Delete" @click="removeAsset(asset)" />
                </div>
              </li>
            </ul>
          </AppCard>

          <AppCard class="asset-card">
            <div class="panel-head">
              <span class="panel-title">
                <el-icon><Picture /></el-icon>
                {{ t('version.prototypes') }}
                <em class="count">{{ prototypeAssets.length }}</em>
              </span>
              <el-button size="small" :icon="UploadFilled" :loading="uploading" @click="pickPrototype">
                {{ t('version.uploadPrototype') }}
              </el-button>
              <input
                ref="prototypeInput"
                type="file"
                accept="image/*"
                hidden
                @change="handleUpload($event, 'prototype')"
              />
            </div>

            <EmptyState
              v-if="prototypeAssets.length === 0"
              :title="t('version.noPrototypeTitle')"
              :description="t('version.noPrototypeDesc')"
            />
            <div v-else class="prototype-grid">
              <figure
                v-for="asset in prototypeAssets"
                :key="asset.asset_id"
                class="prototype-card"
                @click="openPreview(asset)"
              >
                <img
                  v-if="previewUrls[asset.asset_id]"
                  :src="previewUrls[asset.asset_id]"
                  :alt="asset.file_name"
                />
                <div v-else class="prototype-card__placeholder">
                  <el-icon><Picture /></el-icon>
                </div>
                <figcaption class="prototype-card__caption">
                  <span class="prototype-card__name">{{ asset.file_name }}</span>
                  <el-button
                    link
                    size="small"
                    type="danger"
                    :icon="Delete"
                    @click.stop="removeAsset(asset)"
                  />
                </figcaption>
              </figure>
            </div>
          </AppCard>
        </template>
      </div>
    </div>

    <!-- 版本弹窗 -->
    <el-dialog
      v-model="versionDialogVisible"
      :title="editingVersion ? t('version.editTitle') : t('version.createTitle')"
      width="520px"
      align-center
      destroy-on-close
    >
      <el-form :model="versionForm" label-position="top">
        <el-form-item :label="t('version.nameLabel')" required>
          <el-input v-model="versionForm.name" maxlength="100" show-word-limit />
        </el-form-item>
        <el-form-item :label="t('version.codeLabel')">
          <el-input v-model="versionForm.code" maxlength="50" :placeholder="t('version.codePlaceholder')" />
        </el-form-item>
        <el-form-item :label="t('version.descLabel')">
          <el-input v-model="versionForm.description" type="textarea" :rows="3" maxlength="500" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="versionDialogVisible = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="versionSaving" @click="submitVersion">
          {{ t('common.save') }}
        </el-button>
      </template>
    </el-dialog>

    <!-- 原型预览 -->
    <el-dialog v-model="previewVisible" :title="previewName" width="80%" align-center destroy-on-close>
      <div class="preview-box">
        <img v-if="previewUrl" :src="previewUrl" :alt="previewName" />
        <EmptyState v-else :title="t('version.previewFailed')" />
      </div>
    </el-dialog>
  </div>
</template>

<style scoped>
.detail-grid {
  display: grid;
  grid-template-columns: 300px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.version-panel {
  position: sticky;
  top: 12px;
}

.panel-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.panel-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
  color: var(--rt-text-strong, #e8eefc);
}

.panel-title .count {
  font-style: normal;
  font-size: 12px;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--rt-surface-2, rgba(255, 255, 255, 0.08));
  color: var(--rt-text-muted, #9aa7c2);
}

.panel-head > .el-button:last-of-type {
  margin-left: auto;
}

.version-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.version-item {
  position: relative;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid var(--rt-border, rgba(255, 255, 255, 0.08));
  background: var(--rt-surface-1, rgba(255, 255, 255, 0.03));
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.version-item:hover {
  border-color: var(--rt-accent, #4f8cff);
}

.version-item.is-active {
  border-color: var(--rt-accent, #4f8cff);
  background: var(--rt-accent-soft, rgba(79, 140, 255, 0.12));
}

.version-item__main {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.version-item__name {
  font-weight: 600;
  color: var(--rt-text-strong, #e8eefc);
}

.version-item__code {
  font-size: 12px;
  color: var(--rt-text-muted, #9aa7c2);
}

.version-item__meta {
  margin-top: 6px;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 12px;
  color: var(--rt-text-muted, #9aa7c2);
}

.version-item__actions {
  position: absolute;
  top: 6px;
  right: 6px;
  opacity: 0;
  transition: opacity 0.15s ease;
}

.version-item:hover .version-item__actions {
  opacity: 1;
}

.version-body {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.version-head__row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.version-head__title {
  margin: 0 0 4px;
  font-size: 18px;
  color: var(--rt-text-strong, #e8eefc);
}

.version-head__desc {
  margin: 0;
  font-size: 13px;
  color: var(--rt-text-muted, #9aa7c2);
}

.version-head__actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.asset-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.asset-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 8px;
  background: var(--rt-surface-1, rgba(255, 255, 255, 0.03));
}

.asset-row__icon {
  color: var(--rt-accent, #4f8cff);
}

.asset-row__main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  flex: 1;
}

.asset-row__name {
  color: var(--rt-text-strong, #e8eefc);
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.asset-row__meta {
  font-size: 12px;
  color: var(--rt-text-muted, #9aa7c2);
  display: flex;
  gap: 8px;
  align-items: center;
}

.asset-row__tag {
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(64, 196, 128, 0.16);
  color: #4ecb8d;
}

.prototype-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 12px;
}

.prototype-card {
  margin: 0;
  border-radius: 10px;
  overflow: hidden;
  border: 1px solid var(--rt-border, rgba(255, 255, 255, 0.08));
  background: var(--rt-surface-1, rgba(255, 255, 255, 0.03));
  cursor: pointer;
}

.prototype-card img {
  width: 100%;
  height: 120px;
  object-fit: cover;
  display: block;
}

.prototype-card__placeholder {
  height: 120px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--rt-text-muted, #9aa7c2);
  font-size: 26px;
}

.prototype-card__caption {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 8px;
  font-size: 12px;
  color: var(--rt-text-muted, #9aa7c2);
}

.prototype-card__name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.preview-box {
  display: flex;
  justify-content: center;
  max-height: 70vh;
  overflow: auto;
}

.preview-box img {
  max-width: 100%;
}

@media (max-width: 1100px) {
  .detail-grid {
    grid-template-columns: 1fr;
  }
  .version-panel {
    position: static;
  }
}
</style>
