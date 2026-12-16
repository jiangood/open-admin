import DeleteOutlined from '@ant-design/icons/DeleteOutlined';
import EditOutlined from '@ant-design/icons/EditOutlined';
import PlusOutlined from '@ant-design/icons/PlusOutlined';
import SettingOutlined from '@ant-design/icons/SettingOutlined';
import SyncOutlined from '@ant-design/icons/SyncOutlined';
import {Button, Card, Checkbox, Descriptions, Empty, Form, Input, InputNumber, Modal, Popover, Space, Spin, Splitter, Switch, Tree, Typography} from 'antd';
import React from 'react';
import {
    FieldBoolean,
    FieldRemoteSelect,
    FieldRemoteTreeSelect,
    FieldUserSelect,
    FormModal, Gap,
    getMessageApi,
    HttpClient,
    NamedIcon,
    Page,
    PermActions,
    PermUtils,
    ViewSwitch,
} from "../../../framework";

export default class OrgPage extends React.Component {

    state = {
        selectedOrg: null,
        params: {
            onlyShowEnabled: true,
            onlyShowUnit: false,
            searchText: null,
        },
        treeData: [],
        treeLoading: false,
        detailLoading: false,
        draggable: false,
        deleteModalOpen: false,
        deleteLoading: false,
        modalTitle: '编辑组织机构',
    }
    modalRef = React.createRef();
    treeRef = React.createRef();
    searchTimer = null;

    componentDidMount() {
        this.loadTree()
    }

    componentWillUnmount() {
        clearTimeout(this.searchTimer);
    }

    updateParams = (patch) => {
        this.setState(prevState => ({
            params: {...prevState.params, ...patch}
        }), this.loadTree)
    }

    loadTree = () => {
        this.setState({treeLoading: true})
        return HttpClient.get('admin/sys-org/tree', this.state.params, {autoShowErrorMessage: false}).then(rs => {
            const treeData = rs.data || [];
            this.setState({treeData, treeLoading: false});
            if (!this.state.selectedOrg && treeData.length > 0) {
                const firstNode = treeData[0];
                this.selectOrg(firstNode.key ?? firstNode.value);
            }
        }).catch(() => {
            this.setState({treeLoading: false});
        })
    }

    selectOrg = (id) => {
        if (!id) {
            this.setState({selectedOrg: null, detailLoading: false});
            return;
        }
        this.setState({detailLoading: true});
        HttpClient.get("admin/sys-org/detail", {id}).then(rs => {
            this.setState({selectedOrg: rs.data, detailLoading: false})
        }).catch(() => {
            this.setState({detailLoading: false})
        })
    }

    handleSearchChange = e => {
        const searchText = e.target.value;
        this.setState(prevState => ({
            params: {...prevState.params, searchText}
        }));
        clearTimeout(this.searchTimer);
        this.searchTimer = setTimeout(() => this.loadTree(), 250);
    }

    handleSearch = () => {
        clearTimeout(this.searchTimer);
        this.loadTree();
    }

    openDeleteModal = () => {
        this.setState({deleteModalOpen: true})
    }

    handleDelete = () => {
        const {selectedOrg} = this.state
        if (!selectedOrg || this.state.deleteLoading) return
        this.setState({deleteLoading: true})
        HttpClient.post('admin/sys-org/delete', {id: selectedOrg.id}, null).then((rs) => {
            getMessageApi().success(rs?.message || '删除成功')
            this.setState({selectedOrg: null, deleteModalOpen: false, deleteLoading: false})
            this.loadTree()
        }).catch(() => {
            this.setState({deleteLoading: false})
        })
    }

    onSelect = (selectedKeys) => {
        if (selectedKeys.length === 0) {
            this.setState({selectedOrg: null})
            return
        }
        this.selectOrg(selectedKeys[0]);
    }

    handleAdd = () => {
        const {selectedOrg} = this.state
        this.setState({modalTitle: '新增组织机构'})
        this.modalRef.current.open({pid: selectedOrg?.id, enabled: true})
    }

    handleEdit = () => {
        this.setState({modalTitle: '编辑组织机构'})
        this.modalRef.current.open({...this.state.selectedOrg})
    }

    handleModalFinish = async values => {
        const isNew = !values.id
        const url = isNew ? 'admin/sys-org/create' : 'admin/sys-org/update'
        const rs = await HttpClient.post(url, values)
        getMessageApi().success(rs?.message || (isNew ? '新增成功' : '更新成功'))
        this.loadTree()
        if (!isNew && this.state.selectedOrg?.id === values.id) {
            this.selectOrg(values.id)
        }
    }

    onDraggableChange = e => {
        this.setState({draggable: e})
    };

    render() {
        const {selectedOrg} = this.state
        const params = this.state.params
        const canSort = PermUtils.hasPermission('sys-org:update')

        return <Page>
            <Splitter collapsible={{motion: true}}>
                <Splitter.Panel defaultSize={320} min={240} max={480}
                                collapsible={{end: true, showCollapsibleIcon: true}}
                                style={{paddingRight: 8}}>
                    <Card title="机构树" style={{height: '100%'}}
                          extra={<Button type='primary' perm='sys-org:create'
                                         icon={<PlusOutlined/>} onClick={this.handleAdd}>新增</Button>}>
                        <div style={{display: 'flex', alignItems: 'center', gap: 4}}>
                            <Input.Search placeholder='搜索机构名称' allowClear
                                          value={params.searchText || ''}
                                          onChange={this.handleSearchChange}
                                          onSearch={this.handleSearch}
                                          style={{flex: 1}}/>
                            <Button type='text' icon={<SyncOutlined/>} loading={this.state.treeLoading}
                                    title="刷新" onClick={this.loadTree}/>
                            <Popover
                                trigger='click'
                                placement='bottomRight'
                                title='显示设置'
                                content={<Space orientation='vertical'>
                                    <Checkbox checked={params.onlyShowEnabled}
                                              onChange={e => this.updateParams({onlyShowEnabled: e.target.checked})}>
                                        仅显示启用
                                    </Checkbox>
                                    <Checkbox checked={params.onlyShowUnit}
                                              onChange={e => this.updateParams({onlyShowUnit: e.target.checked})}>
                                        仅显示单位
                                    </Checkbox>
                                    <div>
                                        拖拽排序&nbsp;<Switch
                                        value={this.state.draggable}
                                        disabled={!canSort}
                                        onChange={this.onDraggableChange}/>
                                    </div>
                                </Space>}
                            >
                                <Button type='text' icon={<SettingOutlined/>} title="显示设置"/>
                            </Popover>
                        </div>
                        <Gap />
                        <Spin spinning={this.state.treeLoading}>
                            <Tree ref={this.treeRef}
                                  treeData={this.state.treeData}
                                  selectedKeys={selectedOrg ? [selectedOrg.id] : []}
                                  onSelect={this.onSelect}
                                  showIcon
                                  blockNode
                                  icon={item => <NamedIcon name={item.data.iconName}/>}
                                  draggable={this.state.draggable}
                                  onDrop={this.onDrop}
                                  showLine
                                  defaultExpandAll
                            />
                        </Spin>
                    </Card>
                </Splitter.Panel>

                <Splitter.Panel style={{paddingLeft: 8}}>
                    <Card size='small' style={{marginBottom: 8}}>
                        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8}}>
                            <Typography.Text strong>机构信息</Typography.Text>
                            {selectedOrg && (
                                <PermActions size='small' actions={[
                                    {label: '编辑', perm: 'sys-org:update', icon: <EditOutlined/>, onClick: this.handleEdit},
                                    {
                                        label: '删除',
                                        perm: 'sys-org:delete',
                                        icon: <DeleteOutlined/>,
                                        danger: true,
                                        onClick: this.openDeleteModal,
                                    },
                                ]}/>
                            )}
                        </div>
                        <Spin spinning={this.state.detailLoading}>
                            {selectedOrg ? (
                                <Descriptions size='small' column={2}>
                                    <Descriptions.Item label="唯一标识">{selectedOrg.id}</Descriptions.Item>
                                    <Descriptions.Item label="名称">{selectedOrg.name}</Descriptions.Item>
                                    <Descriptions.Item label="类型">{selectedOrg.typeLabel}</Descriptions.Item>
                                    <Descriptions.Item label="上级机构">{selectedOrg.parentName || '-'}</Descriptions.Item>
                                    <Descriptions.Item label="序号">{selectedOrg.seq ?? '-'}</Descriptions.Item>
                                    <Descriptions.Item label="部门领导">{selectedOrg.leader?.name || '-'}</Descriptions.Item>
                                    <Descriptions.Item label="启用"><ViewSwitch value={selectedOrg.enabled}/></Descriptions.Item>
                                    {selectedOrg.extra1 && <Descriptions.Item label="扩展字段1">{selectedOrg.extra1}</Descriptions.Item>}
                                    {selectedOrg.extra2 && <Descriptions.Item label="扩展字段2">{selectedOrg.extra2}</Descriptions.Item>}
                                    {selectedOrg.extra3 && <Descriptions.Item label="扩展字段3">{selectedOrg.extra3}</Descriptions.Item>}
                                </Descriptions>
                            ) : (
                                <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="请选择左侧机构查看详情"/>
                            )}
                        </Spin>
                    </Card>
                </Splitter.Panel>
            </Splitter>

            <FormModal ref={this.modalRef} title={this.state.modalTitle}
                       onFinish={this.handleModalFinish}
                       labelCol={{flex: '120px'}}>
                <Form.Item label='父节点' name='pid'>
                    <FieldRemoteTreeSelect url='admin/sys-org/tree' placeholder="请选择父节点"/>
                </Form.Item>
                <Form.Item label='名称' name='name' rules={[{required: true}]}>
                    <Input placeholder="请输入机构名称"/>
                </Form.Item>
                <Form.Item label='类型' name='type' rules={[{required: true}]}>
                    <FieldRemoteSelect url='admin/sys-org/type-options' placeholder='请选择类型'/>
                </Form.Item>
                <Form.Item label='部门领导' name={['leader', 'id']}>
                    <FieldUserSelect placeholder="请选择部门领导"/>
                </Form.Item>
                <Form.Item label='启用' name='enabled' rules={[{required: true}]}>
                    <FieldBoolean/>
                </Form.Item>
                <Form.Item label='序号' name='seq'>
                    <InputNumber placeholder="请输入序号"/>
                </Form.Item>
                <Form.Item label='扩展字段1' name='extra1'>
                    <Input placeholder="请输入扩展字段1"/>
                </Form.Item>
                <Form.Item label='扩展字段2' name='extra2'>
                    <Input placeholder="请输入扩展字段2"/>
                </Form.Item>
                <Form.Item label='扩展字段3' name='extra3'>
                    <Input placeholder="请输入扩展字段3"/>
                </Form.Item>
            </FormModal>

            <Modal open={this.state.deleteModalOpen} title="删除确认" okText="删除" cancelText="取消"
                   okButtonProps={{danger: true}}
                   confirmLoading={this.state.deleteLoading}
                   onCancel={() => this.setState({deleteModalOpen: false})}
                   onOk={this.handleDelete}>
                是否确定删除组织机构「{selectedOrg?.name}」？
            </Modal>
        </Page>
    }

    onDrop = (e) => {
        if (!PermUtils.hasPermission('sys-org:update')) return;
        const {dragNode, dropToGap, node} = e;
        const dropKey = node.key;
        const dragKey = dragNode.key;
        const dropPos = e.node.pos.split('-');
        const dropPosition = e.dropPosition - Number(dropPos[dropPos.length - 1]);
        HttpClient.post('admin/sys-org/sort', {dropPosition, dropToGap, dropKey, dragKey}, null).then((rs) => {
            getMessageApi().success(rs?.message || '排序已保存')
            this.loadTree()
        })
    };
}


