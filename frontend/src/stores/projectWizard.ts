/**
 * 新建项目向导的跨页面状态。
 *
 * 为什么放在组件外：未配置模型时会引导用户去「AI 模型管理」，配置完再回来。
 * 如果状态跟着组件销毁，用户上传的 PRD 就没了，只能重传一遍。
 * 放到模块级后，同一次会话内来回跳转都能保住已选文件与填写内容。
 *
 * 注意：`preserveOnNextMount` 是「这次离开是有意为之」的标记，
 * 只有它被置位时下次进入才恢复旧状态，正常进入页面一律重置。
 */
import { reactive, ref } from 'vue'

export type WizardItemStatus = 'pending' | 'uploading' | 'success' | 'failed'

export interface WizardFileItem {
  uid: string
  file: File
  name: string
  size: number
  ext: string
  isImage: boolean
  status: WizardItemStatus
  progress: number
  analysisId?: string
  error?: string
}

export const wizardStep = ref(0)
export const wizardFiles = ref<WizardFileItem[]>([])
export const wizardCreatedId = ref('')
export const wizardForm = reactive({
  name: '',
  description: '',
  source: 'prd',
  includePrototype: false
})

/** 离开是为了去配置模型：下次进入恢复状态，且不弹「放弃创建」确认 */
export const preserveOnNextMount = ref(false)
export const skipLeaveGuard = ref(false)

export function resetWizardState() {
  wizardStep.value = 0
  wizardFiles.value = []
  wizardCreatedId.value = ''
  wizardForm.name = ''
  wizardForm.description = ''
  wizardForm.source = 'prd'
  wizardForm.includePrototype = false
}
