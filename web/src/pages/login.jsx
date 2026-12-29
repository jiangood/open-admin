import React from 'react';
import {App, Button, Checkbox, Form, Input} from 'antd';
import LockOutlined from '@ant-design/icons/LockOutlined';
import SafetyCertificateOutlined from '@ant-design/icons/SafetyCertificateOutlined';
import UserOutlined from '@ant-design/icons/UserOutlined';
import WarningOutlined from '@ant-design/icons/WarningOutlined';
import {EventBus, HttpClient, GlobalData, history} from "../framework";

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

function postLogin(values, query, message) {
    const {rememberMe, ...credentials} = values
    return HttpClient.post('/auth/login', credentials, {rememberMe: !!rememberMe}, {autoShowErrorMessage: false}).then(rs => {
        EventBus.emit('loginSuccess')
        history.push(getRedirect(query))
        return rs
    }).catch(e => {
        console.error('[Login] 登录失败:', e);
        message.error(HttpClient.errToMsg(e))
    })
}

function encodePassword(pwd) {
    const chars = [];
    for (let i = 0; i < pwd.length; i++)
        chars.push(pwd.codePointAt(i) + i + 2);
    return btoa(String.fromCodePoint(...chars));
}

export default function LoginPage({location, formRender}) {
    const {message} = App.useApp();
    const [logging, setLogging] = React.useState(false);
    const [siteInfo, setSiteInfo] = React.useState({});
    const [logoError, setLogoError] = React.useState(false);

    React.useEffect(() => {
        const cached = GlobalData.getSiteInfo()
        if (cached?.title && cached?.version) {
            setSiteInfo(cached)
            return
        }
        // localStorage 中无站点信息，从服务端重新加载
        HttpClient.get('/public/site-info', null, {autoShowErrorMessage: false}).then(rs => {
            GlobalData.setSiteInfo(rs.data)
            setSiteInfo(rs.data)
        }).catch(() => {
            console.error('[Login] 加载站点信息失败');
            message.error('加载站点信息失败，请刷新页面重试')
        })
    }, [message]);

    const submit = values => {
        setLogging(true)
        try {
            values.password = encodePassword(values.password)
        } catch (e) {
            console.error('[Login] 密码编码失败:', e);
            setLogging(false)
            message.error('密码含不支持字符，请联系管理员重置')
            return
        }
        postLogin(values, location?.query, message).finally(() => {
            setLogging(false)
        })
    }

    const renderBrand = () => (
        <div className="login-brand">
            <span className="login-brand-logo">
                {logoError
                    ? <SafetyCertificateOutlined/>
                    : <img src="./logo.png" alt="" onError={() => setLogoError(true)}/>}
            </span>
            {siteInfo.title && <h1>{siteInfo.title}</h1>}
        </div>
    );

    const getForm = () => {
        const rememberMeDays = Number(siteInfo.rememberMeDays)
        const form = (
            <Form
                name="normal_login"
                className="login-form"
                initialValues={{rememberMe: false}}
                onFinish={submit}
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
                    <Button loading={logging} type="primary" htmlType="submit"
                            block size='large'>
                        登录
                    </Button>
                </Form.Item>
            </Form>
        );

        if (formRender) {
            return formRender(form);
        }
        return form;
    };

    const renderFormBottom = () => {
        if (siteInfo.loginBoxBottomTip) {
            return (
                <div className="login-bottom-tip">
                    <WarningOutlined/> {siteInfo.loginBoxBottomTip}
                </div>
            )
        }
    };

    const renderFooter = () => {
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
    };

    const pageStyle = {
        backgroundImage: `url("./login_bg.jpg")`
    };

    return (
        <>
            <section className='login-page' style={pageStyle}>
                <div className="login-content">
                    {renderBrand()}
                    {getForm()}
                    {renderFormBottom()}
                </div>
                {renderFooter()}
            </section>
        </>
    );
}
