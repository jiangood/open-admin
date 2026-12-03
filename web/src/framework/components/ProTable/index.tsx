import React from "react";
import {Button, Empty, Form, Table} from 'antd';
import type {FormInstance, TableProps} from 'antd';

import {StringUtils, type AjaxBody} from "../../utils";

import './index.less'

export interface ProTableActionRef {
    reload: () => void;
    clearSelection: () => void;
}

export interface ProTableRequestResult<T = unknown> {
    content: T[];
    totalElements: number | string;
    size: number;
    extData?: {
        summary?: React.ReactNode;
        [key: string]: unknown;
    };
}

export type ProTableToolBarRender<T = unknown> = (
    params: Record<string, unknown>,
    selection: {
        selectedRows: T[];
        selectedRowKeys: React.Key[];
    }
) => React.ReactNode;

export interface ProTableProps<T = unknown> {
    request: (params: Record<string, unknown>) => Promise<AjaxBody<ProTableRequestResult<T>>>;
    columns: TableProps<T>['columns'];
    actionRef?: React.RefObject<ProTableActionRef | undefined>;
    formRef?: React.RefObject<FormInstance | undefined>;
    toolBarRender?: ProTableToolBarRender<T>;
    toolBarRightRender?: ProTableToolBarRender<T>;
    rowKey?: string;
    rowSelection?: boolean | {
        type?: 'checkbox' | 'radio';
        onChange?: (selectedRowKeys: React.Key[], selectedRows: T[]) => void;
    };
    defaultPageSize?: number;
    defaultParams?: Record<string, unknown>;
    searchFormCols?: number;
    searchInline?: boolean;
    searchFormRender?: () => React.ReactNode;
    scrollX?: number | true | string;
    scrollY?: number | string;
    bordered?: boolean;
    treeMode?: boolean;
    emptyText?: React.ReactNode;
}

interface ProTableState<T = unknown> {
    selectedRowKeys: React.Key[];
    selectedRows: T[];
    tableSize: 'small' | 'middle' | 'large';
    loading: boolean;
    params: Record<string, unknown>;
    dataSource: T[];
    total: number;
    current: number;
    pageSize: number;
    sorter: {
        field?: string;
        order?: 'ascend' | 'descend' | null;
    };
    extData: {
        summary?: React.ReactNode;
        [key: string]: unknown;
    };
    scrollY: number | string | null;
}

export class ProTable<T = unknown> extends React.Component<ProTableProps<T>, ProTableState<T>> {
    state: ProTableState<T> = {
        selectedRowKeys: [],
        selectedRows: [],

        tableSize: 'small',

        loading: true,
        params: {},
        dataSource: [],

        total: 0,
        current: 1,
        pageSize: 10,

        sorter: {
            field: undefined,
            order: undefined,
        },

        extData: {
            summary: null,
        },

        scrollY: null
    }

    id: string;
    formRef: React.RefObject<FormInstance | null> = React.createRef();

    constructor(props: ProTableProps<T>) {
        super(props);
        if (props.defaultPageSize) {
            this.state.pageSize = props.defaultPageSize
        }
        if (props.defaultParams) {
            this.state.params = {...props.defaultParams}
        }
        this.id = StringUtils.random(32)
    }

    componentDidMount() {
        this.loadData()
        if (this.props.actionRef) {
            this.props.actionRef.current = {
                reload: () => this.loadData(),
                clearSelection: () => this.setState({selectedRowKeys: [], selectedRows: []})
            }
        }

        const scrollY = this.props.scrollY;
        if (scrollY) {
            this.setState({scrollY: scrollY})
        }
    }

    loadData = () => {
        const {request, treeMode} = this.props
        const params = {...this.state.params}
        if (!treeMode) {
            params.size = this.state.pageSize
            params.page = this.state.current
        }

        const {sorter} = this.state

        const {field, order} = sorter
        if (field && order) {
            params.sort = field + "," + (order === 'ascend' ? 'asc' : 'desc')
        }

this.setState({loading: true})
        request(params).then((rs: AjaxBody<ProTableRequestResult<T>>) => {
            const {content, totalElements, size, extData} = rs.data;

            this.setState({dataSource: content, total: Number(totalElements), pageSize: size})
            if (extData) {
                this.setState({extData})
            }
            this.updateSelectedRows(content)
            this.setState({loading: false})
        }).catch(() => {
            this.setState({loading: false})
        })
    }

    updateSelectedRows = list => {
        const {rowKey = "id"} = this.props
        const {selectedRows} = this.state
        const rowMap = new Map(list.map(item => [item[rowKey], item]))
        const updated = selectedRows.map(old => rowMap.get(old[rowKey]) || old)

        this.setState({selectedRows: updated})
    };

    render() {
        const {
            toolBarRender,
            toolBarRightRender,
            columns,
            rowSelection,
            rowKey = "id",
            scrollX = 'max-content',
        } = this.props
        // 有筛选条件时区分「无匹配结果」与「暂无数据」，避免业务人员误以为数据丢失
        const hasFilter = Object.keys(this.state.params || {}).length > 0

        const inlineSearch = this.renderInlineSearch()

        return <div className={'oa-pro-table '} id={this.id}>
            {this.renderForm()}
            <div className="pro-table-wrapper">
                {(inlineSearch || toolBarRender || toolBarRightRender) && <div className="pro-table-toolbar">
                    {(inlineSearch || toolBarRender) && <div className={'pro-table-toolbar-left' + (inlineSearch ? ' has-inline-search' : '')}>
                        {inlineSearch}
                        {toolBarRender && this.getToolBarRenderNode(toolBarRender)}
                    </div>}
                    {toolBarRightRender && <div className="pro-table-toolbar-right">
                        {this.getToolBarRenderNode(toolBarRightRender)}
                    </div>}
                </div>}

                <Table
                    loading={this.state.loading}
                    columns={columns}
                    dataSource={this.state.dataSource}
                    rowKey={rowKey}
                    size={this.state.tableSize}
                    rowSelection={this.getRowSelectionProps(rowSelection)}
                    scroll={{x: scrollX, y: this.state.scrollY}}
                    pagination={this.props.treeMode ? false : {
                        showSizeChanger: true,
                        total: this.state.total,
                        pageSize: this.state.pageSize,
                        current: this.state.current,
                        pageSizeOptions: [10, 20, 50, 100],
                        showTotal: (total) => `共 ${total} 条`
                    }}

                    onChange={(pagination, filters, sorter) => {
                        if (this.props.treeMode) {
                            this.setState({sorter}, this.loadData)
                        } else {
                            this.setState({
                                current: pagination.current,
                                pageSize: pagination.pageSize,
                                sorter
                            }, this.loadData)
                        }
                    }}

                    footer={this.state.extData.summary ? () => this.state.extData.summary : null}
                    bordered={this.props.bordered ?? false}
                    locale={{
                        emptyText: <Empty image={Empty.PRESENTED_IMAGE_SIMPLE}
                                           description={hasFilter ? '没有符合条件的数据' : (this.props.emptyText ?? '暂无数据')}/>,
                    }}
                />
            </div>
        </div>
    }

    renderForm = () => {
        if (this.props.searchInline) return
        const searchContent = this.getSearchContent()
        if (!searchContent) return

        return (
            <Form
                className="filter-bar"
                style={{'--oa-filter-cols': this.props.searchFormCols ?? 4} as React.CSSProperties}
                initialValues={this.props.defaultParams}
                onFinish={(values) => this.onSearch(values)}
                ref={this.bindFormRef}
            >
                {searchContent}
                <div className="filter-actions">
                    <Button type='primary' htmlType="submit">查询</Button>
                    <Button onClick={() => {
                        this.formRef.current?.resetFields();
                        this.formRef.current?.submit();
                    }}>重置</Button>
                </div>
            </Form>
        )
    };

    renderInlineSearch = () => {
        if (!this.props.searchInline) return
        const searchContent = this.getSearchContent()
        if (!searchContent) return

        return (
            <Form
                className="pro-table-search-inline"
                initialValues={this.props.defaultParams}
                onFinish={(values) => this.onSearch(values)}
                onValuesChange={(changedValues) => {
                    // 条件被清空（allowClear 等）后自动回到无筛选状态，否则用户还要再按一次回车
                    const cleared = Object.values(changedValues).some(v => v == null || v === '' || (Array.isArray(v) && v.length === 0))
                    if (cleared) this.formRef.current?.submit()
                }}
                ref={this.bindFormRef}
            >
                {searchContent}
                <Button className="pro-table-search-submit" htmlType="submit" tabIndex={-1} aria-hidden/>
            </Form>
        )
    };

    getSearchContent = () => {
        if (this.props.children) {
            throw new Error('[ProTable] children 已废弃，请使用 searchFormRender prop 替代')
        }
        return this.props.searchFormRender?.()
    }

    bindFormRef = (instance: FormInstance | null) => {
        this.formRef.current = instance;
        if (this.props.formRef) this.props.formRef.current = instance;
    }

    getToolBarRenderNode(toolBarRender: ProTableToolBarRender<T>) {
        if (!toolBarRender) {
            return
        }
        const {selectedRows, selectedRowKeys, params} = this.state;
        return toolBarRender(params, {
            selectedRows: selectedRows,
            selectedRowKeys: selectedRowKeys,
        });
    }

    getRowSelectionProps = (rowSelection: ProTableProps<T>['rowSelection']) => {
        if (rowSelection == null || rowSelection === false) {
            return null
        }
        if (rowSelection === true) {
            rowSelection = {}
        }
        const {type, onChange: inputOnChange} = rowSelection

        return {
            type,
            onChange: (selectedRowKeys, selectedRows) => {
                this.setState({selectedRowKeys, selectedRows})
                if (inputOnChange) {
                    inputOnChange(selectedRowKeys, selectedRows)
                }
            },
            selectedRowKeys: this.state.selectedRowKeys
        };
    };

    onSearch = (values: Record<string, unknown>) => {
        this.setState({params: values, current: 1, sorter: {}}, this.loadData)
    }

    changeFormValues = (values: Record<string, unknown>) => {
        if (this.formRef.current) {
            this.formRef.current.resetFields()
            this.formRef.current.setFieldsValue(values)
            this.formRef.current.submit()
        }
    }
}

