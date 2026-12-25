import React from 'react';
import {Button, Checkbox, Form, Input} from 'antd';
import LockOutlined from '@ant-design/icons/LockOutlined';
import SafetyCertificateOutlined from '@ant-design/icons/SafetyCertificateOutlined';
import UserOutlined from '@ant-design/icons/UserOutlined';
import WarningOutlined from '@ant-design/icons/WarningOutlined';
import {EventBus, HttpClient, GlobalData, getMessageApi, history} from "../framework";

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

function postLogin(values, query) {
    const {rememberMe, ...credentials} = values
    return HttpClient.post('/auth/login', credentials, {rememberMe: !!rememberMe}, {autoShowErrorMessage: false}).then(rs => {
        EventBus.emit('loginSuccess')
        history.push(getRedirect(query))
        return rs
    }).catch(e => {
        console.error('[Login] 登录失败:', e);
        getMessageApi().error(HttpClient.errToMsg(e))
    })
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
    }

    componentDidMount() {
        const siteInfo = GlobalData.getSiteInfo()
        if (siteInfo?.title && siteInfo?.version) {
            this.setState({siteInfo})
            return
        }
        // localStorage 中无站点信息，从服务端重新加载
        HttpClient.get('/public/site-info', null, {autoShowErrorMessage: false}).then(rs => {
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
        postLogin(values, this.props.location?.query).finally(() => {
            this.setState({logging: false})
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
                    {this.renderFooter()}
                </section>
            </>
        );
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

    renderFooter() {
        const {siteInfo = {}} = this.state;
        const footerText = String(siteInfo.loginFooter || '').trim();
        const rawVersion = String(siteInfo.version || '').trim();
        const version = rawVersion
            ? (/^v/i.test(rawVersion) ? rawVersion : `v${rawVersion}`)
            : '';
        if (!footerText && !version) {
            return null;
        }
        return (
            <footer className="login-footer">
                {footerText && <span className="login-footer-text">{footerText}</span>}
                {footerText && version && <span className="login-footer-sep">·</span>}
                {version && <span className="login-footer-version">{version}</span>}
            </footer>
        );
    }
}
