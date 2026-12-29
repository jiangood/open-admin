import * as React from 'react';
import {PageFrameContext} from './pageFrameContext';

function usePageVisibilityCallback(callback: (() => void) | undefined, triggerOnShow: boolean): void {
    const show = React.useContext(PageFrameContext);
    const callbackRef = React.useRef(callback);
    const wasShownRef = React.useRef(false);

    React.useEffect(() => {
        callbackRef.current = callback;
    });

    React.useEffect(() => {
        const wasShown = wasShownRef.current;
        if (triggerOnShow ? (show && !wasShown) : (!show && wasShown)) {
            callbackRef.current?.();
        }
        wasShownRef.current = show;
    }, [show, triggerOnShow]);
}

export function useDidShow(callback?: () => void): void {
    usePageVisibilityCallback(callback, true);
}

export function useDidHide(callback?: () => void): void {
    usePageVisibilityCallback(callback, false);
}
