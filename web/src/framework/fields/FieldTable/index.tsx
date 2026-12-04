import {Button, Input, Table} from 'antd'
import React from 'react'
import DeleteOutlined from '@ant-design/icons/DeleteOutlined';
import PlusOutlined from '@ant-design/icons/PlusOutlined';
import type {FieldProps} from '../types';
import './styles.less'

export interface FieldTableColumn {
    title?: React.ReactNode;
    dataIndex?: string;
    width?: number | string;
    render?: (value: unknown, record: Record<string, unknown>, index: number) => React.ReactElement;
    [key: string]: unknown;
}

export interface FieldTableProps extends FieldProps<Record<string, unknown>[]> {
    columns: FieldTableColumn[];
    style?: React.CSSProperties;
}

interface FieldTableState {
    dataSource: Record<string, unknown>[];
}

export class FieldTable extends React.Component<FieldTableProps, FieldTableState> {
    columns: FieldTableColumn[] = [];

    constructor(props: FieldTableProps) {
        super(props);

        this.columns = this.props.columns.map(col => {
            const newCol = { ...col };
            const origRender = newCol.render;

            if (origRender) {
                newCol.render = (v, record, index) => {
                    const cmp = origRender(v, record, index);
                    return React.createElement(cmp.type, {
                        ...cmp.props,
                        value: v,
                        onChange: (e) => {
                            this.onCellChange(index, newCol.dataIndex, e);
                        }
                    });
                };
            } else {
                newCol.render = (v, record, index) => {
                    return <Input value={v} onChange={(e) => this.onCellChange(index, newCol.dataIndex, e)}/>;
                };
            }

            return newCol;
        });

        this.columns.push({
            title: '操作',
            render: (v, record) => {
                return <Button icon={<DeleteOutlined/>} title='删除' size='small' shape={'circle'}
                               onClick={() => this.remove(record)}></Button>;
            }
        });

        this.state = {
            dataSource: this.props.value || []
        };
    }

    state = {
        dataSource: []
    };

    onCellChange = (index: number, dataIndex: string | undefined, e: unknown) => {
        const {dataSource} = this.state;
        const row = dataSource[index];

        let v: unknown = e;
        if (e != null && typeof e === 'object' && 'target' in e) {
            v = (e as {target: {value: unknown}}).target.value;
        }

        const next = [...dataSource];
        next[index] = {...row, [dataIndex as string]: v};
        this.setState({dataSource: next}, this.notifyParent);
    };

    add = () => {
        let {dataSource} = this.state;
        dataSource = [...dataSource, {}];
        this.setState({dataSource}, this.notifyParent);
    };

    remove = (record: Record<string, unknown>) => {
        const {dataSource} = this.state;
        this.setState({dataSource: dataSource.filter(item => item !== record)}, this.notifyParent);
    };

    notifyParent = () => {
        const {dataSource} = this.state;
        this.props.onChange?.(dataSource);
    };

    renderFooter = () => <Button type='dashed'
                                 icon={<PlusOutlined/>}
                                 onClick={this.add}>增加一行
    </Button>;

    render() {
        return <div className='edit-table' style={this.props.style}>
            <Table columns={this.columns}
                   dataSource={this.state.dataSource}
                   size='small'
                   footer={this.renderFooter}
                   pagination={false}
            >

            </Table>

        </div>;
    }
}
