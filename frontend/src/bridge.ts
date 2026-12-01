import type { Bridge } from './types'

export async function connect(): Promise<Bridge> {
  if (window.pywebview?.api) return window.pywebview.api
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('请从 Python 桌面入口启动。浏览器预览不包含计算桥接。')), 12000)
    window.addEventListener('pywebviewready', () => {
      clearTimeout(timer)
      resolve(window.pywebview!.api)
    }, { once: true })
  })
}
