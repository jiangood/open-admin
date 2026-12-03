import { Cascader, Spin } from 'antd';
import React from 'react';
import { TreeUtils } from '../../utils';
import { BaseRemoteSelect } from '../BaseRemoteSelect';

export class FieldRemoteTreeCascader extends BaseRemoteSelect {
    getLoadParams() {
        return undefined;
    }

    render() {
        const { data, loading } = this.state;
        if (loading) return <Spin />;

        const { value, onChange, ...rest } = this.props;

        let arr = [];
        if (value != null) {
            arr = TreeUtils.getKeyList(data, value);
        }

        return (
            <Cascader
                options={data}
                onChange={(arr) => {
                    onChange?.(arr[arr.length - 1]);
                }}
                value={arr}
                fieldNames={{ label: 'title', value: 'key' }}
                {...rest}
            />
        );
    }
}
