import React from 'react'
import {App, Button, Card, Col, Descriptions, Empty, Row, Space, Spin, Tabs, Tag, Tooltip} from 'antd'
import CaretRightOutlined from '@ant-design/icons/CaretRightOutlined';
import {CronUtils, HttpClient, Page, PageUtils, PermUtils, ProTable, TaskLogDrawer} from '../../../framework'

const JOB_STATUS_META = {
    RUNNING: {label: '运行中', color: 'processing'},
    SUCCESS: {label: '成功', color: 'success'},
    PARTIAL: {label: '部分成功', color: 'warning'},
    SKIPPED: {label: '跳过', color: 'default'},
    FAILED: {label: '失败', color: 'error'},
    EXCEPTION: {label: '异常', color: 'volcano'},
    CANCELLED: {label: '已取消', color: 'default'},
}

function renderJobStatus(status) {
    const meta = JOB_STATUS_META[status]
    if (!meta) {
        return '-'
    }
    return <Tag color={meta.color}>{meta.label}</Tag>
}

/** 失败口径：部分成功 + 失败 + 异常 + 已取消 */
function failureTotal(stat) {
    if (!stat) {
        return 0
    }
    return (stat.partialCount || 0) + (stat.failCount || 0) + (stat.exceptionCount || 0) + (stat.cancelledCount || 0)
}

function formatBytes(bytes) {
    if (!bytes || bytes <= 0) {
        return '0 B'
    }
    const units = ['B', 'KB', 'MB', 'GB', 'TB']
    const k = 1024
    const index = Math.min(Math.floor(Math.log(bytes) / Math.log(k)), units.length - 1)
    return `${(bytes / Math.pow(k, index)).toFixed(index > 0 ? 1 : 0)} ${units[index]}`
}

export const pageMeta = {
    title: '任务详情',
}

export default function JobDetailPage({params}) {
    const {message} = App.useApp();
    const jobId = params?.id;
    const [job, setJob] = React.useState(null);
    const [loading, setLoading] = React.useState(true);
    const [jobLogSize, setJobLogSize] = React.useState(null);
    const [execStat, setExecStat] = React.useState(null);
    const [activeTab, setActiveTab] = React.useState('records');
    const [logDrawerOpen, setLogDrawerOpen] = React.useState(false);
    const [logDrawerId, setLogDrawerId] = React.useState(null);
    const [logDrawerTitle, setLogDrawerTitle] = React.useState('');
    const [triggering, setTriggering] = React.useState(false);
    const recordsTableRef = React.useRef(null);

    const loadJobMeta = React.useCallback(() => {
        if (!jobId) return
        Promise.all([
            HttpClient.get(`job/${jobId}`, null, {autoShowErrorMessage: false}),
            HttpClient.get(`job/${jobId}/log-size`, null, {autoShowErrorMessage: false}),
            HttpClient.get(`job/${jobId}/stat`, null, {autoShowErrorMessage: false}),
        ]).then(([jobRs, logSizeRs, statRs]) => {
            setJob(jobRs.data);
            setJobLogSize(logSizeRs.data);
            setExecStat(statRs.data);
        }).catch(e => console.error('[JobDetail] 刷新任务信息失败:', e))
    }, [jobId]);

    const loadAll = React.useCallback(() => {
        if (!jobId) {
            setLoading(false)
            return
        }
        setLoading(true)
        Promise.all([
            HttpClient.get(`job/${jobId}`, null, {autoShowErrorMessage: false}),
            HttpClient.get(`job/${jobId}/log-size`, null, {autoShowErrorMessage: false}),
            HttpClient.get(`job/${jobId}/stat`, null, {autoShowErrorMessage: false}),
        ]).then(([jobRs, logSizeRs, statRs]) => {
            setJob(jobRs.data);
            setJobLogSize(logSizeRs.data);
            setExecStat(statRs.data);
            setLoading(false);
        }).catch(e => {
            console.error('[JobDetail] 加载任务失败:', e)
            setLoading(false)
        })
    }, [jobId]);

    React.useEffect(() => {
        loadAll()
    }, [loadAll]);

    /** 刷新记录 Tab 表格（未挂载时跳过，如用户停留在统计/配置 Tab） */
    const reloadRecords = () => {
        recordsTableRef?.current?.reload()
    }

    const openLogDrawer = (record) => {
        const id = record && record.id
        if (!id) return
        setLogDrawerOpen(true)
        setLogDrawerId(id)
        setLogDrawerTitle(record.beginTime ? `任务日志 - ${record.beginTime}` : '任务日志')
    }

    const closeLogDrawer = () => {
        setLogDrawerOpen(false)
        setLogDrawerId(null)
        setLogDrawerTitle('')
    }

    const handleTrigger = () => {
        if (!jobId) return
        setTriggering(true)
        HttpClient.post('job/trigger-job', {id: jobId}).then((rs) => {
            message.success(rs?.message || '已触发执行')
            // Quartz 触发是异步的，执行记录不会立刻落库：延时刷新记录表和统计
            setTimeout(() => {
                reloadRecords()
                loadJobMeta()
            }, 800)
            setTimeout(() => {
                reloadRecords()
                loadJobMeta()
            }, 2000)
        }).catch(e => {
            console.error('[JobDetail] 触发任务失败:', e)
        }).finally(() => {
            setTriggering(false)
        })
    }

    const renderRecordsTab = () => {
        if (!jobId) return null
        const columns = [
            {title: '开始时间', dataIndex: 'beginTime', width: 170, render: v => v || '-'},
            {title: '结束时间', dataIndex: 'endTime', width: 170, render: (v, record) => {
                if (v) {
                    return v
                }
                return record.status === 'RUNNING' ? '运行中…' : '-'
            }},
            {title: '状态', dataIndex: 'status', width: 110, render: v => renderJobStatus(v)},
            {title: '返回结果', dataIndex: 'result', render: v => (v == null || v === '') ? '-' : <span style={{wordBreak: 'break-all'}}>{v}</span>},
            {
                title: '操作', dataIndex: 'option', width: 80, fixed: 'right',
                render: (_, record) => <Space size={4}>
                    <Button size="small" onClick={() => openLogDrawer(record)}>日志</Button>
                </Space>,
            },
        ]
        return <ProTable
            actionRef={recordsTableRef}
            rowKey="id"
            scrollX={800}
            columns={columns}
            request={(requestParams) => {
                requestParams.jobId = jobId
                return HttpClient.get('job/execute-record', requestParams)
            }}
        />
    }

    const renderConfigTab = () => {
        if (!job) return null
        const cronDesc = job.cron ? CronUtils.describe(job.cron) : null
        let jobDataNode = '-'
        const {jobData} = job
        if (jobData && typeof jobData === 'object' && Object.keys(jobData).length > 0) {
            jobDataNode = <pre style={{
                margin: 0,
                padding: 12,
                background: 'var(--oa-color-fill-quaternary, #fafafa)',
                borderRadius: 6,
                maxHeight: 320,
                overflow: 'auto',
                fontSize: 12,
                lineHeight: 1.6,
                fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace',
                whiteSpace: 'pre-wrap',
                wordBreak: 'break-all',
            }}>{JSON.stringify(jobData, null, 2)}</pre>
        } else if (jobData && typeof jobData === 'string' && jobData.trim()) {
            jobDataNode = <pre style={{
                margin: 0, padding: 12, background: 'var(--oa-color-fill-quaternary, #fafafa)', borderRadius: 6,
                maxHeight: 320, overflow: 'auto', fontSize: 12, lineHeight: 1.6, whiteSpace: 'pre-wrap', wordBreak: 'break-all',
            }}>{jobData}</pre>
        }

        return <Descriptions bordered size="small" column={1} styles={{label: {width: 160}}}>
            <Descriptions.Item label="任务名称">{job.name || '-'}</Descriptions.Item>
            <Descriptions.Item label="执行类">
                <span style={{wordBreak: 'break-all', fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'}}>
                    {job.jobClass || job.jobClassName || '-'}
                </span>
            </Descriptions.Item>
            <Descriptions.Item label="cron 表达式">
                <div>
                    <span style={{fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'}}>{job.cron || '-'}</span>
                    {cronDesc ? <div style={{marginTop: 4, color: 'var(--oa-color-text-secondary, rgba(0, 0, 0, 0.65))'}}>解析：{cronDesc}</div> : null}
                </div>
            </Descriptions.Item>
            <Descriptions.Item label="启用">
                {job.enabled ? <Tag color="green">启用</Tag> : <Tag color="red">停用</Tag>}
            </Descriptions.Item>
            <Descriptions.Item label="任务参数（jobData）">{jobDataNode}</Descriptions.Item>
        </Descriptions>
    }

    const renderStatTab = () => {
        if (!execStat) {
            return <Empty description="暂无统计数据" style={{padding: '32px 0'}}/>
        }
        const runTimeText = (ms) => {
            if (ms == null) return '-'
            if (ms < 1000) return `${ms} ms`
            return `${(ms / 1000).toFixed(ms >= 10000 ? 0 : 2)} s`
        }
        return <Descriptions bordered size="small" column={2} styles={{label: {width: 160}}}>
            <Descriptions.Item label="执行记录条数">{execStat.recordCount ?? 0}</Descriptions.Item>
            <Descriptions.Item label="运行中">{execStat.runningCount ?? 0}</Descriptions.Item>
            <Descriptions.Item label="成功">{execStat.successCount ?? 0}</Descriptions.Item>
            <Descriptions.Item label="部分成功">
                {(execStat.partialCount ?? 0) > 0
                    ? <span style={{color: 'var(--oa-color-warning, #faad14)'}}>{execStat.partialCount}</span>
                    : (execStat.partialCount ?? 0)}
            </Descriptions.Item>
            <Descriptions.Item label="跳过">{execStat.skipCount ?? 0}</Descriptions.Item>
            <Descriptions.Item label="失败">
                {(execStat.failCount ?? 0) > 0
                    ? <span style={{color: 'var(--oa-color-error, #ff4d4f)'}}>{execStat.failCount}</span>
                    : (execStat.failCount ?? 0)}
            </Descriptions.Item>
            <Descriptions.Item label="异常">
                {(execStat.exceptionCount ?? 0) > 0
                    ? <span style={{color: 'var(--oa-color-error, #ff4d4f)'}}>{execStat.exceptionCount}</span>
                    : (execStat.exceptionCount ?? 0)}
            </Descriptions.Item>
            <Descriptions.Item label="已取消">{execStat.cancelledCount ?? 0}</Descriptions.Item>
            <Descriptions.Item label="最近执行开始">{execStat.lastBeginTime || '-'}</Descriptions.Item>
            <Descriptions.Item label="最近执行结束">
                {execStat.lastEndTime || (execStat.lastStatus === 'RUNNING' ? '运行中…' : '-')}
            </Descriptions.Item>
            <Descriptions.Item label="最近执行状态">{renderJobStatus(execStat.lastStatus)}</Descriptions.Item>
            <Descriptions.Item label="最近执行耗时">{runTimeText(execStat.lastRunTime)}</Descriptions.Item>
            <Descriptions.Item label="最近返回结果" span={2}>
                {execStat.lastResult ? <span style={{wordBreak: 'break-all'}}>{execStat.lastResult}</span> : '-'}
            </Descriptions.Item>
        </Descriptions>
    }

    if (loading) {
        return <Page><div style={{textAlign: 'center', padding: '48px 0'}}><Spin/></div></Page>
    }
    if (!job) {
        return <Page>
            <Empty description="任务不存在或已被删除">
                <Button onClick={() => PageUtils.open('/system/job')}>返回列表</Button>
            </Empty>
        </Page>
    }

    const canTrigger = PermUtils.hasPermission('job:trigger')

    return <Page>
        <Card style={{marginBottom: 12}}>
            <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 16, flexWrap: 'wrap', marginBottom: 16}}>
                <div>
                    <div style={{fontSize: 18, fontWeight: 600, marginBottom: 8}}>{job.name || '-'}</div>
                    <Space size={8} wrap>
                        {job.enabled ? <Tag color="green">启用</Tag> : <Tag color="red">停用</Tag>}
                    </Space>
                </div>
                <div>
                    {canTrigger && (
                        <Button type="primary" icon={<CaretRightOutlined/>}
                                loading={triggering} onClick={handleTrigger}>
                            执行一次
                        </Button>
                    )}
                </div>
            </div>
            <Row gutter={[24, 12]}>
                <Col xs={24} md={14}>
                    <Descriptions size="small" column={1} colon>
                        <Descriptions.Item label="执行类">
                            {(() => {
                                const fullName = job.jobClass || job.jobClassName || '';
                                if (!fullName) {
                                    return '-';
                                }
                                const simpleName = job.jobClass ? job.jobClass.substring(job.jobClass.lastIndexOf('.') + 1) : (job.jobClassName || fullName);
                                return <Tooltip title={fullName}>
                                    <span style={{fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'}}>
                                        {simpleName}
                                    </span>
                                </Tooltip>;
                            })()}
                        </Descriptions.Item>
                        <Descriptions.Item label="cron 表达式">
                            <span style={{fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'}}>{job.cron || '-'}</span>
                        </Descriptions.Item>
                    </Descriptions>
                </Col>
                <Col xs={24} md={10}>
                    <Descriptions size="small" column={2} colon>
                        <Descriptions.Item label="累计执行">
                            {execStat ? `${execStat.recordCount ?? 0} 次` : '-'}
                        </Descriptions.Item>
                        <Descriptions.Item label="累计失败">
                            {execStat
                                ? failureTotal(execStat) > 0
                                    ? <span style={{color: 'var(--oa-color-error, #ff4d4f)'}}>{failureTotal(execStat)} 次</span>
                                    : '0 次'
                                : '-'}
                        </Descriptions.Item>
                        <Descriptions.Item label="日志占用" span={2}>
                            {jobLogSize ? <span>{formatBytes(jobLogSize.bytes)}（{jobLogSize.files} 个文件）</span> : '-'}
                        </Descriptions.Item>
                    </Descriptions>
                </Col>
            </Row>
        </Card>

        <Card>
            <Tabs
                activeKey={activeTab}
                onChange={setActiveTab}
                items={[
                    {key: 'records', label: '执行记录', children: renderRecordsTab()},
                    {key: 'stat', label: '执行统计', children: renderStatTab()},
                    {key: 'config', label: '任务详情', children: renderConfigTab()},
                ]}
            />
        </Card>

        <TaskLogDrawer
            open={logDrawerOpen}
            logKey={logDrawerId ? 'job/' + logDrawerId : undefined}
            title={logDrawerTitle || '任务日志'}
            running={false}
            width={900}
            onClose={closeLogDrawer}
        />
    </Page>
}
