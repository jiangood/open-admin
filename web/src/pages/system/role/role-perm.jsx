import React from "react";
import {Button, Card, Checkbox, Table, Typography} from "antd";
import SaveOutlined from '@ant-design/icons/SaveOutlined';
import {getMessageApi, HttpClient, Page} from "../../../framework";

export const pageMeta = {
    title: '角色权限设置',
};

export default class RolePermPage extends React.Component {


    state = {
        loading: false,
        roleInfo: {},

        dataSource: [],
        rowSelectedKeys: {},
    }

    columns = [
        {
            title: '菜单',
            dataIndex: 'name',
        },

        {
            title: '权限',
            dataIndex: 'permCodes',
            render: (permCodes, record) => {
                if (permCodes == null) {
                    return
                }
                const {permNames} = record
                const options = [];
                for (let i = 0; i < permCodes.length; i++) {
                    const label = permNames[i];
                    const value = permCodes[i];
                    options.push({label, value});
                }


                const rowSelectedKey = this.state.rowSelectedKeys[record.id];
                return <Checkbox.Group options={options}
                                       value={rowSelectedKey}
                                       onChange={(ks) => {
                                           this.setState(prevState => ({
                                               rowSelectedKeys: {...prevState.rowSelectedKeys, [record.id]: ks}
                                           }))
                                       }}/>
            }
        }
    ]

    componentDidMount() {
        this.roleId = this.props.location?.query?.id;
        this.loadData();
    }


    loadData() {
        this.setState({loading: true})
        const requestCount = 3;
        let finished = 0;
        const onFinish = () => {
            if (++finished === requestCount) {
                this.setState({loading: false})
            }
        };
        HttpClient.get('admin/sys-role/get', {id: this.roleId}).then(rs => {
            this.setState({roleInfo: rs.data})
            onFinish()
        });
        HttpClient.get('admin/sys-role/perm-tree-table', {id: this.roleId}).then(rs => {
            this.setState({dataSource: rs.data})
            onFinish()
        });
        HttpClient.get('admin/sys-role/own-perms', {id: this.roleId}).then(rs => {
            this.setState({rowSelectedKeys: rs.data})
            onFinish()
        });
    }

    savePerms = () => {
        const {rowSelectedKeys} = this.state;
        const perms = [];
        const menus = []
        for (let menuId in rowSelectedKeys) {
            const ks = rowSelectedKeys[menuId];
            if (ks == null || ks.length === 0) {
                continue;
            }
            menus.push(menuId)
            perms.push(...ks)
        }
        HttpClient.post('admin/sys-role/save-perms', {id: this.roleId, perms, menus}).then((rs) => {
            getMessageApi().success(rs?.message || '保存成功')
        })
    };


    render() {
        return <Page>
            <Card title='角色权限设置' loading={this.state.loading}
                  variant={"borderless"}
                  extra={<Button type='primary' icon={<SaveOutlined/>} onClick={this.savePerms}>保存权限</Button>}>
                <Typography.Text>角色名称：{this.state.roleInfo.name}， 编码：{this.state.roleInfo.code} </Typography.Text>
                <Table dataSource={this.state.dataSource}
                       columns={this.columns}
                       size='small' bordered pagination={false} rowKey='id'
                       expandable={{defaultExpandAllRows: true}}
                ></Table>
            </Card>
        </Page>
    }
}
