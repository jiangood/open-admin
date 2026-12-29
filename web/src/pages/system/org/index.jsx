import DeleteOutlined from '@ant-design/icons/DeleteOutlined';
import EditOutlined from '@ant-design/icons/EditOutlined';
import PlusOutlined from '@ant-design/icons/PlusOutlined';
import SettingOutlined from '@ant-design/icons/SettingOutlined';
import SyncOutlined from '@ant-design/icons/SyncOutlined';
import {App, Button, Card, Checkbox, Descriptions, Empty, Form, Input, InputNumber, Modal, Popover, Space, Spin, Splitter, Switch, Tree, Typography} from 'antd';
import React from 'react';
import {
    FieldBoolean,
    FieldRemoteSelect,
    FieldRemoteTreeSelect,
    FieldUserSelect,
    FormModal, Gap,
    HttpClient,
    NamedIcon,
    Page,
    PermActions,
    PermUtils,
    ViewSwitch,
} from "../../../framework";

const INITIAL_PARAMS = {
    onlyShowEnabled: true,
    onlyShowUnit: false,
    searchText: null,
};

export default function OrgPage() {
    const {message} = App.useApp();
    const [selectedOrg, setSelectedOrg] = React.useState(null);
    const [params, setParams] = React.useState(INITIAL_PARAMS);
    const paramsRef = React.useRef(INITIAL_PARAMS);
    const [treeData, setTreeData] = React.useState([]);
    const [treeLoading, setTreeLoading] = React.useState(false);
    const [detailLoading, setDetailLoading] = React.useState(false);
    const [draggable, setDraggable] = React.useState(false);
    const [deleteModalOpen, setDeleteModalOpen] = React.useState(false);
    const [deleteLoading, setDeleteLoading] = React.useState(false);
    const [modalTitle, setModalTitle] = React.useState('编辑组织机构');
    const modalRef = React.useRef(null);
    const treeRef = React.useRef(null);
    const searchTimer = React.useRef(null);
    const selectedOrgRef = React.useRef(null);

    const updateSelectedOrg = React.useCallback((org) => {
        selectedOrgRef.current = org;
        setSelectedOrg(org);
    }, []);

    const selectOrg = React.useCallback((id) => {
        if (!id) {
            updateSelectedOrg(null);
            setDetailLoading(false);
            return;
        }
        setDetailLoading(true);
        HttpClient.get("sys-org/detail", {id}).then(rs => {
            updateSelectedOrg(rs.data);
            setDetailLoading(false);
        }).catch(() => {
            setDetailLoading(false);
        });
    }, [updateSelectedOrg]);

    const loadTree = React.useCallback((targetParams) => {
        setTreeLoading(true);
        return HttpClient.get('sys-org/tree', targetParams, {autoShowErrorMessage: false}).then(rs => {
            const nextTreeData = rs.data || [];
            setTreeData(nextTreeData);
            setTreeLoading(false);
            if (!selectedOrgRef.current && nextTreeData.length > 0) {
                const firstNode = nextTreeData[0];
                selectOrg(firstNode.key ?? firstNode.value);
            }
        }).catch(() => {
            setTreeLoading(false);
        });
    }, [selectOrg]);

    React.useEffect(() => {
        loadTree(INITIAL_PARAMS);
        return () => {
            clearTimeout(searchTimer.current);
        };
    }, [loadTree]);

    const updateParams = (patch) => {
        clearTimeout(searchTimer.current);
        const nextParams = {...paramsRef.current, ...patch};
        paramsRef.current = nextParams;
        setParams(nextParams);
        loadTree(nextParams);
    };

    const handleSearchChange = e => {
        const searchText = e.target.value;
        const nextParams = {...paramsRef.current, searchText};
        paramsRef.current = nextParams;
        setParams(nextParams);
        clearTimeout(searchTimer.current);
        searchTimer.current = setTimeout(() => loadTree(nextParams), 250);
    };

    const handleSearch = () => {
        clearTimeout(searchTimer.current);
        loadTree(paramsRef.current);
    };

    const handleDelete = () => {
        if (!selectedOrg || deleteLoading) return;
        setDeleteLoading(true);
        HttpClient.post('sys-org/delete', {id: selectedOrg.id}, null).then((rs) => {
            message.success(rs?.message || '删除成功')
            updateSelectedOrg(null)
            setDeleteModalOpen(false)
            setDeleteLoading(false)
            loadTree(paramsRef.current)
        }).catch(() => {
            setDeleteLoading(false)
        })
    };

    const onSelect = (selectedKeys) => {
        if (selectedKeys.length === 0) {
            updateSelectedOrg(null)
            return
        }
        selectOrg(selectedKeys[0]);
    };

    const handleAdd = () => {
        setModalTitle('新增组织机构')
        modalRef.current.open({pid: selectedOrg?.id, enabled: true})
    };

    const handleEdit = () => {
        setModalTitle('编辑组织机构')
        modalRef.current.open({...selectedOrg})
    };

    const handleModalFinish = async values => {
        const isNew = !values.id
        const url = isNew ? 'sys-org/create' : 'sys-org/update'
        const rs = await HttpClient.post(url, values)
        message.success(rs?.message || (isNew ? '新增成功' : '更新成功'))
        loadTree(paramsRef.current)
        if (!isNew && selectedOrgRef.current?.id === values.id) {
            selectOrg(values.id)
        }
    };

    const onDraggableChange = e => {
        setDraggable(e)
    };

    const onDrop = (e) => {
        if (!PermUtils.hasPermission('sys-org:update')) return;
        const {dragNode, dropToGap, node} = e;
        const dropKey = node.key;
        const dragKey = dragNode.key;
        const dropPos = e.node.pos.split('-');
        const dropPosition = e.dropPosition - Number(dropPos[dropPos.length - 1]);
        HttpClient.post('sys-org/sort', {dropPosition, dropToGap, dropKey, dragKey}, null).then((rs) => {
            message.success(rs?.message || '排序已保存')
            loadTree(paramsRef.current)
        })
    };

    const canSort = PermUtils.hasPermission('sys-org:update')

    return <Page>
        <Splitter collapsible={{motion: true}}>
            <Splitter.Panel defaultSize={320} min={240} max={480}
                            collapsible={{end: true, showCollapsibleIcon: true}}
                            style={{paddingRight: 8}}>
                <Card title="机构树" style={{height: '100%'}}
                      extra={<Button type='primary' perm='sys-org:create'
                                     icon={<PlusOutlined/>} onClick={handleAdd}>新增</Button>}>
                    <div style={{display: 'flex', alignItems: 'center', gap: 4}}>
                        <Input.Search placeholder='搜索机构名称' allowClear
                                      value={params.searchText || ''}
                                      onChange={handleSearchChange}
                                      onSearch={handleSearch}
                                      style={{flex: 1}}/>
                        <Button type='text' icon={<SyncOutlined/>} loading={treeLoading}
                                title="刷新" onClick={() => loadTree(paramsRef.current)}/>
                        <Popover
                            trigger='click'
                            placement='bottomRight'
                            title='显示设置'
                            content={<Space orientation='vertical'>
                                <Checkbox checked={params.onlyShowEnabled}
                                          onChange={e => updateParams({onlyShowEnabled: e.target.checked})}>
                                    仅显示启用
                                </Checkbox>
                                <Checkbox checked={params.onlyShowUnit}
                                          onChange={e => updateParams({onlyShowUnit: e.target.checked})}>
                                    仅显示单位
                                </Checkbox>
                                <div>
                                    拖拽排序&nbsp;<Switch
                                    value={draggable}
                                    disabled={!canSort}
                                    onChange={onDraggableChange}/>
                                </div>
                            </Space>}
                        >
                            <Button type='text' icon={<SettingOutlined/>} title="显示设置"/>
                        </Popover>
                    </div>
                    <Gap />
                    <Spin spinning={treeLoading}>
                        <Tree ref={treeRef}
                              treeData={treeData}
                              selectedKeys={selectedOrg ? [selectedOrg.id] : []}
                              onSelect={onSelect}
                              showIcon
                              blockNode
                              icon={item => <NamedIcon name={item.data.iconName}/>}
                              draggable={draggable}
                              onDrop={onDrop}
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
                                {label: '编辑', perm: 'sys-org:update', icon: <EditOutlined/>, onClick: handleEdit},
                                {
                                    label: '删除',
                                    perm: 'sys-org:delete',
                                    icon: <DeleteOutlined/>,
                                    danger: true,
                                    onClick: () => setDeleteModalOpen(true),
                                },
                            ]}/>
                        )}
                    </div>
                    <Spin spinning={detailLoading}>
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

        <FormModal ref={modalRef} title={modalTitle}
                   onFinish={handleModalFinish}
                   labelCol={{flex: '120px'}}>
            <Form.Item label='父节点' name='pid'>
                <FieldRemoteTreeSelect url='sys-org/tree' placeholder="请选择父节点"/>
            </Form.Item>
            <Form.Item label='名称' name='name' rules={[{required: true}]}>
                <Input placeholder="请输入机构名称"/>
            </Form.Item>
            <Form.Item label='类型' name='type' rules={[{required: true}]}>
                <FieldRemoteSelect url='sys-org/type-options' placeholder='请选择类型'/>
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

        <Modal open={deleteModalOpen} title="删除确认" okText="删除" cancelText="取消"
               okButtonProps={{danger: true}}
               confirmLoading={deleteLoading}
               onCancel={() => setDeleteModalOpen(false)}
               onOk={handleDelete}>
            是否确定删除组织机构「{selectedOrg?.name}」？
        </Modal>
    </Page>
}
