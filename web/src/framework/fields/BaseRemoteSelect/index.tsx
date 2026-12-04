import React from 'react';
import { Spin } from 'antd';
import debounce from 'lodash/debounce';
import { HttpClient } from '../../utils';

interface BaseRemoteSelectState {
    data: Record<string, unknown>[];
    loading: boolean;
}

export interface BaseRemoteSelectProps {
    url?: string;
    value?: unknown;
    debounceTime?: number;
    [key: string]: unknown;
}

export class BaseRemoteSelect<P extends BaseRemoteSelectProps = BaseRemoteSelectProps> extends React.Component<P, BaseRemoteSelectState> {
    private fetchIdRef: number = 0;
    private loadDataDebounce: ReturnType<typeof debounce>;

    static readonly defaultProps = {
        debounceTime: 300,
    };

    constructor(props: P) {
        super(props);
        this.state = {
            data: [],
            loading: false,
        };
        this.loadDataDebounce = debounce(this._loadData, props.debounceTime || 300);
    }

    componentDidMount() {
        if (this.shouldLoadOnMount()) {
            this.loadData();
        }
    }

    componentWillUnmount() {
        this.loadDataDebounce.cancel();
    }

    getUrl(): string | undefined {
        return this.props.url;
    }

    getLoadParams(searchText?: string): Record<string, unknown> {
        return { searchText, selected: this.props.value };
    }

    shouldLoadOnMount(): boolean {
        return true;
    }

    private _loadData = (searchText?: string) => {
        const url = this.getUrl();
        const fetchId = ++this.fetchIdRef;

        this.setState({ loading: true });

        const done = () => {
            if (fetchId === this.fetchIdRef) {
                this.setState({ loading: false });
            }
        };

        HttpClient.get(url, this.getLoadParams(searchText), {autoShowErrorMessage: false}).then((data) => {
            if (fetchId === this.fetchIdRef) {
                this.setState({ data: data.data || [] });
            }
            done();
        }).catch((error) => {
            console.warn('[BaseRemoteSelect] 加载失败:', error);
            if (fetchId === this.fetchIdRef) {
                this.setState({ data: [] });
            }
            done();
        });
    };

    loadData = (searchText?: string) => {
        if (searchText != null) {
            this.loadDataDebounce(searchText);
        } else {
            this._loadData();
        }
    };

    handleSearch = (value: string) => {
        if (value.trim() === '') {
            this.loadData();
            return;
        }
        this.loadData(value.trim());
    };

    getShowSearch(): { filterOption: false; onSearch: (value: string) => void } {
        return {
            filterOption: false,
            onSearch: this.handleSearch,
        };
    }

    getNotFoundContent(): React.ReactNode {
        return this.state.loading ? <Spin size="small" /> : '数据为空';
    }
}
