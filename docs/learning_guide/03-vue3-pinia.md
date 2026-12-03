# 03 - Vue 3 + Pinia 前端：从零到一

---

## 一、这是什么？

### Vue 3
一个前端框架，核心是做**响应式 UI**。数据变了，页面自动更新，不用手动操作 DOM。

```vue
<template>
  <div>{{ count }}</div>          <!-- 页面显示: 0 -->
  <button @click="count++">+1</button>  <!-- 点击后自动变成 1 -->
</template>

<script setup>
import { ref } from 'vue'
const count = ref(0)  // ref 让数据变成响应式
</script>
```

### Pinia
Vue 3 官方的**状态管理库**。简单说：**多个组件共享的数据，存在 Pinia 里，不用传来传去**。

### Element Plus
一套 **UI 组件库**（按钮、表格、弹窗、表单等），让页面看起来专业。

### Vite
**构建工具**——把 Vue 代码打包成浏览器能运行的 HTML/JS/CSS，开发时提供热更新（改了代码，浏览器自动刷新）。

---

## 二、为什么选 Vue 3 而不是 React？

| 对比 | Vue 3 | React |
|------|-------|-------|
| 学习曲线 | 低（模板语法接近 HTML） | 中（JSX，需要理解闭包） |
| 响应式 | 自动追踪（ref/reactive） | 手动声明依赖（useEffect） |
| 状态管理 | Pinia（官方推荐） | Redux/Zustand（社区方案） |
| 组件库 | Element Plus（中文友好） | Ant Design |
| 适合场景 | 中小型项目、快速开发 | 大型项目、生态丰富 |

**选 Vue 3 的原因**：学习成本低，中文文档好，Element Plus 组件丰富，适合独立开发。

---

## 三、项目里怎么用的？

### 3.1 组件结构

```
frontend/src/
├── views/           # 页面组件
│   ├── Login.vue    # 登录页
│   ├── Home.vue     # 首页
│   └── TestCaseLibrary.vue  # 测试用例库
├── components/      # 可复用组件
│   ├── Layout.vue   # 页面布局（侧边栏+顶栏+内容区）
│   └── TestCaseForm.vue  # 测试用例表单
├── stores/          # Pinia 状态管理
│   ├── user.ts      # 用户状态
│   └── testcaseCache.ts  # 测试用例缓存
├── api/             # API 请求封装
│   └── auth.ts      # 登录相关 API
└── router/          # 路由配置
    └── index.ts     # 页面路由 + 导航守卫
```

### 3.2 Pinia 状态管理 [user.ts](file:///e:/ReqTestAutoAgent/frontend/src/stores/user.ts)

```typescript
export const useUserStore = defineStore('user', () => {
  const user = ref<User | null>(null)
  const token = ref<string>('')

  // 初始化：从 localStorage 恢复登录状态
  function initFromStorage() {
    const savedUser = localStorage.getItem('user')
    const savedToken = localStorage.getItem('token')
    if (savedUser && savedToken) {
      user.value = JSON.parse(savedUser)
      token.value = savedToken
    }
  }

  // 登录：调 API → 存 Pinia → 存 localStorage
  async function login(username: string, password: string) {
    const res = await authApi.login({ username, password })
    user.value = res.data.user
    token.value = res.data.token
    localStorage.setItem('user', JSON.stringify(res.data.user))
    localStorage.setItem('token', res.data.token)
  }

  // 登出：清空一切
  function logout() {
    user.value = null
    token.value = ''
    localStorage.removeItem('user')
    localStorage.removeItem('token')
  }

  return { user, token, initFromStorage, login, logout }
})
```

**面试话术**："Pinia 管运行时状态，localStorage 管持久化。登录时两边都存，刷新页面后从 localStorage 恢复。这样即使用户关闭浏览器再打开，只要 Token 不过期，就不需要重新登录。"

### 3.3 测试用例缓存 [testcaseCache.ts](file:///e:/ReqTestAutoAgent/frontend/src/stores/testcaseCache.ts)

```typescript
export const useTestcaseCache = defineStore('testcaseCache', () => {
  const cache = ref<Record<string, TestCase[]>>({})

  // 按用户隔离缓存 key
  function getCacheKey(userId: string, projectId: string): string {
    return `testcase_${userId}_${projectId}`
  }

  // 从 localStorage 加载
  function loadFromStorage(userId: string) {
    const saved = localStorage.getItem(`testcase_cache_${userId}`)
    if (saved) {
      cache.value = JSON.parse(saved)
    }
  }

  // 保存到 localStorage
  function saveToStorage(userId: string) {
    localStorage.setItem(`testcase_cache_${userId}`, JSON.stringify(cache.value))
  }

  // 切换用户时重新加载
  function reloadForCurrentUser(userId: string) {
    loadFromStorage(userId)
  }
})
```

**面试话术**："缓存按 `testcase_cache_${userId}` 做 key 隔离，每个用户有独立的缓存空间。切换用户时自动重新加载，防止看到别人的数据。这是多租户隔离在前端缓存层的体现。"

### 3.4 路由守卫 [router/index.ts](file:///e:/ReqTestAutoAgent/frontend/src/router/index.ts)

```typescript
router.beforeEach((to, from, next) => {
  const userStore = useUserStore()
  // 未登录 → 跳转登录页
  if (to.meta.requiresAuth && !userStore.token) {
    next('/login')
  } else {
    next()
  }
})
```

**面试话术**："路由守卫在每次页面跳转前检查登录状态，未登录自动跳转到登录页。这比在每个页面组件里写 `if (!token) redirect` 更干净。"

---

## 四、面试官会怎么问？

### Q1: "ref 和 reactive 有什么区别？"

**答**：
- `ref`：包装基本类型（string/number/boolean），用 `.value` 访问。模板里自动解包。
- `reactive`：包装对象，直接访问属性。但不能替换整个对象。

```typescript
const count = ref(0)         // count.value = 1
const user = reactive({name: 'admin'})  // user.name = 'admin'
```

我项目里主要用 `ref`，因为 Pinia 的 setup store 语法推荐用 `ref`。

### Q2: "Pinia 和 Vuex 有什么区别？"

**答**：Pinia 是 Vuex 的继任者，更简洁：
- 不需要 mutations（Vuex 有 state → mutations → actions 三层）
- 完整的 TypeScript 支持
- 没有模块嵌套（每个 store 独立）
- 支持 Composition API 风格的 setup store

### Q3: "localStorage 存 Token 安全吗？"

**答**：**不安全**——localStorage 可以被 XSS 攻击读取。更安全的做法是 httpOnly Cookie。但本项目是内部工具，Token 有效期 24 小时，且后端验证了 Token 归属（user_id 校验），风险可控。

如果面试官追问，可以说："我了解 httpOnly Cookie 更安全，但需要后端配合设置，后续可以改进。"

### Q4: "你是怎么做前端缓存的？"

**答**：分两层——
1. **Pinia 运行时缓存**：用户操作期间，数据存在内存中，不重复请求 API
2. **localStorage 持久化缓存**：按 `testcase_cache_${userId}` 隔离存储，刷新页面后恢复，切换用户时自动重新加载

### Q5: "Vite 和 Webpack 有什么区别？"

**答**：Vite 开发时用原生 ES Module，不需要打包，启动快（秒级 vs 分钟级）。生产构建用 Rollup。Webpack 需要先打包再启动，大项目很慢。我选 Vite 就是因为开发体验好。

---

## 五、自查清单

- [ ] Vue 3 的响应式原理是什么？（Proxy 代理）

  Vue3 使用 Proxy 代理对象拦截数据读取、修改操作，配合Reflect完成反射；自动收集模板中的依赖，数据修改后精准触发视图更新。Vue2 是 Object.defineProperty，只能监听对象属性，无法监听新增属性、数组下标，Proxy解决了这些缺陷。

- [ ] ref 和 reactive 的区别？

  用于基础类型（数字、字符串、布尔），底层依然包装成Proxy对象，访问需要  .value ；模板中会自动解包，不用写.value

  reactive：用于引用类型（对象、数组），直接访问属性，不需要 .value ；不能直接整体替换对象，会丢失响应式
  项目中Pinia setup语法，我优先使用ref定义状态。

- [ ] Pinia 的三个核心概念？（state, getters, actions）

  1. state：全局共享状态（内存数据，类似Vuex的state）

  2. getters：状态计算属性，缓存派生数据，类似computed

  3. actions：修改state的方法，支持同步、异步请求，替代Vuex mutations+actions

- [ ] 你的项目里 Pinia 和 localStorage 怎么分工的？

  1. Pinia：运行时内存存储，组件实时共享数据，页面交互快速读取，负责全局状态管理

  2. localStorage：本地持久化存储，浏览器关闭、页面刷新后数据不会丢失
    分工：登录成功后，数据同时存入Pinia（内存使用）和localStorage（持久化）；页面初始化时读取localStorage恢复Pinia状态；缓存数据按用户ID隔离存储，保证多租户数据隔离。

- [ ] 路由守卫是做什么的？你项目里怎么用的？

  路由守卫是路由跳转的钩子函数，可以拦截路由跳转、做权限校验、页面鉴权。
  项目使用  router.beforeEach  全局前置守卫：读取Pinia中的token，判断路由是否需要登录权限，无token自动跳转登录页，统一全局鉴权逻辑

- [ ] 组件之间怎么通信？（props/emit, Pinia, provide/inject）

  1. 父子组件：父传子 props；子传父 emit 自定义事件

  2. 跨多层/无关联组件：Pinia全局状态（项目主要使用方案）

  3. 深层嵌套祖孙组件：provide / inject
    补充：还可以使用mitt事件总线（简单场景）

- [ ] Vite 的热更新原理是什么？

HMR（热模块替换）热模块更新，开发环境基于原生ES Module（js官方标准模块系统），文件改动后Vite只编译变更文件，向客户端推送更新模块，局部刷新页面模块，不整页重载，保留页面状态，开发速度远快于Webpack。

基础追问

Q1：Pinia 和 Vuex 的区别？

答：

1. Vuex 分为 state、mutations、actions、getters，修改数据必须走mutations，代码冗余；Pinia移除mutations，actions可直接修改state

2. Pinia原生完整支持TypeScript，类型推导友好；Vuex TS支持较差

3. Pinia每个store独立，无需嵌套modules，结构扁平清晰

4. 组合式setup语法天然适配Pinia，写法更简洁

Q2：localStorage存储Token安全吗？有什么风险，怎么优化？

答：不安全。localStorage存储的数据会暴露在全局，容易遭受XSS跨站脚本攻击，攻击者窃取token登录账号。
优化方案：后端设置 HttpOnly + Secure Cookie 存放token，JS无法读取cookie，抵御XSS；
本项目为内部测试工具，有效期24h，后端会校验token绑定的user_id，降低风险，后续迭代可以改造为Cookie方案。

Q3：Vite 和 Webpack 区别？

答：

1. Webpack：打包器，启动前打包全部代码，大项目启动慢；

2. Vite：开发环境利用浏览器原生ES Module按需加载，不用预打包，冷启动极快；生产环境调用Rollup打包；
  缺点：部分老插件对Vite适配较差。

Q4：什么是setup语法糖  <script setup> ，优势是什么？

答： <script setup>  是Vue3编译期语法糖。
优势：代码更简洁；组件内变量、函数自动暴露给模板；自动导入组件；更好的TS类型支持，是官方推荐写法。

进阶深挖追问（测开/全栈面试加分）

Q5：前端缓存为什么要按userId隔离？不隔离会出现什么问题？

答：项目是多用户系统，如果缓存不区分用户，A用户登录后留下的测试用例缓存，B用户登录会读取到别人的数据，造成数据越权泄露。所以缓存key拼接userId，切换用户重新加载对应缓存，实现前端数据隔离。

Q6：路由守卫鉴权，只在前端做够吗？

答：不够！前端路由守卫只是用户体验层面拦截。攻击者可以直接调用后端接口绕过前端页面。核心权限校验必须放在后端，后端每次接收请求校验token合法性、用户权限。前后端双重校验。

Q7：Proxy 和 Object.defineProperty 区别？

答：

1. Object.defineProperty：只能监听对象已有属性，新增属性、数组修改无法监听，需要额外重写数组方法；

2. Proxy：代理整个对象，可以监听新增、删除属性、数组操作，支持更多捕获器；Vue3采用Proxy实现响应式。

Q8：Pinia中actions异步怎么处理？getters能不能写异步？

答：actions支持async/await，可以封装后端接口请求；
getters不允许写异步代码，getters是同步计算属性，如果需要异步数据，放在actions请求，存入state。

Q9：localStorage、sessionStorage、Cookie三者区别？

答：

1. localStorage：永久本地存储，手动清除才失效，同源共享；

2. sessionStorage：会话存储，关闭标签页自动清空，不同标签不共享；

3. Cookie：会随HTTP请求自动传给后端，可设置HttpOnly、过期时间，存储容量更小。

Q10：Element Plus为什么适合你的后台管理项目？

答：内置表格、表单、弹窗、分页、布局组件，适配中后台系统；中文文档完善；适配Vue3，自带表单校验功能，快速搭建测试用例管理平台，不用重复封装基础组件。

Q11：前端跨域是什么？你项目前后端分离怎么解决跨域？

答：浏览器同源策略限制前端访问不同域名后端接口，产生跨域。
开发阶段：Vite配置proxy代理转发请求；
生产阶段：后端配置CORS跨域资源共享中间件（就是项目FastAPI的CORSMiddleware）。

Q12：如果测试用例缓存数据量大，存在localStorage有什么问题？怎么优化？

答：localStorage容量上限约5MB（兆字节），大数据会存储失败；并且全部是字符串序列化，读写性能一般。
优化：分页缓存、淘汰过期缓存；大数据改用indexedDB持久化；高频数据放Pinia内存，不持久化。