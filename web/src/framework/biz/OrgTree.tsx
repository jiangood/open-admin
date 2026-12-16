import {Alert, Skeleton, Tree, type TreeDataNode} from 'antd';
import React from 'react';
import {HttpClient} from "../utils";
import {NamedIcon} from "../components/NamedIcon";

interface OrgTreeProps {
    onChange?: (orgId: string | null, node?: TreeDataNode) => void;
    selectedKey?: string | null;
}

interface OrgTreeState {
    treeDataLoading: boolean;
    treeData: TreeDataNode[];
    currentOrgId: string | null;
}

export class OrgTree extends React.Component<OrgTreeProps, OrgTreeState> {
    state = {
        treeDataLoading: true,
        treeData: [],
        currentOrgId: null
    }

    componentDidMount() {
        HttpClient.get('admin/sys-org/tree', null).then(tree => {
            this.setState({treeData: tree.data, treeDataLoading: false})
        }).catch(() => {
            // 失败时结束 loading 并置空（组件会显示空状态提示），避免一直停留在骨架屏；
            this.setState({treeData: [], treeDataLoading: false})
        })
    }

    onSelectOrg = (orgIds, info) => {
        const orgId = orgIds[0] || null;
        this.setState({currentOrgId: orgId});
        this.props.onChange?.(orgId, info?.node)
    }

    render() {
        const {treeData, treeDataLoading} = this.state
        if (treeDataLoading) {
            return <Skeleton title='加载中...'/>
        }

        if (treeData.length === 0) {
            return <Alert type={"warning"} title={'组织机构数据为空'}/>
        }

        const selectedKeys = this.props.selectedKey !== undefined
            ? (this.props.selectedKey ? [this.props.selectedKey] : [])
            : (this.state.currentOrgId ? [this.state.currentOrgId] : []);

        return <Tree
            treeData={treeData}
            selectedKeys={selectedKeys}
            defaultExpandAll
            onSelect={this.onSelectOrg}
            showIcon
            blockNode
            icon={renderOrgIcon}
        />
    }
}

function renderOrgIcon(item) {
    return item.iconName ? <NamedIcon name={item.iconName}/> : null;
}
