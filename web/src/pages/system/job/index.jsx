import React from 'react'
import {
    App,
    Form,
    Input,
    Select,
    Switch,
    Tag,
    Tooltip
} from 'antd'
import PlusOutlined from '@ant-design/icons/PlusOutlined';
import SearchOutlined from '@ant-design/icons/SearchOutlined';
import {
    CronEditor,
    CronUtils,
    FormModal,
    HttpClient,
    Page,
    PageUtils,
    PermActions,
    PermUtils,
    ProTable,
    ValueType
} from "../../../framework";


function formatBytes(bytes) {
    if (!bytes || bytes <= 0) {
        return '0 B'
    }
    const units = ['B', 'KB', 'MB', 'GB', 'TB']
    const k = 1024
    const index = Math.min(Math.floor(Math.log(bytes) / Math.log(k)), units.length - 1)
    return `${(bytes / Math.pow(k, index)).toFixed(index > 0 ? 1 : 0)} ${units[index]}`
}

const statBarStyle = {
    marginBottom: 8,
    height: 56,
    padding: '0 16px',
    display: 'flex',
    alignItems: 'center',
    boxSizing: 'border-box',
    border: '1px solid var(--oa-color-border, #f0f0f0)',
    borderRadius: 8,
    background: 'var(--oa-color-bg-container, #fff)',
}

const cronPresets = [
    {
        label: '每隔 5 秒',
        value: '*/5 * * * * ?'
    },
    {
        label: '每隔 5 分钟',
        value: '0 */5 * * * ?'
    },
    {
        label: '每天 22:00',
        value: '0 0 22 * * ?'
    },
    {
        label: '每天 01:00',
        value: '0 0 1 * * ?'
    },
    {
        label: '每月 1 号 01:00',
        value: '0 0 1 1 * ?'
    },
    {
        label: '工作日 09:00',
        value: '0 0 9 ? * MON-FRI'
    }
]


export default function JobPage() {
    const {message} = App.useApp();
    const [jobClassOptions, setJobClassOptions] = React.useState([]);
    const [paramList, setParamList] = React.useState([]);
    const [cronDesc, setCronDesc] = React.useState('');
    const [stat, setStat] = React.useState(null);
    const [logSize, setLogSize] = React.useState(null);
    const tableRef = React.useRef(null);
    const modalRef = React.useRef(null);

    const loadStat = React.useCallback(() => {
        if (!PermUtils.hasPermission('job:read')) {
            return
        }
        Promise.all([
            HttpClient.get('job/stat', null, {autoShowErrorMessage: false}),
            HttpClient.get('job/log-size', null, {autoShowErrorMessage: false}),
        ]).then(([statResult, logSizeResult]) => {
            setStat(statResult.data);
            setLogSize(logSizeResult.data);
        }).catch(e => {
            console.error('[Job] 加载任务统计失败:', e);
        })
    }, []);

    React.useEffect(() => {
        HttpClient.get('job/job-class-options', null, {autoShowErrorMessage: false}).then(rs => {
            setJobClassOptions(rs.data)
        }).catch(e => {
            console.error('[Job] 加载任务类选项失败:', e);
        })
        loadStat()
        const timer = setInterval(() => {
            if (!document.hidden) {
                loadStat()
            }
        }, 15000)
        return () => {
            clearInterval(timer)
        }
    }, [loadStat]);

    const handleAdd = () => {
        setParamList([]);
        setCronDesc('');
        modalRef.current.open({})
    }

    const loadJobParamFields = (className, jobData) => {
        HttpClient.post("job/get-job-param-fields", jobData || {}, {className}, {autoShowErrorMessage: false}).then(rs => {
            setParamList(rs.data)
        }).catch(e => {
            console.error('[Job] 加载任务参数字段失败:', e);
        })
    }

    const handleEdit = (record) => {
        setCronDesc(CronUtils.describe(record.cron));
        loadJobParamFields(record.jobClass, record.jobData);
        modalRef.current.open(record)
    }

    const onFinish = async values => {
        const isNew = !values.id;
        const url = isNew ? 'job/create' : 'job/update';
        const rs = await HttpClient.post(url, values)
        message.success(rs?.message || (isNew ? '新增成功' : '更新成功'))
        tableRef.current.reload()
        loadStat()
    }

    const handleDelete = row => {
        const hide = message.loading("删除任务中...")
        HttpClient.post('job/delete', {id: row.id}, null, {autoShowErrorMessage: false}).then((rs) => {
            hide();
            message.success(rs?.message || '删除成功')
            tableRef.current.reload();
            loadStat()
        }).catch(e => {
            console.error('[Job] 删除任务失败:', e);
            hide();
        })
    }

    const columns = [
        {
            title: '名称',
            dataIndex: 'name',
            render: (v, record) => v
                ? <a style={{overflowWrap: 'break-word'}} onClick={() => PageUtils.open(`/system/job/${record.id}`)}>{v}</a>
                : '-'
        },

        {
            title: '执行类',
            dataIndex: 'jobClass',
            render: v => {
                if (!v) {
                    return '-';
                }
                const simpleName = v.substring(v.lastIndexOf('.') + 1);
                return <Tooltip title={v}>
                    <span style={{
                        fontSize: 12,
                        color: 'var(--oa-color-text-tertiary, rgba(0, 0, 0, 0.45))',
                        wordBreak: 'break-all'
                    }}>{simpleName}</span>
                </Tooltip>;
            }
        },

        {
            title: 'cron 表达式',
            dataIndex: 'cron',
            render: (v) => {
                if (!v) {
                    return '-'
                }
                const desc = CronUtils.describe(v)
                return <Tooltip title={desc}>
                    <span style={{
                        fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace',
                        wordBreak: 'break-all'
                    }}>{v}</span>
                </Tooltip>
            }
        },

        {
            title: '参数',
            dataIndex: 'jobData',
            render(list) {
                if (!list) {
                    return '-'
                }
                const text = JSON.stringify(list)
                return text === '{}' ? '-' : <span style={{wordBreak: 'break-all'}}>{text}</span>
            }
        },

        {
            title: '启用',
            dataIndex: 'enabled',
            render: v => v ? <Tag color='green'>启用</Tag> : <Tag color='red'>停用</Tag>
        },

        {
            title: '操作',
            dataIndex: 'option',
            fixed: 'right',
            render: (_, record) => {

                return <PermActions
                    size="small"
                    actions={[
                        {label: '详情', type: 'primary', perm: 'job:read', onClick: () => PageUtils.open(`/system/job/${record.id}`)},
                        {label: '编辑', perm: 'job:update', onClick: () => handleEdit(record)},
                        {label: '删除', perm: 'job:delete', confirm: '是否确定删除?', onClick: () => handleDelete(record)},
                    ]}
                />;
            },
        },

    ]

    const renderStatCards = () => {
        if (!stat || !logSize || !PermUtils.hasPermission('job:read')) {
            return null
        }
        const scheduler = stat.scheduler || {}
        const logWarn = !!logSize.warn
        const warnTip = logSize.warnMb
            ? `已超过告警阈值 ${logSize.warnMb} MB，可缩短 sys.job-log-retain-days 以减少日志占用。`
            : null
        const schedulerTip = scheduler.error ? null
            : <div style={{lineHeight: 1.7, fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'}}>
                <div>schedulerName: {scheduler.schedulerName || '-'}</div>
                <div>instanceId: {scheduler.instanceId || '-'}</div>
                <div>runningSince: {scheduler.runningSince || '-'}</div>
                <div>jobStoreClass: {scheduler.jobStoreClass || '-'}</div>
                <div>persistent: {String(!!scheduler.persistent)} · clustered: {String(!!scheduler.clustered)}</div>
                <div>threadPoolSize: {scheduler.threadPoolSize ?? '-'} · jobsExecuted: {scheduler.jobsExecuted ?? 0}</div>
            </div>

        const schedulerStatus = scheduler.error ? '异常' : (scheduler.standby ? '待机' : (scheduler.started ? '运行中' : '未启动'))

        return <div style={statBarStyle}>
            <div style={{fontSize: 14, lineHeight: '22px', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', width: '100%'}}>
                今日 {stat.todayExecuteCount} 次
                {stat.todayFailCount > 0 && <Tag color="error" style={{marginLeft: 4}}>失败 {stat.todayFailCount}</Tag>}
                <span style={{margin: '0 8px', color: 'var(--oa-color-text-quaternary, rgba(0,0,0,0.25))'}}>|</span>
                日志 {formatBytes(logSize.bytes)} · {logSize.files} 文件
                {logWarn && <Tooltip title={warnTip}><Tag color="error" style={{marginLeft: 4}}>超限</Tag></Tooltip>}
                <span style={{margin: '0 8px', color: 'var(--oa-color-text-quaternary, rgba(0,0,0,0.25))'}}>|</span>
                线程 <Tag color="blue">{scheduler.threadPoolSize ?? '-'}</Tag>
                {scheduler.error
                    ? <Tag color="error" style={{marginLeft: 4}}>异常</Tag>
                    : <Tooltip title={schedulerTip}><Tag color={scheduler.started && !scheduler.standby ? 'success' : 'default'} style={{marginLeft: 4}}>{schedulerStatus}</Tag></Tooltip>}
            </div>
        </div>
    }

    const onValuesChange = (changed, values) => {
        if (changed.cron !== undefined) {
            setCronDesc(CronUtils.describe(values.cron))
        }

        if (changed.jobClass) {
            loadJobParamFields(values.jobClass)
            const option = jobClassOptions.find(o => o.value === changed.jobClass)
            if (option) {
                const {label} = option;
                const match = label.match(/[（(](.*?)[）)]/);
                if (match) { // 取括号内中文描述设置为name
                    modalRef.current.formInstance.setFieldValue("name", match[1])
                }
            }
        }

        if (changed.jobData) {
            loadJobParamFields(values.jobClass, values.jobData)
        }
    };

    return <Page>
        {renderStatCards()}

        <ProTable
            actionRef={tableRef}
            searchInline
            toolBarRightRender={() => (
                <PermActions actions={[
                    {label: '新增', type: 'primary', icon: <PlusOutlined/>, perm: 'job:create', onClick: handleAdd},
                ]}/>
            )}
            request={(params) => HttpClient.get('job/page', params)}
            columns={columns}
            searchFormRender={() => (
                <Form.Item name='searchText' noStyle>
                    <Input prefix={<SearchOutlined/>} placeholder='任务名称 / 执行类' allowClear/>
                </Form.Item>
            )}
        />


        <FormModal ref={modalRef} title='定时任务' width={800}
                   onFinish={onFinish}
                   onValuesChange={onValuesChange}>
            <Form.Item label='执行类' name='jobClass' rules={[{required: true}]}
                       tooltip='继承 BaseJob'>
                <Select options={jobClassOptions}/>
            </Form.Item>
            <Form.Item label='名称' name='name' rules={[{required: true}]}>
                <Input/>
            </Form.Item>

            <Form.Item label='cron表达式' name='cron'
                       help='必填，格式：秒 分 时 日 月 周（可选 年）'
                       extra={cronDesc ? `解析：${cronDesc}` : null}
                       rules={[{required: true}]}>
                <CronEditor presets={cronPresets} placeholder='如 0 */5 * * * ?'/>
            </Form.Item>

            <Form.Item label='启用' name='enabled' valuePropName='checked' rules={[{required: true}]}>
                <Switch/>
            </Form.Item>

            {paramList?.map(p => (
                <Form.Item label={p.label}
                           name={['jobData', p.name]}
                           key={p.name}
                           initialValue={p.defaultValue}
                           valuePropName={p.valueType === 'boolean' ? 'checked' : 'value'}
                           rules={[{required: p.required}]}>
                    {ValueType.renderField(p.valueType, {
                        ...p.componentProps,
                        placeholder: p.placeholder || '请输入'
                    })}
                </Form.Item>
            ))}
        </FormModal>

    </Page>
}
