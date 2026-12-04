import React from 'react'
import { Button, Drawer } from 'antd'
import FullscreenExitOutlined from '@ant-design/icons/FullscreenExitOutlined';
import FullscreenOutlined from '@ant-design/icons/FullscreenOutlined';
import { TaskLogViewer, TaskLogTransport } from '../TaskLogViewer'
import { FillSpace } from '../FillSpace'
import { UrlUtils } from '../../utils'

export interface TaskLogDrawerProps {
    open: boolean
    logId?: string | null
    logKey?: string
    url?: string
    title?: string
    running?: boolean
    width?: number | string
    transport?: TaskLogTransport
    wsUrl?: string
    onClose?: () => void
    onEnd?: () => void
}

export default class TaskLogDrawer extends React.Component<TaskLogDrawerProps, { fullScreen: boolean }> {
    state = { fullScreen: false }

    private getDownloadUrl(): string | null {
        const { url, logKey, logId } = this.props
        if (url) return url
        const key = logKey || (logId ? 'task/' + logId : undefined)
        if (!key) return null
        return UrlUtils.contextPath('/admin/sys/log/raw/' + key)
    }

    private handleDownload = () => {
        const downloadUrl = this.getDownloadUrl()
        if (!downloadUrl) return
        const { logKey, logId } = this.props
        const key = logKey || (logId ? 'task/' + logId : 'log')
        const fileName = key.replace(/[\\/:*?"<>|]/g, '-') + '.log'
        const link = document.createElement('a')
        link.href = downloadUrl
        link.download = fileName
        link.style.display = 'none'
        document.body.appendChild(link)
        link.click()
        link.remove()
    }

    private toggleFullScreen = () => {
        this.setState(s => ({ fullScreen: !s.fullScreen }))
    }

    private handleClose = () => {
        this.setState({ fullScreen: false })
        this.props.onClose?.()
    }

    render() {
        const { open, logId, logKey, url, title, onEnd, width, running, transport, wsUrl } = this.props
        const { fullScreen } = this.state
        const hasTarget = !!(logId || logKey || url)
        const canDownload = !!this.getDownloadUrl()
        const drawerSize = fullScreen ? '100vw' : (width || 860)
        return <Drawer title={title || '任务日志'} size={drawerSize} open={open}
                       onClose={this.handleClose}
                       extra={
                           <div style={{display: 'flex', gap: 8, alignItems: 'center'}}>
                               <Button
                                   size="small"
                                   type="text"
                                   onClick={this.toggleFullScreen}
                                   title={fullScreen ? '退出全屏' : '全屏'}
                                   icon={fullScreen ? <FullscreenExitOutlined /> : <FullscreenOutlined />}
                               />
                               {canDownload && (
                                   <Button size="small" type="text" onClick={this.handleDownload}>下载日志</Button>
                               )}
                               <Button size="small" type="text" onClick={this.handleClose}>关闭</Button>
                           </div>
                       }
                       styles={{ body: { padding: 12 } }}>
            {open && hasTarget
                ? <FillSpace>
                    {({ height }) => (
                        <TaskLogViewer key={(logKey || logId || url || '') + '-' + (transport || 'http')}
                                       logId={logId || undefined}
                                       logKey={logKey}
                                       url={url}
                                       running={!!running}
                                       transport={transport || 'http'}
                                       wsUrl={wsUrl}
                                       onEnd={onEnd}
                                       height={height}/>
                    )}
                </FillSpace>
                : null}
        </Drawer>
    }
}
