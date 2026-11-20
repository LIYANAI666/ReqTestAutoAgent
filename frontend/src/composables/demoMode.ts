/**
 * 演示模式说明弹窗
 * 后端尚未提供演示模式接口，这里只做明确的现状说明，不伪造任何演示数据。
 */
import { ElMessageBox } from 'element-plus'
import { t } from '@/i18n'

export function openDemoNotice() {
  const html = `
    <p style="margin:0 0 10px;line-height:1.7;color:#475569">${t('dashboard.demoDesc')}</p>
    <p style="margin:0;line-height:1.7;color:#b45309">${t('dashboard.demoPending')}</p>
  `
  return ElMessageBox.alert(html, t('dashboard.demoTitle'), {
    confirmButtonText: t('common.confirm'),
    dangerouslyUseHTMLString: true,
    customClass: 'rt-demo-notice'
  }).catch(() => undefined)
}
