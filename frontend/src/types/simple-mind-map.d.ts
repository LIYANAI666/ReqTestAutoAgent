/**
 * simple-mind-map 类型声明
 *
 * 该 npm 包 0.14.0-fix.3 的 package.json 声明了 types 入口，
 * 但发布产物中并不包含 types 目录，因此这里提供最小可用的本地声明，
 * 仅覆盖 PoC 与封装层实际使用的 API。
 */
declare module '*.css'

declare module 'simple-mind-map' {
  export interface MindMapRenderNode {
    data: Record<string, any>
    children?: MindMapRenderNode[]
    [key: string]: any
  }

  export interface MindMapOptions {
    el: HTMLElement
    data?: MindMapRenderNode | null
    layout?: string
    theme?: string
    readonly?: boolean
    [key: string]: any
  }

  export default class MindMap {
    static usePlugin(plugin: any): typeof MindMap
    constructor(opt: MindMapOptions)
    on(event: string, fn: (...args: any[]) => void): void
    off(event: string, fn?: (...args: any[]) => void): void
    emit(event: string, ...args: any[]): void
    execCommand(name: string, ...args: any[]): void
    getData(withConfig?: boolean): any
    setData(data: any): void
    setFullData(data: any): void
    resize(): void
    destroy(): void
  }
}

/** simple-mind-map 的插件从源码目录按需引入，需单独声明 */
declare module 'simple-mind-map/src/plugins/Drag.js' {
  const Drag: any
  export default Drag
}
