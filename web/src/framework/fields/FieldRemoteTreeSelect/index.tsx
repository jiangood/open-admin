import { Spin, TreeSelect } from 'antd';
import React from 'react';
import { StringUtils } from '../../utils';
import { BaseRemoteSelect } from '../BaseRemoteSelect';

export class FieldRemoteTreeSelect extends BaseRemoteSelect {
    static readonly defaultProps = {
        treeDefaultExpandAll: true,
    };

    getLoadParams() {
        return undefined;
    }

    render() {
        const { value, onChange, treeDefaultExpandAll, style, ...rest } = this.props;
        const { data, loading } = this.state;

        if (loading) return <Spin />;

        return (
            <TreeSelect
                {...rest}
                style={{ width: '100%', ...style }}
                allowClear
                styles={{ popup: { root: { maxHeight: 400, overflow: 'auto' } } }}
                treeData={data}
                showCheckedStrategy={TreeSelect.SHOW_ALL}
                value={value || undefined}
                onChange={onChange}
                showSearch={{ filterTreeNode: (inputValue, treeNode) =>
                    StringUtils.contains(treeNode.title, inputValue)
                }}
                treeLine={{ showLeafIcon: true }}
                treeDefaultExpandAll={treeDefaultExpandAll}
            />
        );
    }
}
