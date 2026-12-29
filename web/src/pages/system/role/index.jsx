import PlusOutlined from '@ant-design/icons/PlusOutlined';
import SearchOutlined from '@ant-design/icons/SearchOutlined';
import {App, Form, Input, InputNumber} from 'antd'
import React from 'react'
import {FieldBoolean, FormModal, HttpClient, Page, PageUtils, PermActions, ProTable, UserPicker} from "../../../framework";


export default function RolePage() {
    const {message} = App.useApp();
    const [pickerOpen, setPickerOpen] = React.useState(false);
    const [usersModalLoading, setUsersModalLoading] = React.useState(false);
    const [selectedRecord, setSelectedRecord] = React.useState(null);
    const [targetKeys, setTargetKeys] = React.useState([]);

    const modalRef = React.useRef(null);
    const tableRef = React.useRef(null);

    const handleAdd = () => {
        modalRef.current.open({})
    }

    const handleEdit = record => {
        modalRef.current.open(record)
    }

    const handleEditUser = record => {
        HttpClient.get('sys-role/user-list', {id: record.id}).then(rs => {
            setPickerOpen(true)
            setSelectedRecord(record)
            setTargetKeys(rs.data?.selectedKeys || [])
        })
    }

    const onFinish = async values => {
        const isNew = !values.id;
        const url = isNew ? 'sys-role/create' : 'sys-role/update';
        const rs = await HttpClient.post(url, values)
        message.success(rs?.message || (isNew ? '新增成功' : '更新成功'))
        tableRef.current.reload()
    }

    const handleDelete = record => {
        HttpClient.post('sys-role/delete', {id: record.id}, null).then(rs => {
            message.success(rs?.message || '删除成功')
            tableRef.current.reload()
        })
    }

    const columns = [

        {
            title: '名称',
            dataIndex: 'name',


        },

        {
            title: '编号',
            dataIndex: 'code',


        },

        {
            title: '排序',
            dataIndex: 'seq',


        },

        {
            title: '备注',
            dataIndex: 'remark',


        },

        {
            title: '启用',
            dataIndex: 'enabled',


            render(v) {
                if (v == null) return null;
                return v ? '是' : '否';
            },


        },


        {
            title: '操作',
            dataIndex: 'option',
            render: (_, record) => {

                return <PermActions
                    size="small"
                    actions={[
                        {label: '用户', perm: 'sys-role:grant-permission', onClick: () => handleEditUser(record)},
                        {label: '权限', perm: 'sys-role:grant-permission', onClick: () => PageUtils.open('/system/role/role-perm?id=' + record.id)},
                        {label: '编辑', perm: 'sys-role:update', onClick: () => handleEdit(record)},
                        {label: '删除', perm: 'sys-role:delete', confirm: '是否确定删除系统角色', onClick: () => handleDelete(record)},
                    ]}
                />;
            },
        },
    ]

    const handleSaveUsers = userIdList => {
        setUsersModalLoading(true)
        const params = {
            id: selectedRecord.id,
            userIdList
        }
        HttpClient.post('sys-role/grant-users', params, null, {autoShowErrorMessage: false}).then((rs) => {
            message.success(rs?.message || '保存成功')
            setPickerOpen(false)
            setUsersModalLoading(false)
        }).catch(() => {
            setUsersModalLoading(false)
        })
    }

    return <Page
    >
        <ProTable
            actionRef={tableRef}
            toolBarRightRender={() => (
                <PermActions actions={[
                    {label: '新增', type: 'primary', icon: <PlusOutlined/>, perm: 'sys-role:create', onClick: handleAdd},
                ]}/>
            )}
            request={(params) => HttpClient.get('sys-role/page', params)}
            columns={columns}
            searchInline
            searchFormRender={() => (
                <Form.Item name='keyword' noStyle>
                    <Input prefix={<SearchOutlined/>} placeholder='角色名称/编码' allowClear/>
                </Form.Item>
            )}
        />

        <FormModal ref={modalRef} title='系统角色' onFinish={onFinish}>

            <Form.Item label='名称' name='name' rules={[{required: true}]}>
                <Input/>
            </Form.Item>

            <Form.Item label='编码' name='code' rules={[{required: true}]}>
                <Input/>
            </Form.Item>

            <Form.Item label='排序' name='seq'>
                <InputNumber/>
            </Form.Item>

            <Form.Item label='备注' name='remark'>
                <Input/>
            </Form.Item>

            <Form.Item label='启用' name='enabled' rules={[{required: true}]}>
                <FieldBoolean/>
            </Form.Item>

        </FormModal>


        <UserPicker
            open={pickerOpen}
            title={'为「' + (selectedRecord?.name || '') + '」角色分配用户'}
            value={targetKeys}
            confirmLoading={usersModalLoading}
            requestUrl='sys-role/user-page'
            usersUrl='sys-role/user-by-ids'
            onOk={handleSaveUsers}
            onCancel={() => setPickerOpen(false)}
        />
    </Page>
}
