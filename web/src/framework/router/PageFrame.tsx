import React, {useCallback} from 'react';
import {Result, Spin} from 'antd';
import {matchRoute} from './matcher';
import {UrlUtils} from '../utils/UrlUtils';
import ErrorBoundary from '../components/ErrorBoundary';
import {PageFrameContext} from './pageFrameContext';

interface PageFrameProps {
    url: string;
    show?: boolean;
}


interface PageInstance {
    onShow?: () => void;
}

export function PageFrame({url, show = true}: PageFrameProps) {
    const qIndex = url.indexOf('?');
    const pathname = qIndex === -1 ? url : url.substring(0, qIndex);
    const search = qIndex === -1 ? '' : url.substring(qIndex);

    const matched = matchRoute(pathname);

    // 页面通过 React.lazy 异步挂载，ref 会晚于 PageFrame 自身挂载。
    // 依赖 show 使 ref 在 Tab 激活时重新挂载，从而在实例挂载和切回 Tab 时调用 onShow()。
    const setComponentRef = useCallback((instance: PageInstance | null) => {
        if (instance && show) {
            instance.onShow?.();
        }
    }, [show]);

    let content;
    if (matched) {
        const {component: Comp, params} = matched;
        const location = {pathname, search, query: UrlUtils.getParams(url)};
        content = <Comp ref={setComponentRef} params={params} location={location}/>;
    } else {
        content = <Result status={404} title='页面不存在！' subTitle={<div>路由地址：{pathname}</div>}/>;
    }

    return (
        <ErrorBoundary>
            <React.Suspense fallback={<div style={{padding: 48, textAlign: 'center'}}><Spin/></div>}>
                <PageFrameContext.Provider value={!!show}>
                    {content}
                </PageFrameContext.Provider>
            </React.Suspense>
        </ErrorBoundary>
    );
}
