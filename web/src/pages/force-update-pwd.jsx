import React from "react";
import {App, Button, Form, Input} from "antd";
import LockOutlined from '@ant-design/icons/LockOutlined';
import SafetyCertificateOutlined from '@ant-design/icons/SafetyCertificateOutlined';
import {GlobalData, HttpClient, history, LOGIN_PATH} from "../framework";

import "./force-update-pwd.less";

export const pageMeta = {
    requiresAuth: true,
    layout: 'blank',
    title: '修改密码',
};

export default function ForceUpdatePwdPage() {
    const {message} = App.useApp();
    const [submitting, setSubmitting] = React.useState(false);
    const [siteInfo, setSiteInfo] = React.useState(() => GlobalData.getSiteInfo() || {});
    const [logoError, setLogoError] = React.useState(false);

    React.useEffect(() => {
        if (GlobalData.getSiteInfo()?.title) {
            return;
        }
        let cancelled = false;
        HttpClient.get('/public/site-info', null, {autoShowErrorMessage: false}).then(rs => {
            GlobalData.setSiteInfo(rs.data);
            if (!cancelled) {
                setSiteInfo(rs.data || {});
            }
        }).catch(() => {
        });
        return () => {
            cancelled = true;
        };
    }, []);

    const onFinish = values => {
        setSubmitting(true);
        HttpClient.post('user-center/update-pwd', values, null).then(() => {
            message.success('修改密码成功，请重新登录');
            history.push(LOGIN_PATH);
        }).finally(() => {
            setSubmitting(false);
        });
    };

    const validator = (rule, value) => {
        if (!value) {
            return Promise.resolve();
        }
        return HttpClient.get("sys-user/pwd-strength", {password: value}, {autoShowErrorMessage: false})
            .catch(e => {
                throw new Error(e.message);
            });
    };

    const renderBrand = () => (
        <div className="force-pwd-brand">
            <span className="force-pwd-brand-logo">
                {logoError
                    ? <SafetyCertificateOutlined/>
                    : <img src="./logo.png" alt="" onError={() => setLogoError(true)}/>}
            </span>
            {siteInfo.title && <p className="force-pwd-site-title">{siteInfo.title}</p>}
            <h1>修改密码</h1>
            <p className="force-pwd-desc">首次登录或密码已被重置，请修改密码后重新登录</p>
        </div>
    );

    return (
        <section className='force-pwd-page' style={{backgroundImage: 'url("./login_bg.jpg")'}}>
            <div className="force-pwd-content">
                {renderBrand()}
                <Form
                    className="force-pwd-form"
                    layout="vertical"
                    onFinish={onFinish}
                    requiredMark={false}
                >
                    <Form.Item
                        name='newPassword'
                        label='新密码'
                        extra='请输入字母、数字、特殊字符'
                        rules={[
                            {required: true, message: '请输入新密码'},
                            {pattern: /^[\x20-\x7E]{1,64}$/, message: '密码仅支持英文、数字与常见符号，长度不超过64位'},
                            {validator}
                        ]}
                    >
                        <Input.Password
                            size="large"
                            prefix={<LockOutlined/>}
                            placeholder="请输入新密码"
                            maxLength={64}
                            autoComplete="new-password"
                        />
                    </Form.Item>
                    <Form.Item className="force-pwd-submit">
                        <Button loading={submitting} type="primary" htmlType="submit" block size='large'>
                            确定
                        </Button>
                    </Form.Item>
                </Form>
            </div>
        </section>
    );
}
