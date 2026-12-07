import { beforeEach, describe, expect, it } from 'vitest'
import {
  preserveOnNextMount,
  resetWizardState,
  skipLeaveGuard,
  wizardCreatedId,
  wizardFiles,
  wizardForm,
  wizardStep
} from '@/stores/projectWizard'

beforeEach(() => {
  resetWizardState()
  preserveOnNextMount.value = false
  skipLeaveGuard.value = false
})

describe('projectWizard store', () => {
  it('重置会清掉进度、文件与表单', () => {
    wizardStep.value = 2
    wizardCreatedId.value = 'proj-1'
    wizardForm.name = '冰球反推 prd'
    wizardForm.description = '说明'
    wizardForm.source = 'design'
    wizardForm.includePrototype = true
    wizardFiles.value = [
      {
        uid: 'u1',
        file: new File(['x'], 'a.md'),
        name: 'a.md',
        size: 1,
        ext: 'md',
        isImage: false,
        status: 'pending',
        progress: 0
      }
    ]

    resetWizardState()

    expect(wizardStep.value).toBe(0)
    expect(wizardCreatedId.value).toBe('')
    expect(wizardFiles.value).toEqual([])
    expect(wizardForm).toMatchObject({
      name: '',
      description: '',
      source: 'prd',
      includePrototype: false
    })
  })

  it('模块级状态可跨组件实例保留（去配置模型再回来不丢文件）', () => {
    const seed = () => {
      wizardFiles.value = [
        {
          uid: 'u2',
          file: new File(['y'], 'b.md'),
          name: 'b.md',
          size: 1,
          ext: 'md',
          isImage: false,
          status: 'pending',
          progress: 0
        }
      ]
    }
    // 模拟 onMounted 的处理：只有 preserveOnNextMount 为真时才不重置
    const mount = () => {
      if (!preserveOnNextMount.value) resetWizardState()
      preserveOnNextMount.value = false
    }

    seed()
    mount()
    expect(wizardFiles.value).toHaveLength(0)

    seed()
    preserveOnNextMount.value = true
    mount()
    expect(wizardFiles.value).toHaveLength(1)
  })
})
