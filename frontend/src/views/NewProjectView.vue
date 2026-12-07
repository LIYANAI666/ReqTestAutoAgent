<script setup lang="ts">
/**
 * 新建项目（三步式）
 * 1) 上传需求文件（前端校验 + 真实上传进度）
 * 2) 项目配置
 * 3) 确认创建：POST /projects 创建项目，再逐个调用 /workflow/upload 做真实 AI 分析
 *
 * 说明：后端 /workflow/upload 依赖 LLM，未配置密钥时会返回明确错误，
 * 此时项目会保留、文件标记失败并可重试，不做任何“假成功”。
 */
import { computed, onMounted, ref } from 'vue'
import { onBeforeRouteLeave, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import {
  CircleCheck,
  CircleClose,
  Delete,
  Document,
  Loading,
  Picture,
  Right,
  UploadFilled,
  Warning
} from '@element-plus/icons-vue'
import AppCard from '@/components/ui/AppCard.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { projectApi } from '@/api/project'
import { workflowApi } from '@/api/workflow'
import { isLlmReady } from '@/utils/llmReady'
import {
  preserveOnNextMount,
  resetWizardState,
  skipLeaveGuard,
  wizardCreatedId,
  wizardFiles,
  wizardForm,
  wizardStep,
  type WizardFileItem,
  type WizardItemStatus
} from '@/stores/projectWizard'
import { t } from '@/i18n'

const router = useRouter()

const DOC_EXTS = ['pdf', 'docx', 'md', 'txt']
const IMAGE_EXTS = ['png', 'jpg', 'jpeg', 'webp', 'gif', 'bmp']
const MAX_SIZE = 50 * 1024 * 1024

type ItemStatus = WizardItemStatus
type FileItem = WizardFileItem

// 状态放在模块级 store：去「AI 模型管理」配好 key 再回来，文件与表单都还在
const step = wizardStep
const files = wizardFiles
const dragging = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

const formRef = ref<FormInstance>()
const form = wizardForm

const rules = computed<FormRules>(() => ({
  name: [
    { required: true, message: t('createProject.nameRequired'), trigger: 'blur' },
    { max: 200, message: t('createProject.nameTooLong'), trigger: 'blur' }
  ],
  source: [{ required: true, message: t('createProject.sourceRequired'), trigger: 'change' }]
}))

const accept = computed(() =>
  [...DOC_EXTS, ...(form.includePrototype ? IMAGE_EXTS : [])].map((ext) => `.${ext}`).join(',')
)

const sourceOptions = computed(() => [
  { value: 'prd', label: t('createProject.sourcePrd') },
  { value: 'design', label: t('createProject.sourceDesign') },
  { value: 'meeting', label: t('createProject.sourceMeeting') },
  { value: 'other', label: t('createProject.sourceOther') }
])

const sourceLabel = computed(
  () => sourceOptions.value.find((item) => item.value === form.source)?.label || ''
)

const creating = ref(false)
const createdProjectId = wizardCreatedId
const created = computed(() => Boolean(createdProjectId.value))

/**
 * 模型就绪状态：null 表示还没探测完。
 * 未配置时整页顶部给横幅，点「创建项目」再拦一次并引导去配置，
 * 而不是让文件上传阶段逐个报「未配置密钥」。
 */
const llmReady = ref<boolean | null>(null)

async function refreshLlmReady() {
  llmReady.value = await isLlmReady()
}

onMounted(() => {
  // 只有「去配置模型」这种主动离开才恢复上一次的进度，正常进入一律重来
  if (!preserveOnNextMount.value) resetWizardState()
  preserveOnNextMount.value = false
  refreshLlmReady()
})

function goConfigureModel() {
  // 记住这次离开是有意的：保住已上传文件，同时跳过「放弃创建」确认
  preserveOnNextMount.value = true
  skipLeaveGuard.value = true
  router.push('/models')
}

/** 未配置模型时拦下创建动作，并给出唯一有效出路：去配置 */
async function confirmLlmGate(): Promise<boolean> {
  if (llmReady.value === null) await refreshLlmReady()
  if (llmReady.value !== false) return true

  try {
    await ElMessageBox.confirm(
      t('createProject.llmRequiredBody'),
      t('createProject.llmRequiredTitle'),
      {
        confirmButtonText: t('createProject.llmGoConfig'),
        cancelButtonText: t('common.cancel'),
        type: 'warning'
      }
    )
    goConfigureModel()
  } catch {
    // 用户选择取消：留在当前页，不创建项目
  }
  return false
}

const successCount = computed(() => files.value.filter((item) => item.status === 'success').length)
const failedCount = computed(() => files.value.filter((item) => item.status === 'failed').length)

const stepsActive = computed(() => (created.value ? 3 : step.value))

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

function statusLabel(status: ItemStatus): string {
  if (status === 'uploading') return t('createProject.statusUploading')
  if (status === 'success') return t('createProject.statusSuccess')
  if (status === 'failed') return t('createProject.statusFailed')
  return t('createProject.statusPending')
}

function addFiles(list: File[]) {
  for (const file of list) {
    const ext = file.name.includes('.') ? file.name.split('.').pop()!.toLowerCase() : ''
    const isImage = IMAGE_EXTS.includes(ext)

    if (!DOC_EXTS.includes(ext) && !IMAGE_EXTS.includes(ext)) {
      ElMessage.warning(t('createProject.unsupportedType', { name: file.name }))
      continue
    }
    if (isImage && !form.includePrototype) {
      ElMessage.warning(t('createProject.imageNotAllowed', { name: file.name }))
      continue
    }
    if (file.size > MAX_SIZE) {
      ElMessage.warning(t('createProject.fileTooLarge', { name: file.name }))
      continue
    }
    if (files.value.some((item) => item.name === file.name && item.size === file.size)) {
      ElMessage.warning(t('createProject.duplicateFile', { name: file.name }))
      continue
    }

    files.value.push({
      uid: `${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
      file,
      name: file.name,
      size: file.size,
      ext,
      isImage,
      status: 'pending',
      progress: 0
    })
  }

  if (!form.name && files.value.length > 0) {
    const first = files.value[0].name
    form.name = first.includes('.') ? first.slice(0, first.lastIndexOf('.')) : first
  }
  if (files.value.some((item) => item.isImage)) {
    form.includePrototype = true
  }
}

function openFilePicker() {
  fileInput.value?.click()
}

function onInputChange(event: Event) {
  const input = event.target as HTMLInputElement
  if (input.files) addFiles(Array.from(input.files))
  input.value = ''
}

function onDrop(event: DragEvent) {
  dragging.value = false
  if (creating.value) return
  const dropped = event.dataTransfer?.files
  if (dropped) addFiles(Array.from(dropped))
}

function removeFile(uid: string) {
  if (creating.value) return
  files.value = files.value.filter((item) => item.uid !== uid)
}

function togglePrototype(value: boolean) {
  if (!value && files.value.some((item) => item.isImage)) {
    ElMessage.warning(t('createProject.imageNotAllowed', { name: files.value.find((i) => i.isImage)?.name || '' }))
    form.includePrototype = true
    return
  }
  form.includePrototype = value
}

function goNext() {
  if (files.value.length === 0) {
    ElMessage.warning(t('createProject.noFiles'))
    return
  }
  step.value = 1
}

/** 配置页的「下一步」：先校验表单再进确认页，避免确认页再回头校验（表单已卸载，校验必然失败） */
async function goConfirm() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  step.value = 2
}

function goPrev() {
  step.value = Math.max(0, step.value - 1)
}

function buildDescription(): string {
  const meta = [`${t('createProject.sourceLabel')}: ${sourceLabel.value}`]
  meta.push(`${t('createProject.prototypeLabel')}: ${form.includePrototype ? t('common.yes') : t('common.no')}`)
  const text = form.description.trim()
  return text ? `${meta.join(' · ')}\n\n${text}` : meta.join(' · ')
}

function resolveError(error: unknown): string {
  const detail = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail
  if (detail) return detail
  const message = (error as { message?: string })?.message
  return message || t('common.error')
}

async function uploadItem(item: FileItem) {
  item.status = 'uploading'
  item.progress = 0
  item.error = undefined
  try {
    const response = await workflowApi.upload(item.file, (percent) => {
      item.progress = percent
    })
    item.status = 'success'
    item.progress = 100
    item.analysisId = response.analysis_id
  } catch (error) {
    item.status = 'failed'
    item.error = resolveError(error)
  }
}

async function handleCreate() {
  // 确认页的表单已经卸载，不能再依赖 formRef 校验，改为直接判关键字段
  if (!form.name.trim()) {
    step.value = 1
    ElMessage.warning(t('createProject.nameRequired'))
    return
  }
  if (files.value.length === 0) {
    step.value = 0
    ElMessage.warning(t('createProject.noFiles'))
    return
  }
  if (!(await confirmLlmGate())) return

  creating.value = true
  try {
    const project = await projectApi.create({
      name: form.name.trim(),
      description: buildDescription()
    })
    createdProjectId.value = project.project_id
  } catch (error) {
    ElMessage.error(resolveError(error))
    creating.value = false
    return
  }

  for (const item of files.value) {
    await uploadItem(item)
  }

  creating.value = false
  step.value = 3
}

async function retryFailed() {
  creating.value = true
  for (const item of files.value.filter((entry) => entry.status === 'failed')) {
    await uploadItem(item)
  }
  creating.value = false
}

function resetWizard() {
  resetWizardState()
}

async function copyProjectId() {
  try {
    await navigator.clipboard.writeText(createdProjectId.value)
    ElMessage.success(t('createProject.copied'))
  } catch {
    ElMessage.warning(createdProjectId.value)
  }
}

onBeforeRouteLeave(async () => {
  if (creating.value) {
    ElMessage.warning(t('common.loading'))
    return false
  }
  // 去配置模型属于用户明确选择，不该再弹「放弃创建」
  if (skipLeaveGuard.value) {
    skipLeaveGuard.value = false
    return true
  }
  if (created.value || files.value.length === 0) return true
  try {
    await ElMessageBox.confirm(t('createProject.discardConfirm'), t('createProject.discardTitle'), {
      confirmButtonText: t('common.confirm'),
      cancelButtonText: t('common.cancel'),
      type: 'warning'
    })
    return true
  } catch {
    return false
  }
})
</script>

<template>
  <div class="rt-page">
    <PageHeader
      :title="t('nav.projectCreate')"
      :description="t('createProject.uploadDesc')"
      :breadcrumb="[
        { label: t('nav.projects'), to: '/projects' },
        { label: t('nav.projectCreate') }
      ]"
    />

    <AppCard class="wizard">
      <div v-if="llmReady === false" class="llm-banner">
        <el-icon class="llm-banner__icon"><Warning /></el-icon>
        <div class="llm-banner__body">
          <p class="llm-banner__title">{{ t('createProject.llmBannerTitle') }}</p>
          <p class="llm-banner__text">{{ t('createProject.llmBannerBody') }}</p>
        </div>
        <el-button size="small" type="primary" @click="goConfigureModel">
          {{ t('createProject.llmBannerAction') }}
        </el-button>
      </div>

      <el-steps :active="stepsActive" finish-status="success" align-center class="wizard__steps">
        <el-step :title="t('createProject.stepUpload')" />
        <el-step :title="t('createProject.stepConfig')" />
        <el-step :title="t('createProject.stepConfirm')" />
      </el-steps>

      <!-- 第一步：上传 -->
      <div v-if="step === 0" class="pane">
        <div
          class="dropzone"
          :class="{ 'is-active': dragging }"
          role="button"
          tabindex="0"
          @click="openFilePicker"
          @keydown.enter="openFilePicker"
          @dragover.prevent="dragging = true"
          @dragenter.prevent="dragging = true"
          @dragleave.prevent="dragging = false"
          @drop.prevent="onDrop"
        >
          <el-icon class="dropzone__icon"><UploadFilled /></el-icon>
          <p class="dropzone__title">
            {{ dragging ? t('createProject.dropActive') : t('createProject.clickUpload') }}
          </p>
          <p class="dropzone__hint">
            {{ t('createProject.supported') }}：{{ DOC_EXTS.join(' / ') }}
            <template v-if="form.includePrototype"> · {{ IMAGE_EXTS.join(' / ') }}</template>
          </p>
          <p class="dropzone__hint dropzone__hint--muted">{{ t('createProject.sizeHint') }}</p>
          <p class="dropzone__hint dropzone__hint--warn">{{ t('createProject.imageHint') }}</p>
        </div>

        <input
          ref="fileInput"
          type="file"
          multiple
          class="hidden-input"
          :accept="accept"
          @change="onInputChange"
        />

        <div class="proto-toggle">
          <el-switch
            :model-value="form.includePrototype"
            @update:model-value="togglePrototype(Boolean($event))"
          />
          <div>
            <p class="proto-toggle__title">{{ t('createProject.prototypeLabel') }}</p>
            <p class="proto-toggle__desc">
              {{ form.includePrototype ? t('createProject.prototypeOn') : t('createProject.prototypeOff') }}
            </p>
          </div>
        </div>

        <div class="file-list">
          <div class="file-list__head">
            <span>{{ t('createProject.fileList') }}</span>
            <span class="file-list__count">{{ files.length }}</span>
          </div>

          <p v-if="files.length === 0" class="file-list__empty">{{ t('createProject.noFiles') }}</p>

          <ul v-else class="file-rows">
            <li v-for="item in files" :key="item.uid" class="file-row">
              <span class="file-row__icon">
                <el-icon><Picture v-if="item.isImage" /><Document v-else /></el-icon>
              </span>
              <div class="file-row__info">
                <p class="file-row__name" :title="item.name">{{ item.name }}</p>
                <p class="file-row__meta">
                  {{ item.ext.toUpperCase() }} · {{ formatSize(item.size) }}
                </p>
              </div>
              <el-button link type="danger" @click="removeFile(item.uid)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </li>
          </ul>
        </div>

        <div class="pane__actions">
          <el-button @click="router.push('/projects')">{{ t('common.cancel') }}</el-button>
          <el-button type="primary" :disabled="files.length === 0" @click="goNext">
            {{ t('createProject.next') }}
            <el-icon class="btn-icon-right"><Right /></el-icon>
          </el-button>
        </div>
      </div>

      <!-- 第二步：配置 -->
      <div v-else-if="step === 1" class="pane">
        <el-form ref="formRef" :model="form" :rules="rules" label-position="top" class="config-form">
          <el-form-item :label="t('createProject.nameLabel')" prop="name">
            <el-input v-model="form.name" maxlength="200" show-word-limit />
          </el-form-item>

          <el-form-item :label="t('createProject.descLabel')" prop="description">
            <el-input
              v-model="form.description"
              type="textarea"
              :rows="4"
              maxlength="800"
              show-word-limit
              :placeholder="t('projects.descPlaceholder')"
            />
          </el-form-item>

          <el-form-item :label="t('createProject.sourceLabel')" prop="source">
            <el-select v-model="form.source" class="config-form__select">
              <el-option
                v-for="option in sourceOptions"
                :key="option.value"
                :label="option.label"
                :value="option.value"
              />
            </el-select>
          </el-form-item>

          <el-form-item :label="t('createProject.prototypeLabel')">
            <el-switch
              :model-value="form.includePrototype"
              @update:model-value="togglePrototype(Boolean($event))"
            />
            <span class="config-form__switch-desc">
              {{ form.includePrototype ? t('createProject.prototypeOn') : t('createProject.prototypeOff') }}
            </span>
          </el-form-item>

          <div class="ai-note">
            <p class="ai-note__title">{{ t('createProject.aiTitle') }}</p>
            <p class="ai-note__text">{{ t('createProject.aiHint') }}</p>
          </div>
        </el-form>

        <div class="pane__actions">
          <el-button @click="goPrev">{{ t('createProject.prev') }}</el-button>
          <el-button type="primary" @click="goConfirm">{{ t('createProject.next') }}</el-button>
        </div>
      </div>

      <!-- 第三步：确认 / 结果 -->
      <div v-else class="pane">
        <template v-if="!createdProjectId">
          <div class="summary">
            <section class="summary__block">
              <p class="summary__label">{{ t('createProject.confirmInfo') }}</p>
              <div class="summary__row">
                <span>{{ t('createProject.nameLabel') }}</span>
                <span class="summary__value">{{ form.name }}</span>
              </div>
              <div class="summary__row">
                <span>{{ t('createProject.sourceLabel') }}</span>
                <span class="summary__value">{{ sourceLabel }}</span>
              </div>
              <div class="summary__row">
                <span>{{ t('createProject.prototypeLabel') }}</span>
                <span class="summary__value">
                  {{ form.includePrototype ? t('common.yes') : t('common.no') }}
                </span>
              </div>
              <div class="summary__row summary__row--column">
                <span>{{ t('createProject.descLabel') }}</span>
                <p class="summary__desc">{{ buildDescription() }}</p>
              </div>
            </section>

            <section class="summary__block">
              <p class="summary__label">{{ t('createProject.confirmFiles') }}</p>
              <ul class="file-rows file-rows--compact">
                <li v-for="item in files" :key="item.uid" class="file-row">
                  <span class="file-row__icon">
                    <el-icon><Picture v-if="item.isImage" /><Document v-else /></el-icon>
                  </span>
                  <div class="file-row__info">
                    <p class="file-row__name">{{ item.name }}</p>
                    <p class="file-row__meta">{{ item.ext.toUpperCase() }} · {{ formatSize(item.size) }}</p>
                  </div>
                  <span v-if="item.status === 'uploading'" class="item-status is-uploading">
                    <el-icon class="rotating"><Loading /></el-icon>
                    {{ statusLabel(item.status) }}
                  </span>
                  <span v-else-if="item.status === 'success'" class="item-status is-success">
                    <el-icon><CircleCheck /></el-icon>{{ statusLabel(item.status) }}
                  </span>
                  <span v-else-if="item.status === 'failed'" class="item-status is-failed">
                    <el-icon><CircleClose /></el-icon>{{ statusLabel(item.status) }}
                  </span>
                  <span v-else class="item-status">{{ statusLabel(item.status) }}</span>
                </li>
              </ul>
              <p class="summary__note">{{ t('createProject.confirmNote') }}</p>
            </section>
          </div>

          <div class="pane__actions">
            <el-button :disabled="creating" @click="goPrev">{{ t('createProject.prev') }}</el-button>
            <el-button type="primary" :loading="creating" @click="handleCreate">
              {{ creating ? t('createProject.creating') : t('createProject.create') }}
            </el-button>
          </div>
        </template>

        <template v-else>
          <div class="result">
            <div class="result__head">
              <el-icon class="result__icon"><CircleCheck /></el-icon>
              <div>
                <p class="result__title">{{ t('createProject.resultProject') }}</p>
                <p class="result__id">
                  {{ createdProjectId }}
                  <el-button link type="primary" size="small" @click="copyProjectId">
                    {{ t('createProject.copyId') }}
                  </el-button>
                </p>
              </div>
            </div>

            <ul class="file-rows">
              <li v-for="item in files" :key="item.uid" class="file-row">
                <span class="file-row__icon">
                  <el-icon><Picture v-if="item.isImage" /><Document v-else /></el-icon>
                </span>
                <div class="file-row__info">
                  <p class="file-row__name">{{ item.name }}</p>
                  <p v-if="item.analysisId" class="file-row__meta">
                    analysis_id: {{ item.analysisId }}
                  </p>
                  <p v-else-if="item.error" class="file-row__error">{{ item.error }}</p>
                </div>
                <span v-if="item.status === 'success'" class="item-status is-success">
                  <el-icon><CircleCheck /></el-icon>{{ statusLabel(item.status) }}
                </span>
                <span v-else class="item-status is-failed">
                  <el-icon><CircleClose /></el-icon>{{ statusLabel(item.status) }}
                </span>
              </li>
            </ul>

            <div v-if="failedCount > 0" class="result__warning">
              <p>{{ t('createProject.resultFailedHint') }}</p>
              <el-button size="small" type="primary" plain :loading="creating" @click="retryFailed">
                {{ t('createProject.retry') }}
              </el-button>
            </div>

            <div class="pane__actions">
              <el-button @click="resetWizard">{{ t('createProject.createAnother') }}</el-button>
              <el-button type="primary" @click="router.push('/projects')">
                {{ t('createProject.goProjects') }}
              </el-button>
            </div>

            <p v-if="successCount > 0" class="result__hint">
              {{ t('createProject.resultFiles') }}：{{ successCount }} / {{ files.length }}
            </p>
          </div>
        </template>
      </div>
    </AppCard>
  </div>
</template>

<style scoped>
.wizard {
  max-width: 960px;
  margin: 0 auto;
}

.wizard__steps {
  margin: 4px 0 26px;
}

/* 未配置模型时的整页提示条：只在确实没有可用配置时出现 */
.llm-banner {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 18px;
  padding: 12px 14px;
  border: 1px solid var(--rt-warning-border);
  border-radius: var(--rt-radius-md);
  background: var(--rt-warning-soft);
}

.llm-banner__icon {
  font-size: 18px;
  color: var(--rt-warning-text);
  flex-shrink: 0;
}

.llm-banner__body {
  flex: 1;
  min-width: 0;
}

.llm-banner__title {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--rt-warning-text);
}

.llm-banner__text {
  margin: 3px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--rt-text-2);
}

.pane {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

/* 拖拽上传 */
.dropzone {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 38px 24px;
  border: 2px dashed var(--rt-border);
  border-radius: var(--rt-radius-lg);
  background: var(--rt-surface-muted);
  text-align: center;
  cursor: pointer;
  transition: border-color 0.2s ease, background 0.2s ease;
}

.dropzone:hover,
.dropzone.is-active {
  border-color: var(--rt-primary);
  background: var(--rt-primary-soft);
}

.dropzone__icon {
  font-size: 38px;
  color: var(--rt-primary);
  margin-bottom: 6px;
}

.dropzone__title {
  margin: 0;
  font-size: 14px;
  font-weight: 500;
  color: var(--rt-text);
}

.dropzone__hint {
  margin: 0;
  font-size: 12px;
  color: var(--rt-text-2);
}

.dropzone__hint--muted {
  color: var(--rt-text-3);
}

.dropzone__hint--warn {
  color: var(--rt-warning-text);
}

.hidden-input {
  display: none;
}

.proto-toggle {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border: 1px solid var(--rt-border-soft);
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface);
}

.proto-toggle__title {
  margin: 0;
  font-size: 13px;
  font-weight: 500;
  color: var(--rt-text);
}

.proto-toggle__desc {
  margin: 2px 0 0;
  font-size: 12px;
  color: var(--rt-text-3);
}

/* 文件列表 */
.file-list__head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
  font-size: 13px;
  font-weight: 600;
  color: var(--rt-text);
}

.file-list__count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 20px;
  padding: 0 6px;
  border-radius: var(--rt-radius-pill);
  background: var(--rt-primary-soft);
  color: var(--rt-primary);
  font-size: 11px;
}

.file-list__empty {
  margin: 0;
  padding: 20px;
  border: 1px dashed var(--rt-border);
  border-radius: var(--rt-radius-md);
  font-size: 13px;
  color: var(--rt-text-3);
  text-align: center;
}

.file-rows {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.file-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  border: 1px solid var(--rt-border-soft);
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface);
}

.file-row__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: var(--rt-radius-sm);
  background: var(--rt-primary-soft);
  color: var(--rt-primary);
  flex-shrink: 0;
}

.file-row__info {
  flex: 1;
  min-width: 0;
}

.file-row__name {
  margin: 0;
  font-size: 13px;
  color: var(--rt-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.file-row__meta {
  margin: 2px 0 0;
  font-size: 11.5px;
  color: var(--rt-text-3);
}

.file-row__error {
  margin: 4px 0 0;
  font-size: 11.5px;
  line-height: 1.5;
  color: var(--rt-danger);
  word-break: break-all;
}

.item-status {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--rt-text-3);
  flex-shrink: 0;
}

.item-status.is-success {
  color: var(--rt-success);
}

.item-status.is-failed {
  color: var(--rt-danger);
}

.item-status.is-uploading {
  color: var(--rt-primary);
}

.rotating {
  animation: rt-rotate 1s linear infinite;
}

@keyframes rt-rotate {
  to {
    transform: rotate(360deg);
  }
}

/* 配置表单 */
.config-form {
  max-width: 640px;
}

.config-form__select {
  width: 100%;
}

.config-form__switch-desc {
  margin-left: 10px;
  font-size: 12px;
  color: var(--rt-text-3);
}

.ai-note {
  padding: 12px 14px;
  border: 1px dashed var(--rt-border);
  border-radius: var(--rt-radius-md);
  background: var(--rt-surface-muted);
}

.ai-note__title {
  margin: 0 0 4px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--rt-text-2);
}

.ai-note__text {
  margin: 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--rt-text-3);
}

/* 确认摘要 */
.summary {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.summary__label {
  margin: 0 0 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--rt-text-3);
  letter-spacing: 0.3px;
}

.summary__row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 7px 0;
  font-size: 13px;
  color: var(--rt-text-2);
}

.summary__row--column {
  flex-direction: column;
  gap: 6px;
}

.summary__value {
  color: var(--rt-text);
  text-align: right;
  word-break: break-all;
}

.summary__desc {
  margin: 0;
  padding: 10px 12px;
  width: 100%;
  border-radius: var(--rt-radius-sm);
  background: var(--rt-surface-muted);
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--rt-text);
  white-space: pre-wrap;
  word-break: break-word;
}

.summary__note {
  margin: 10px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--rt-text-3);
}

/* 结果 */
.result {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.result__head {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  border-radius: var(--rt-radius-md);
  background: var(--rt-success-soft);
}

.result__icon {
  font-size: 26px;
  color: var(--rt-success);
}

.result__title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--rt-text);
}

.result__id {
  margin: 4px 0 0;
  font-size: 12.5px;
  font-family: var(--rt-font-mono);
  color: var(--rt-text-2);
}

.result__warning {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  border: 1px solid var(--rt-warning-border);
  border-radius: var(--rt-radius-md);
  background: var(--rt-warning-soft);
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--rt-warning-text);
}

.result__warning p {
  margin: 0;
}

.result__hint {
  margin: 0;
  font-size: 12px;
  color: var(--rt-text-3);
}

/* 底部按钮 */
.pane__actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  padding-top: 6px;
}

.btn-icon-right {
  margin-left: 4px;
}

@media (max-width: 900px) {
  .wizard {
    max-width: none;
  }

  .pane__actions {
    flex-direction: column-reverse;
  }

  .pane__actions :deep(.el-button) {
    margin-left: 0;
    width: 100%;
  }
}
</style>
