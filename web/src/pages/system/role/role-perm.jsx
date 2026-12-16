import React from "react";
import {Alert, Button, Card, Checkbox, Result, Space, Table, Tag, Typography} from "antd";
import SaveOutlined from '@ant-design/icons/SaveOutlined';
import {getMessageApi, HttpClient, Page} from "../../../framework";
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

export default class RolePermPage extends React.Component {

    state = {
        loading: true,
        saving: false,
        loadError: null,
        roleInfo: {},
        dataSource: [],
        rowSelectedKeys: {},
        initialRowSelectedKeys: {},
    }

    componentDidMount() {
        this.roleId = this.props.location?.query?.id;
        this.loadData();
    }

    buildSelectionState = (dataSource, rowSelectedKeys) => {
        const state = {};
        for (const row of flattenMenuRows(dataSource)) {
            if (!row.permCodes?.length) continue;
            const selected = new Set(rowSelectedKeys?.[row.id] || []);
            state[row.id] = row.permCodes.filter(code => selected.has(code));
        }
        return JSON.stringify(state);
    }

    isDirty = () => {
        const {roleInfo, dataSource, rowSelectedKeys, initialRowSelectedKeys} = this.state;
        if (roleInfo.admin) return false;
        return this.buildSelectionState(dataSource, rowSelectedKeys) !==
            this.buildSelectionState(dataSource, initialRowSelectedKeys);
    }

    getSelectionStats = () => {
        const {dataSource, rowSelectedKeys} = this.state;
        let total = 0;
        let selected = 0;
        for (const row of flattenMenuRows(dataSource)) {
            if (!row.permCodes?.length) continue;
            const selectedSet = new Set(rowSelectedKeys[row.id] || []);
            total += row.permCodes.length;
            selected += row.permCodes.filter(code => selectedSet.has(code)).length;
        }
        return {total, selected};
    }

    loadData = async () => {
        this.setState({loading: true, loadError: null});
        if (!this.roleId) {
            this.setState({loading: false, loadError: '缺少角色参数'});
            return;
        }
        try {
            const [roleRs, treeRs, ownRs] = await Promise.all([
                HttpClient.get('admin/sys-role/get', {id: this.roleId}),
                HttpClient.get('admin/sys-role/perm-tree-table', {id: this.roleId}),
                HttpClient.get('admin/sys-role/own-perms', {id: this.roleId}),
            ]);
            const dataSource = treeRs.data || [];
            const rowSelectedKeys = ownRs.data || {};
            this.setState({
                loading: false,
                roleInfo: roleRs.data || {},
                dataSource,
                rowSelectedKeys,
                initialRowSelectedKeys: rowSelectedKeys,
            });
        } catch (e) {
            this.setState({
                loading: false,
                loadError: HttpClient.errToMsg(e, '加载角色权限失败'),
            });
        }
    }

    setRowSelectedKeys = (rowId, keys) => {
        this.setState(prevState => ({
            rowSelectedKeys: {...prevState.rowSelectedKeys, [rowId]: keys}
        }));
    }

    isRowAllSelected = (record) => {
        const selected = this.state.rowSelectedKeys[record.id] || [];
        const selectedSet = new Set(selected);
        return record.permCodes.length > 0 && record.permCodes.every(code => selectedSet.has(code));
    }

    toggleRowAll = (record) => {
        this.setRowSelectedKeys(record.id, this.isRowAllSelected(record) ? [] : [...record.permCodes]);
    }

    selectAll = () => {
        const next = {...this.state.rowSelectedKeys};
        for (const row of flattenMenuRows(this.state.dataSource)) {
            if (row.permCodes?.length) {
                next[row.id] = [...row.permCodes];
            }
        }
        this.setState({rowSelectedKeys: next});
    }

    clearAll = () => {
        const next = {...this.state.rowSelectedKeys};
        for (const row of flattenMenuRows(this.state.dataSource)) {
            if (row.permCodes?.length) {
                next[row.id] = [];
            }
        }
        this.setState({rowSelectedKeys: next});
    }

    resetChanges = () => {
        this.setState(prevState => {
            const next = {};
            for (const [key, value] of Object.entries(prevState.initialRowSelectedKeys || {})) {
                next[key] = Array.isArray(value) ? [...value] : value;
            }
            return {rowSelectedKeys: next};
        });
    }

    savePerms = () => {
        const {dataSource, rowSelectedKeys, saving} = this.state;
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

        this.setState({saving: true});
        HttpClient.post('admin/sys-role/save-perms', {id: this.roleId, perms, menus}).then((rs) => {
            getMessageApi().success(rs?.message || '保存成功');
            this.setState(prevState => ({
                saving: false,
                initialRowSelectedKeys: prevState.rowSelectedKeys,
            }));
        }).catch(() => {
            this.setState({saving: false});
        });
    };

    columns = [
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
                        {!this.state.roleInfo.admin && (
                            <Button type="link" size="small" className="role-perm-menu-action"
                                    onClick={() => this.toggleRowAll(record)}>
                                {this.isRowAllSelected(record) ? '清空' : '全选'}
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
                                       disabled={!!this.state.roleInfo.admin}
                                       value={this.state.rowSelectedKeys[record.id] || []}
                                       onChange={(keys) => this.setRowSelectedKeys(record.id, keys)}/>;
            },
        },
    ]

    renderContent() {
        const {roleInfo, dataSource, loading, loadError} = this.state;
        if (loadError) {
            return <Result status="error" title="加载角色权限失败" subTitle={loadError}
                           extra={<Button onClick={this.loadData}>重试</Button>}/>;
        }
        const {total, selected} = this.getSelectionStats();
        const isAdmin = !!roleInfo.admin;
        const dirty = this.isDirty();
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
                                        onClick={this.selectAll}>全选</Button>
                                <Button type="link" size="small" disabled={selected === 0}
                                        onClick={this.clearAll}>清空</Button>
                            </>
                        )}
                    </Space>
                    {dirty && <Tag color="warning">有未保存更改</Tag>}
                </div>
                <Table dataSource={dataSource}
                       columns={this.columns}
                       size='small' bordered pagination={false} rowKey='id'
                       loading={loading}
                       expandable={{defaultExpandAllRows: true}}
                />
            </>
        );
    }

    render() {
        const {roleInfo, loading, loadError, saving} = this.state;
        const isAdmin = !!roleInfo.admin;
        const dirty = this.isDirty();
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
                    {!loading && this.renderContent()}
                </Card>
                {!loading && !loadError && (
                    <div className="role-perm-footer">
                        <Space wrap>
                            <Button type="primary" icon={<SaveOutlined/>} loading={saving}
                                    disabled={isAdmin || !dirty} onClick={this.savePerms}>保存权限</Button>
                            <Button disabled={isAdmin || saving || !dirty}
                                    onClick={this.resetChanges}>撤销修改</Button>
                            <Typography.Text type="secondary" style={{fontSize: 12}}>
                                {isAdmin ? '管理员角色固定拥有全部权限' : dirty ? '权限已修改，保存后立即生效' : '当前权限已是最新'}
                            </Typography.Text>
                        </Space>
                    </div>
                )}
            </div>
        </Page>
    }
}
