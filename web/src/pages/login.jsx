import React from 'react';
import {Alert, Button, Checkbox, Form, Input, Modal, Table, Tag} from 'antd';
import LockOutlined from '@ant-design/icons/LockOutlined';
import SafetyCertificateOutlined from '@ant-design/icons/SafetyCertificateOutlined';
import UserOutlined from '@ant-design/icons/UserOutlined';
import WarningOutlined from '@ant-design/icons/WarningOutlined';
import {EventBus, HttpClient, GlobalData, AuthErrorCode, getMessageApi, history} from "../framework";

import "./login.less"

export const pageMeta = {
    requiresAuth: false,
    layout: 'blank',
    title: '登录',
};

function getRedirect(query) {
    let redirect = query?.redirect;
    if (!redirect) {
        redirect = '/'
    }
    return redirect;
}

function postLogin(values, query, success, error) {
    const {rememberMe, ...credentials} = values
    HttpClient.post('/admin/auth/login', credentials, {rememberMe: !!rememberMe}, {autoShowErrorMessage: false}).then(rs => {
        EventBus.emit('loginSuccess')
        history.push(getRedirect(query))
        success?.(rs)
    }).catch(e => {
        if (e?.code === AuthErrorCode.SESSION_LIMIT_BLOCKED && typeof e.data === 'string') {
            // 密码已验证通过，只是并发会话数超限；不要打印 e.data 中的清理票据
            console.warn('[Login] 登录被并发会话上限阻止:', e?.message);
            error?.(e, values)
            return
        }
        console.error('[Login] 登录失败:', e);
        getMessageApi().error(HttpClient.errToMsg(e))
        error?.(e, values)
    })
}

function formatTime(value) {
    return value ? String(value).replace('T', ' ').slice(0, 19) : '-'
}

function formatUserAgent(value) {
    if (!value) {
        return '未知设备'
    }
    const browser = /Edg\//.test(value) || /EdgiOS\//.test(value) ? 'Edge'
        : /CriOS\//.test(value) ? 'Chrome'
            : /FxiOS\//.test(value) ? 'Firefox'
                : /Chrome\//.test(value) ? 'Chrome'
                    : /Firefox\//.test(value) ? 'Firefox'
                        : /Safari\//.test(value) ? 'Safari' : ''
    const os = /iPhone|iPad/.test(value) ? 'iOS'
        : /Android/.test(value) ? 'Android'
            : /Windows/.test(value) ? 'Windows'
                : /Mac OS X/.test(value) ? 'macOS'
                    : /Linux/.test(value) ? 'Linux' : ''
    return [browser, os].filter(Boolean).join(' / ') || value
}

function encodePassword(pwd) {
    const chars = [];
    for (let i = 0; i < pwd.length; i++)
        chars.push(pwd.codePointAt(i) + i + 2);
    return btoa(String.fromCodePoint(...chars));
}

export default class LoginPage extends React.Component {

    state = {
        logging: false,
        siteInfo: {},
        /* logo.png 缺失或加载失败时，回退到矢量标记，避免首屏出现破损图 */
        logoError: false,
        cleanupOpen: false,
        cleanupLoading: false,
        cleanupKickingId: '',
        cleanupMessage: '',
        cleanupTicket: '',
        cleanupSessions: [],
        pendingValues: null
    }

    componentDidMount() {
        const siteInfo = GlobalData.getSiteInfo()
        if (siteInfo?.title) {
            this.setState({siteInfo})
            return
        }
        // localStorage 中无站点信息，从服务端重新加载
        HttpClient.get('/admin/public/site-info', null, {autoShowErrorMessage: false}).then(rs => {
            GlobalData.setSiteInfo(rs.data)
            this.setState({siteInfo: rs.data})
        }).catch(() => {
            console.error('[Login] 加载站点信息失败');
            getMessageApi().error('加载站点信息失败，请刷新页面重试')
        })
    }

    submit = values => {
        this.setState({logging: true})
        try {
            values.password = encodePassword(values.password)
        } catch (e) {
            console.error('[Login] 密码编码失败:', e);
            this.setState({logging: false})
            getMessageApi().error('密码含不支持字符，请联系管理员重置')
            return
        }
        postLogin(values, this.props.location?.query, () => {
            this.setState({
                logging: false,
                cleanupOpen: false,
                cleanupTicket: '',
                cleanupSessions: [],
                pendingValues: null
            })
        }, (e, submittedValues) => {
            this.setState({logging: false})
            if (e?.code === AuthErrorCode.SESSION_LIMIT_BLOCKED && typeof e.data === 'string') {
                this.openCleanup(e.data, submittedValues, e.message)
            }
        })
    }

    openCleanup = (ticket, values, message) => {
        this.setState({
            logging: false,
            cleanupOpen: true,
            cleanupTicket: ticket,
            cleanupMessage: message || '',
            cleanupSessions: [],
            pendingValues: values
        }, () => this.loadCleanupSessions())
    }

    closeCleanup = () => {
        this.setState({
            cleanupOpen: false,
            cleanupTicket: '',
            cleanupMessage: '',
            cleanupSessions: [],
            pendingValues: null
        })
    }

    loadCleanupSessions = () => {
        const {cleanupTicket} = this.state
        if (!cleanupTicket) {
            return Promise.resolve()
        }
        this.setState({cleanupLoading: true})
        return HttpClient.post('/admin/auth/login-sessions', {ticket: cleanupTicket}, null, {autoShowErrorMessage: false})
            .then(rs => {
                this.setState({cleanupSessions: rs.data || []})
            })
            .catch(e => {
                getMessageApi().error(HttpClient.errToMsg(e))
                this.closeCleanup()
            })
            .finally(() => {
                this.setState({cleanupLoading: false})
            })
    }

    kickCleanupSession = id => {
        const {cleanupTicket} = this.state
        if (!cleanupTicket) {
            return
        }
        this.setState({cleanupKickingId: id})
        HttpClient.post('/admin/auth/login-sessions/kick', {ticket: cleanupTicket, id}, null, {autoShowErrorMessage: false})
            .then(rs => {
                getMessageApi().success(rs.message || '已下线')
                return this.loadCleanupSessions()
            })
            .catch(e => {
                getMessageApi().error(HttpClient.errToMsg(e))
            })
            .finally(() => {
                this.setState({cleanupKickingId: ''})
            })
    }

    continueLogin = () => {
        const {pendingValues} = this.state
        if (!pendingValues) {
            return
        }
        this.setState({logging: true})
        postLogin(pendingValues, this.props.location?.query, () => {
            this.setState({
                logging: false,
                cleanupOpen: false,
                cleanupTicket: '',
                cleanupSessions: [],
                pendingValues: null
            })
        }, (e, submittedValues) => {
            this.setState({logging: false})
            if (e?.code === AuthErrorCode.SESSION_LIMIT_BLOCKED && typeof e.data === 'string') {
                this.openCleanup(e.data, submittedValues, e.message)
            }
        })
    }

    render() {
        const pageStyle = {
            backgroundImage: `url("./login_bg.jpg")`
        }

        return (
            <>
                <section className='login-page' style={pageStyle}>
                    <div className="login-content">
                        {this.renderBrand()}
                        {this.getForm()}
                        {this.renderFormBottom()}
                    </div>
                </section>
                {this.renderCleanupModal()}
            </>
        );
    }

    renderCleanupModal() {
        const {
            cleanupOpen,
            cleanupLoading,
            cleanupKickingId,
            cleanupMessage,
            cleanupSessions,
            logging
        } = this.state

        const columns = [
            {
                title: '设备',
                dataIndex: 'userAgent',
                ellipsis: true,
                render: value => <span title={value || ''}>{formatUserAgent(value)}</span>
            },
            {
                title: 'IP',
                dataIndex: 'ip',
                width: 170,
                render: (value, row) => (
                    <span>
                        {value || '-'}
                        {row.innerIp && <Tag color="blue" style={{marginLeft: 6}}>内网</Tag>}
                    </span>
                )
            },
            {
                title: '登录时间',
                dataIndex: 'loginTime',
                width: 170,
                render: formatTime
            },
            {
                title: '最近活跃',
                dataIndex: 'lastActiveTime',
                width: 170,
                render: formatTime
            },
            {
                title: '操作',
                width: 90,
                render: (_, row) => (
                    <Button
                        danger
                        size="small"
                        loading={cleanupKickingId === row.id}
                        onClick={() => this.kickCleanupSession(row.id)}
                    >
                        下线
                    </Button>
                )
            }
        ]

        return (
            <Modal
                open={cleanupOpen}
                title="清理登录设备"
                width={900}
                destroyOnHidden
                onCancel={this.closeCleanup}
                footer={[
                    <Button key="cancel" onClick={this.closeCleanup}>取消</Button>,
                    <Button key="retry" type="primary" loading={logging} onClick={this.continueLogin}>
                        继续登录
                    </Button>
                ]}
            >
                <Alert
                    type="warning"
                    showIcon
                    style={{marginBottom: 12}}
                    title={cleanupMessage || '当前账号登录设备已达上限'}
                    description="你可以下线不再使用的设备后继续登录；被下线的设备需要重新登录。"
                />
                <Table
                    rowKey="id"
                    size="small"
                    pagination={false}
                    loading={cleanupLoading}
                    columns={columns}
                    dataSource={cleanupSessions}
                    scroll={{y: 320}}
                    locale={{emptyText: '暂无登录设备'}}
                />
            </Modal>
        )
    }

    renderBrand() {
        const {siteInfo = {}, logoError} = this.state
        return (
            <div className="login-brand">
                <span className="login-brand-logo">
                    {logoError
                        ? <SafetyCertificateOutlined/>
                        : <img src="./logo.png" alt="" onError={() => this.setState({logoError: true})}/>}
                </span>
                {siteInfo.title && <h1>{siteInfo.title}</h1>}
            </div>
        )
    }

    getForm = () => {
        const {siteInfo = {}} = this.state
        const rememberMeDays = Number(siteInfo.rememberMeDays)
        const form = (
            <Form
                name="normal_login"
                className="login-form"
                initialValues={{rememberMe: false}}
                onFinish={this.submit}
                requiredMark={false}
                colon={false}
            >
                <Form.Item name="username" rules={[{required: true, message: '请输入用户名!'}]}>
                    <Input size='large' prefix={<UserOutlined/>} placeholder="用户名" autoComplete="username"/>
                </Form.Item>
                <Form.Item name="password" rules={[{required: true, message: '请输入密码!'}]}>
                    <Input.Password autoComplete="current-password" prefix={<LockOutlined/>} placeholder="密码"
                           size='large'
                    />
                </Form.Item>

                <Form.Item name="rememberMe" valuePropName="checked">
                    <Checkbox>
                        记住我
                        {rememberMeDays > 0 &&
                            <span className="login-remember-hint">{rememberMeDays} 天内免登录</span>}
                    </Checkbox>
                </Form.Item>

                <Form.Item className="login-submit">
                    <Button loading={this.state.logging} type="primary" htmlType="submit"
                            block size='large'>
                        登录
                    </Button>
                </Form.Item>
            </Form>
        );

        if (this.props.formRender) {
            return this.props.formRender(form);
        }
        return form;
    };

    renderFormBottom() {
        const siteInfo = this.state.siteInfo || {};
        if (siteInfo.loginBoxBottomTip) {
            return (
                <div className="login-bottom-tip">
                    <WarningOutlined/> {siteInfo.loginBoxBottomTip}
                </div>
            )
        }
    }
}
