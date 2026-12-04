import PlusOutlined from '@ant-design/icons/PlusOutlined';
import SearchOutlined from '@ant-design/icons/SearchOutlined';
import {Form, Input, InputNumber} from 'antd'
import React from 'react'
import {FieldBoolean, FormModal, getMessageApi, HttpClient, Page, PageUtils, PermActions, ProTable, UserPicker, ViewText} from "../../../framework";


export default class RolePage extends React.Component {

    state = {
        pickerOpen: false,
        usersModalLoading: false,
        selectedRecord: null,

        targetKeys: [],
    }

    modalRef = React.createRef()
    tableRef = React.createRef()

    handleAdd = () => {
        this.modalRef.current.open({})
    }

    handleEdit = record => {
        this.modalRef.current.open(record)
    }

    handleEditUser = record => {
        HttpClient.get('admin/sys-role/user-list', {id: record.id}).then(rs => {
            this.setState({pickerOpen: true, selectedRecord: record, targetKeys: rs.data?.selectedKeys || []})
        })
    }

    onFinish = async values => {
        const isNew = !values.id;
        const url = isNew ? 'admin/sys-role/create' : 'admin/sys-role/update';
        const rs = await HttpClient.post(url, values)
        getMessageApi().success(rs?.message || (isNew ? '新增成功' : '更新成功'))
        this.tableRef.current.reload()
    }

    handleDelete = record => {
        HttpClient.post('admin/sys-role/delete', {id: record.id}, null).then(rs => {
            getMessageApi().success(rs?.message || '删除成功')
            this.tableRef.current.reload()
        })
    }

    columns = [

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
            title: '权限码',
            dataIndex: 'perms',
            width: 300,
            render(v) {
                if (v) {
                    return <ViewText value={v.join(',')} ellipsis={true} />
                }
            }

        },


        {
            title: '操作',
            dataIndex: 'option',
            render: (_, record) => {

                return <PermActions
                    size="small"
                    actions={[
                        {label: '用户', perm: 'sys-role:grant-permission', onClick: () => this.handleEditUser(record)},
                        {label: '权限', perm: 'sys-role:grant-permission', onClick: () => PageUtils.open('/system/role/role-perm?id=' + record.id)},
                        {label: '编辑', perm: 'sys-role:update', onClick: () => this.handleEdit(record)},
                        {label: '删除', perm: 'sys-role:delete', confirm: '是否确定删除系统角色', onClick: () => this.handleDelete(record)},
                    ]}
                />;
            },
        },
    ]

    handleSaveUsers = userIdList => {
        this.setState({usersModalLoading: true})
        const params = {
            id: this.state.selectedRecord.id,
            userIdList
        }
        HttpClient.post('admin/sys-role/grant-users', params, null, {autoShowErrorMessage: false}).then((rs) => {
            getMessageApi().success(rs?.message || '保存成功')
            this.setState({pickerOpen: false, usersModalLoading: false})
        }).catch(() => {
            this.setState({usersModalLoading: false})
        })
    }

    render() {
        return <Page
        >
            <ProTable
                actionRef={this.tableRef}
                toolBarRightRender={() => (
                    <PermActions actions={[
                        {label: '新增', type: 'primary', icon: <PlusOutlined/>, perm: 'sys-role:create', onClick: this.handleAdd},
                    ]}/>
                )}
                request={(params) => HttpClient.get('admin/sys-role/page', params)}
                columns={this.columns}
                searchInline
                searchFormRender={() => (
                    <Form.Item name='keyword' noStyle>
                        <Input prefix={<SearchOutlined/>} placeholder='角色名称/编码' allowClear/>
                    </Form.Item>
                )}
            />

            <FormModal ref={this.modalRef} title='系统角色' onFinish={this.onFinish}>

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
                open={this.state.pickerOpen}
                title={'为「' + (this.state.selectedRecord?.name || '') + '」角色分配用户'}
                value={this.state.targetKeys}
                confirmLoading={this.state.usersModalLoading}
                requestUrl='admin/sys-role/user-page'
                usersUrl='admin/sys-role/user-by-ids'
                onOk={this.handleSaveUsers}
                onCancel={() => this.setState({pickerOpen: false})}
            />
        </Page>


    }
}

