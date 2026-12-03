import React from 'react';
import { Spin, Tree } from 'antd';
import { BaseRemoteSelect } from '../BaseRemoteSelect';

export class FieldRemoteTree extends BaseRemoteSelect {
    getLoadParams() {
        return undefined;
    }

    render() {
        if (this.state.loading) return <Spin />;

        return (
            <Tree
                multiple
                checkable
                onCheck={(checkedInfo) => this.props.onChange?.(checkedInfo.checked)}
                checkedKeys={this.props.value}
                treeData={this.state.data}
                defaultExpandAll
                checkStrictly
            />
        );
    }
}
