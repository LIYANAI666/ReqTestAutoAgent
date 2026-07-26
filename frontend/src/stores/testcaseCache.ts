import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import { projectApi, type ProjectInfo } from '@/api/project'

function getUserId(): string {
  try {
    const raw = localStorage.getItem('user')
    if (raw) {
      const user = JSON.parse(raw)
      return user.user_id || 'anonymous'
    }
  } catch {}
  return 'anonymous'
}

function getStorageKey(): string {
  return `testcase_cache_${getUserId()}`
}

function getProjectsKey(): string {
  return `testcase_projects_${getUserId()}`
}

function getCurrentProjectKey(): string {
  return `testcase_current_project_${getUserId()}`
}

function loadFromStorage<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key)
    return raw ? JSON.parse(raw) : fallback
  } catch { return fallback }
}

function saveToStorage(key: string, data: any) {
  localStorage.setItem(key, JSON.stringify(data))
}

interface TestCaseCache {
  [projectId: string]: {
    [testType: string]: any[]
  }
}

/** 清除所有用户的所有测试用例相关缓存 */
export function clearAllUserCaches() {
  const keysToRemove: string[] = []
  for (let i = 0; i < localStorage.length; i++) {
    const key = localStorage.key(i)
    if (key && (key.startsWith('testcase_cache_') || key.startsWith('testcase_projects_') || key.startsWith('testcase_current_project_') || key.startsWith('testcase_selection_'))) {
      keysToRemove.push(key)
    }
  }
  keysToRemove.forEach(k => localStorage.removeItem(k))
}

export const useTestCaseCacheStore = defineStore('testcaseCache', () => {
  const cache = ref<TestCaseCache>(loadFromStorage(getStorageKey(), {}))

  watch(cache, (val) => saveToStorage(getStorageKey(), val), { deep: true })

  // ---- 项目管理 ----
  function getProjects(): string[] {
    return Object.keys(cache.value)
  }

  function ensureProject(projectId: string) {
    if (!cache.value[projectId]) {
      cache.value[projectId] = {}
    }
  }

  // ---- 按项目+分类读写 ----
  function getCases(projectId: string, testType: string): any[] {
    return cache.value[projectId]?.[testType] || []
  }

  function setCases(projectId: string, testType: string, cases: any[]) {
    ensureProject(projectId)
    cache.value[projectId][testType] = cases
  }

  function appendCases(projectId: string, testType: string, newCases: any[]) {
    ensureProject(projectId)
    const existing = cache.value[projectId][testType] || []
    const existingIds = new Set(existing.map((c: any) => c.test_id))
    const unique = newCases.filter((c: any) => !existingIds.has(c.test_id))
    cache.value[projectId][testType] = [...existing, ...unique]
  }

  function clearCases(projectId: string, testType: string) {
    if (cache.value[projectId]) {
      delete cache.value[projectId][testType]
    }
  }

  function clearAll() {
    cache.value = {}
  }

  /** 切换用户后重新加载当前用户的缓存 */
  function reloadForCurrentUser() {
    cache.value = loadFromStorage(getStorageKey(), {})
  }

  function updateCase(projectId: string, testType: string, updated: any) {
    ensureProject(projectId)
    const list = cache.value[projectId][testType] || []
    const idx = list.findIndex((c: any) => c.test_id === updated.test_id)
    if (idx !== -1) {
      list[idx] = { ...list[idx], ...updated }
    }
  }

  /** 导入用例到指定项目+分类 */
  function importCases(projectId: string, testType: string, cases: any[]) {
    ensureProject(projectId)
    const existing = cache.value[projectId][testType] || []
    const existingIds = new Set(existing.map((c: any) => c.test_id))
    const unique = cases.filter((c: any) => !existingIds.has(c.test_id))
    cache.value[projectId][testType] = [...existing, ...unique]
  }

  return {
    cache, getProjects, getCases, setCases, appendCases,
    clearCases, clearAll, reloadForCurrentUser, updateCase, importCases
  }
})

export const useProjectStore = defineStore('projects', () => {
  const projects = ref<string[]>(loadFromStorage(getProjectsKey(), []))
  const projectList = ref<ProjectInfo[]>([])  // 完整的项目信息列表（从后端获取）
  const currentProject = ref(loadFromStorage(getCurrentProjectKey(), ''))
  const isLoading = ref(false)

  watch(projects, (val) => saveToStorage(getProjectsKey(), val))
  watch(currentProject, (val) => saveToStorage(getCurrentProjectKey(), val))

  /** 从后端获取项目列表 */
  async function fetchProjects(): Promise<ProjectInfo[]> {
    isLoading.value = true
    try {
      const res = await projectApi.getList()
      projectList.value = res.items || []
      // 同步项目名称到本地存储
      const names = projectList.value.map(p => p.name)
      projects.value = names
      return projectList.value
    } catch {
      // 后端不可用时使用本地缓存
      return []
    } finally {
      isLoading.value = false
    }
  }

  /** 通过后端API创建项目 */
  async function createProject(name: string, description?: string): Promise<ProjectInfo | null> {
    try {
      const project = await projectApi.create({ name, description })
      if (project) {
        projectList.value.push(project)
        if (!projects.value.includes(name)) {
          projects.value.push(name)
        }
        return project
      }
    } catch {
      // 后端不可用时仅本地创建
    }
    // 本地fallback
    if (!projects.value.includes(name)) {
      projects.value.push(name)
    }
    return null
  }

  function addProject(name: string) {
    if (!projects.value.includes(name)) {
      projects.value.push(name)
    }
  }

  function setCurrent(name: string) {
    currentProject.value = name
  }

  /** 根据项目名称获取项目ID */
  function getProjectIdByName(name: string): string {
    const found = projectList.value.find(p => p.name === name)
    return found?.project_id || name
  }

  function clearAll() {
    projects.value = []
    projectList.value = []
    currentProject.value = ''
  }

  function reloadForCurrentUser() {
    projects.value = loadFromStorage(getProjectsKey(), [])
    currentProject.value = loadFromStorage(getCurrentProjectKey(), '')
    projectList.value = []
  }

  return { projects, projectList, currentProject, isLoading, fetchProjects, createProject, addProject, setCurrent, getProjectIdByName, clearAll, reloadForCurrentUser }
})