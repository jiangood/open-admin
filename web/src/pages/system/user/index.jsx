import PlusOutlined from '@ant-design/icons/PlusOutlined';
import {App, Button, Card, Form, Input, Modal, Select, Splitter, Tag, Typography} from 'antd';
import React from 'react';
import {
    PermActions,
    DictUtils,
    FieldBoolean,
    FieldRemoteSelect,
    FieldSysOrgTreeSelect,
    FormModal,
    HttpClient,
    OrgTree,
    Page,
    ProTable,
    ViewSwitch,
    ViewText,
} from "../../../framework";
import UserPerm from "./UserPermModal";
import './index.less';

const EMPTY_ADD_RESULT = {open: false, name: '', account: '', password: ''};

export default function UserPage() {
    const {message} = App.useApp();
    const [currentOrgId, setCurrentOrgId] = React.useState(null);
    const [currentOrgName, setCurrentOrgName] = React.useState('');
    const [addResultModal, setAddResultModal] = React.useState(EMPTY_ADD_RESULT);
    const [resetPwdUser, setResetPwdUser] = React.useState(null);

    const permRef = React.useRef(null);
    const modalRef = React.useRef(null);
    const tableRef = React.useRef(null);
    const resetPwdRef = React.useRef(null);
    const initialOrgRender = React.useRef(true);

    React.useEffect(() => {
        if (initialOrgRender.current) {
            initialOrgRender.current = false;
            return;
        }
        tableRef.current?.reload();
    }, [currentOrgId]);

    const resetPwd = (row) => {
        setResetPwdUser(row);
        resetPwdRef.current.open();
    };

    const onFinishResetPwd = async values => {
        const rs = await HttpClient.post('sys-user/reset-pwd', {id: resetPwdUser.id, password: values.password})
        message.success(rs?.message || '密码重置成功')
        setResetPwdUser(null)
        tableRef.current?.reload()
    };

    const handleDelete = r => {
        HttpClient.post('sys-user/delete', {id: r.id}, null).then((rs) => {
            message.success(rs?.message || '删除成功')
            tableRef.current.reload();
        })
    };

    const onSelectOrg = (key, node) => {
        const name = key && typeof node?.title === 'string' ? node.title : '';
        setCurrentOrgId(key);
        setCurrentOrgName(name);
    };

    const clearOrgFilter = () => {
        if (!currentOrgId) return;
        setCurrentOrgId(null);
        setCurrentOrgName('');
    };

    const handleAdd = () => {
        modalRef.current.open({})
    };

    const handleEdit = record => {
        modalRef.current.open({...record, orgId: record.orgId || record.unitId})
    };

    const columns = [
        {
            title: '所属机构',
            dataIndex: 'orgLabel',
            width: 130,
            render: (_, row) => {
                const orgLabel = row.orgLabel || row.unitLabel;
                if (!orgLabel) {
                    return <Typography.Text type="secondary">—</Typography.Text>;
                }
                const showUnit = row.unitLabel && row.unitLabel !== orgLabel;
                return (
                    <div className="user-org-cell">
                        <span className="user-org-name">{orgLabel}</span>
                        {showUnit && <span className="user-org-unit">{row.unitLabel}</span>}
                    </div>
                );
            },
        },
        {
            title: '姓名',
            dataIndex: 'name',
            sorter: true
        },
        {
            title: '登录账号',
            dataIndex: 'account',
            sorter: true
        },
        {
            title: '邮箱',
            dataIndex: 'email',
            ellipsis: true,
            responsive: ['xl'],
            render: v => v || <Typography.Text type="secondary">—</Typography.Text>
        },
        {
            title: '角色',
            dataIndex: 'roleIds',
            render: (_, row) => {
                if (row.roleNames?.length) {
                    return row.roleNames.join('、')
                }
                return <Typography.Text type="secondary">—</Typography.Text>
            },
        },
        {
            title: '状态',
            dataIndex: 'enabled',
            width: 76,
            render(v) {
                return <ViewSwitch value={v}/>
            },
        },
        {
            title: '数据权限',
            dataIndex: 'dataPermType',
            responsive: ['xl'],
            render(v) {
                return DictUtils.dictTag('dataPermType', v)
            }
        },
        {
            title: '创建时间',
            dataIndex: 'createTime',
            responsive: ['xl'],
        },
        {
            title: '操作',
            dataIndex: 'option',
            fixed: 'right',
            render: (_, record) => {
                return <PermActions
                    more
                    visibleCount={2}
                    size="small"
                    actions={[
                        {label: '编辑', perm: 'sys-user:update', onClick: () => handleEdit(record)},
                        {label: '授权', perm: 'sys-user:grant-permission', onClick: () => permRef.current.show(record)},
                        {label: '重置密码', perm: 'sys-user:reset-password', onClick: () => resetPwd(record)},
                        {
                            label: '删除',
                            perm: 'sys-user:delete',
                            danger: true,
                            confirm: '是否确定删除用户',
                            onClick: () => handleDelete(record)
                        },
                    ]}
                />;
            },
        },
    ];

    const onFinish = async values => {
        const isNew = !values.id;
        const url = isNew ? 'sys-user/create' : 'sys-user/update';
        const result = await HttpClient.post(url, values);
        message.success(result?.message || (isNew ? '新增成功' : '更新成功'))
        if (result?.data?.password) {
            setAddResultModal({
                open: true,
                name: values.name,
                account: values.account,
                password: result.data.password,
            })
        }
        tableRef.current.reload()
    }

    return <Page >
        <Splitter collapsible={{motion: true}}>
            <Splitter.Panel defaultSize={200} min={170} max={340}
                            collapsible={{end: true, showCollapsibleIcon: true}}
                            style={{paddingRight: 8}}>
                <Card size='small'
                      style={{height: '100%'}}
                      title="组织机构"
                      extra={currentOrgId ? (
                          <Button type="link" size="small" onClick={clearOrgFilter}>查看全部</Button>
                      ) : null}>
                    <OrgTree selectedKey={currentOrgId} onChange={onSelectOrg}/>
                </Card>
            </Splitter.Panel>
            <Splitter.Panel style={{paddingLeft: 8}}>
                <ProTable
                    searchFormCols={3}
                    actionRef={tableRef}
                    toolBarRender={() => (
                        currentOrgId ? (
                            <Tag closable onClose={(e) => {
                                e.preventDefault();
                                clearOrgFilter();
                            }}>
                                当前机构：{currentOrgName || '已选择'}
                            </Tag>
                        ) : null
                    )}
                    toolBarRightRender={() => (
                        <PermActions actions={[
                            {label: '新增', type: 'primary', icon: <PlusOutlined/>, perm: 'sys-user:create', onClick: handleAdd},
                        ]}/>
                    )}
                    request={(params) => {
                        params.orgId = currentOrgId
                        return HttpClient.get('sys-user/page', params)
                    }}
                    columns={columns}
                    searchFormRender={() => (
                        <>
                            <Form.Item label='姓名' name='name'>
                                <Input allowClear placeholder='请输入姓名'/>
                            </Form.Item>
                            <Form.Item label='登录账号' name='account'>
                                <Input allowClear placeholder='请输入登录账号'/>
                            </Form.Item>
                            <Form.Item label='手机号' name='phone'>
                                <Input allowClear placeholder='请输入手机号'/>
                            </Form.Item>
                            <Form.Item label='角色' name='roleId'>
                                <FieldRemoteSelect url='sys-role/options' placeholder='请选择角色'/>
                            </Form.Item>
                            <Form.Item label='状态' name='enabled'>
                                <Select allowClear placeholder='全部' options={[{value: true, label: '启用'}, {value: false, label: '禁用'}]}/>
                            </Form.Item>
                        </>
                    )}
                />
            </Splitter.Panel>
        </Splitter>


        <FormModal ref={modalRef} title='系统用户' onFinish={onFinish}>

            <Form.Item label='所属机构' name='orgId' rules={[{required: true}]}>
                <FieldSysOrgTreeSelect/>
            </Form.Item>

            <Form.Item label='姓名' name='name' rules={[{required: true}]}>
                <Input/>
            </Form.Item>
            <Form.Item label='账号' name='account' rules={[{required: true}]}>
                <Input/>
            </Form.Item>

            <Form.Item label='电话' name='phone'>
                <Input/>
            </Form.Item>
            <Form.Item label='邮箱' name='email'>
                <Input/>
            </Form.Item>

            <Form.Item label='启用状态' name='enabled' rules={[{required: true}]}>
                <FieldBoolean/>

            </Form.Item>


        </FormModal>


        <Modal
            title="添加用户成功"
            open={addResultModal.open}
            onOk={() => setAddResultModal(EMPTY_ADD_RESULT)}
            onCancel={() => setAddResultModal(EMPTY_ADD_RESULT)}
            width={420}
            footer={
                <Button type="primary" onClick={() => setAddResultModal(EMPTY_ADD_RESULT)}>确定</Button>
            }
        >
            <Typography.Paragraph
                copyable={{
                    text: `系统访问地址：${window.location.origin}\n姓名：${addResultModal.name}\n账号：${addResultModal.account}\n密码：${addResultModal.password}`,
                    tooltips: '点击复制',
                }}
                style={{marginBottom: 0}}
            >
                <div>系统访问地址：{window.location.origin}</div>
                <div>姓名：{addResultModal.name}</div>
                <div>账号：{addResultModal.account}</div>
                <div>密码：{addResultModal.password}</div>
            </Typography.Paragraph>
        </Modal>

        <FormModal ref={resetPwdRef} title='重置密码' onFinish={onFinishResetPwd} width={420}>
            {resetPwdUser && (
                <>
                    <Form.Item label="账号">
                        <ViewText value={resetPwdUser.account}/>
                    </Form.Item>
                    <Form.Item label="姓名">
                        <ViewText value={resetPwdUser.name}/>
                    </Form.Item>
                </>
            )}
            <Form.Item label="新密码" name="password" rules={[
                {required: true, message: '请输入新密码'},
                {pattern: /^[\x20-\x7E]{1,64}$/, message: '密码仅支持英文、数字与常见符号，长度不超过64位'}
            ]}>
                <Input.Password maxLength={64} placeholder="请输入新密码"/>
            </Form.Item>
        </FormModal>

        <UserPerm ref={permRef} onOk={() => tableRef.current.reload()}/>

    </Page>
}
