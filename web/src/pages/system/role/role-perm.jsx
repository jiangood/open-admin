import React from "react";
import {Alert, App, Button, Card, Checkbox, Result, Space, Table, Tag, Typography} from "antd";
import SaveOutlined from '@ant-design/icons/SaveOutlined';
import {HttpClient, Page} from "../../../framework";
import './role-perm.less';

export const pageMeta = {
    title: '角色权限设置',
};

function flattenMenuRows(rows = []) {
    const result = [];
    for (const row of rows) {
        result.push(row);
        if (row.children?.length) {
            result.push(...flattenMenuRows(row.children));
        }
    }
    return result;
}

function countMenus(rows = []) {
    let count = 0;
    for (const row of rows) {
        count += 1 + countMenus(row.children);
    }
    return count;
}

export default function RolePermPage({location}) {
    const {message} = App.useApp();
    const roleId = location?.query?.id;
    const [state, setState] = React.useState({
        loading: true,
        saving: false,
        loadError: null,
        roleInfo: {},
        dataSource: [],
        rowSelectedKeys: {},
        initialRowSelectedKeys: {},
    });
    const {
        loading,
        saving,
        loadError,
        roleInfo,
        dataSource,
        rowSelectedKeys,
    } = state;

    const buildSelectionState = (rows, selectedMap) => {
        const result = {};
        for (const row of flattenMenuRows(rows)) {
            if (!row.permCodes?.length) continue;
            const selected = new Set(selectedMap?.[row.id] || []);
            result[row.id] = row.permCodes.filter(code => selected.has(code));
        }
        return JSON.stringify(result);
    }

    const isDirty = () => {
        if (roleInfo.admin) return false;
        return buildSelectionState(dataSource, rowSelectedKeys) !==
            buildSelectionState(dataSource, state.initialRowSelectedKeys);
    }

    const getSelectionStats = () => {
        let total = 0;
        let selectedCount = 0;
        for (const row of flattenMenuRows(dataSource)) {
            if (!row.permCodes?.length) continue;
            const selectedSet = new Set(rowSelectedKeys[row.id] || []);
            total += row.permCodes.length;
            selectedCount += row.permCodes.filter(code => selectedSet.has(code)).length;
        }
        return {total, selected: selectedCount};
    }

    const loadData = React.useCallback(async () => {
        setState(prev => ({...prev, loading: true, loadError: null}));
        if (!roleId) {
            setState(prev => ({...prev, loading: false, loadError: '缺少角色参数'}));
            return;
        }
        try {
            const [roleRs, treeRs, ownRs] = await Promise.all([
                HttpClient.get('sys-role/get', {id: roleId}),
                HttpClient.get('sys-role/perm-tree-table', {id: roleId}),
                HttpClient.get('sys-role/own-perms', {id: roleId}),
            ]);
            const nextDataSource = treeRs.data || [];
            const nextRowSelectedKeys = ownRs.data || {};
            setState(prev => ({
                ...prev,
                loading: false,
                roleInfo: roleRs.data || {},
                dataSource: nextDataSource,
                rowSelectedKeys: nextRowSelectedKeys,
                initialRowSelectedKeys: nextRowSelectedKeys,
            }));
        } catch (e) {
            setState(prev => ({
                ...prev,
                loading: false,
                loadError: HttpClient.errToMsg(e, '加载角色权限失败'),
            }));
        }
    }, [roleId]);

    React.useEffect(() => {
        loadData();
    }, [loadData]);

    const setRowSelectedKeys = (rowId, keys) => {
        setState(prevState => ({
            ...prevState,
            rowSelectedKeys: {...prevState.rowSelectedKeys, [rowId]: keys},
        }));
    }

    const isRowAllSelected = (record) => {
        const selectedSet = new Set(rowSelectedKeys[record.id] || []);
        return record.permCodes.length > 0 && record.permCodes.every(code => selectedSet.has(code));
    }

    const toggleRowAll = (record) => {
        setRowSelectedKeys(record.id, isRowAllSelected(record) ? [] : [...record.permCodes]);
    }

    const selectAll = () => {
        const next = {...rowSelectedKeys};
        for (const row of flattenMenuRows(dataSource)) {
            if (row.permCodes?.length) {
                next[row.id] = [...row.permCodes];
            }
        }
        setState(prev => ({...prev, rowSelectedKeys: next}));
    }

    const clearAll = () => {
        const next = {...rowSelectedKeys};
        for (const row of flattenMenuRows(dataSource)) {
            if (row.permCodes?.length) {
                next[row.id] = [];
            }
        }
        setState(prev => ({...prev, rowSelectedKeys: next}));
    }

    const resetChanges = () => {
        setState(prevState => {
            const next = {};
            for (const [key, value] of Object.entries(prevState.initialRowSelectedKeys || {})) {
                next[key] = Array.isArray(value) ? [...value] : value;
            }
            return {...prevState, rowSelectedKeys: next};
        });
    }

    const savePerms = () => {
        if (saving) return;
        const perms = [];
        const menus = [];
        const seenPerms = new Set();
        for (const row of flattenMenuRows(dataSource)) {
            if (!row.permCodes?.length) continue;
            const selectedSet = new Set(rowSelectedKeys[row.id] || []);
            const rowPerms = row.permCodes.filter(code => selectedSet.has(code));
            if (rowPerms.length === 0) continue;
            menus.push(row.id);
            for (const code of rowPerms) {
                if (!seenPerms.has(code)) {
                    seenPerms.add(code);
                    perms.push(code);
                }
            }
        }

        setState(prev => ({...prev, saving: true}));
        HttpClient.post('sys-role/save-perms', {id: roleId, perms, menus}).then((rs) => {
            message.success(rs?.message || '保存成功');
            setState(prevState => ({
                ...prevState,
                saving: false,
                initialRowSelectedKeys: prevState.rowSelectedKeys,
            }));
        }).catch(() => {
            setState(prev => ({...prev, saving: false}));
        });
    };

    const columns = [
        {
            title: '菜单',
            dataIndex: 'name',
            width: 180,
            render: (name, record) => {
                if (!record.permCodes?.length) {
                    if (record.children?.length) {
                        return (
                            <Space size={8}>
                                <span>{name}</span>
                                <Typography.Text type="secondary" style={{fontSize: 12}}>
                                    共 {countMenus(record.children)} 个菜单
                                </Typography.Text>
                            </Space>
                        );
                    }
                    return name;
                }
                return (
                    <div className="role-perm-menu-cell">
                        <span>{name}</span>
                        {!roleInfo.admin && (
                            <Button type="link" size="small" className="role-perm-menu-action"
                                    onClick={() => toggleRowAll(record)}>
                                {isRowAllSelected(record) ? '清空' : '全选'}
                            </Button>
                        )}
                    </div>
                );
            },
        },
        {
            title: '权限',
            dataIndex: 'permCodes',
            render: (permCodes, record) => {
                if (!permCodes?.length) {
                    return <Typography.Text type="secondary">—</Typography.Text>;
                }
                const {permNames} = record;
                const options = permCodes.map((value, index) => ({
                    label: permNames[index],
                    value,
                }));
                return <Checkbox.Group className="role-perm-checkboxes"
                                       options={options}
                                       disabled={!!roleInfo.admin}
                                       value={rowSelectedKeys[record.id] || []}
                                       onChange={(keys) => setRowSelectedKeys(record.id, keys)}/>;
            },
        },
    ]

    const renderContent = () => {
        if (loadError) {
            return <Result status="error" title="加载角色权限失败" subTitle={loadError}
                           extra={<Button onClick={loadData}>重试</Button>}/>;
        }
        const {total, selected} = getSelectionStats();
        const isAdmin = !!roleInfo.admin;
        const dirty = isDirty();
        return (
            <>
                {isAdmin && (
                    <Alert type="info" showIcon className="role-perm-alert"
                           title="管理员角色默认拥有全部权限，权限项仅供查看，无需调整。"/>
                )}
                <div className="role-perm-toolbar">
                    <Space size={12} wrap>
                        <Typography.Text type="secondary">
                            已选 <Typography.Text strong>{selected}</Typography.Text> / {total} 项权限
                        </Typography.Text>
                        {!isAdmin && (
                            <>
                                <Button type="link" size="small" disabled={selected === total}
                                        onClick={selectAll}>全选</Button>
                                <Button type="link" size="small" disabled={selected === 0}
                                        onClick={clearAll}>清空</Button>
                            </>
                        )}
                    </Space>
                    {dirty && <Tag color="warning">有未保存更改</Tag>}
                </div>
                <Table dataSource={dataSource}
                       columns={columns}
                       size='small' bordered pagination={false} rowKey='id'
                       loading={loading}
                       expandable={{defaultExpandAllRows: true}}
                />
            </>
        );
    }

    const isAdmin = !!roleInfo.admin;
    const dirty = isDirty();
    return <Page>
        <div className="role-perm-page">
            <Card
                title={
                    <Space size={8} wrap>
                        <span>角色权限设置</span>
                        {roleInfo.name && <Tag color="blue" style={{marginInlineEnd: 0}}>{roleInfo.name}</Tag>}
                        {roleInfo.code && (
                            <Typography.Text type="secondary" style={{fontSize: 12, fontWeight: 400}}>
                                编码：{roleInfo.code}
                            </Typography.Text>
                        )}
                    </Space>
                }
                loading={loading && !loadError}
                variant="borderless"
            >
                {!loading && renderContent()}
            </Card>
            {!loading && !loadError && (
                <div className="role-perm-footer">
                    <Space wrap>
                        <Button type="primary" icon={<SaveOutlined/>} loading={saving}
                                disabled={isAdmin || !dirty} onClick={savePerms}>保存权限</Button>
                        <Button disabled={isAdmin || saving || !dirty}
                                onClick={resetChanges}>撤销修改</Button>
                        <Typography.Text type="secondary" style={{fontSize: 12}}>
                            {isAdmin ? '管理员角色固定拥有全部权限' : dirty ? '权限已修改，保存后立即生效' : '当前权限已是最新'}
                        </Typography.Text>
                    </Space>
                </div>
            )}
        </div>
    </Page>
}
