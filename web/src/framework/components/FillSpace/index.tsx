import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

const DEFAULT_MIN_HEIGHT = 360;

export interface FillSpaceSize {
    height: number;
    width: number;
}

export interface FillSpaceProps extends Omit<React.HTMLAttributes<HTMLDivElement>, "children"> {
    minHeight?: number;
    offset?: number;
    children?: React.ReactNode | ((size: FillSpaceSize) => React.ReactNode);
}

function findScrollParent(el: HTMLElement): HTMLElement | null {
    let node = el.parentElement;
    while (node && node !== document.body && node !== document.documentElement) {
        const overflowY = window.getComputedStyle(node).overflowY;
        if (overflowY === "auto" || overflowY === "scroll") {
            return node;
        }
        node = node.parentElement;
    }
    return null;
}

function getInsetBelow(el: HTMLElement, container: HTMLElement | null): number {
    let inset = 0;
    let node = el.parentElement;
    while (node && node !== container && node !== document.body && node !== document.documentElement) {
        const style = window.getComputedStyle(node);
        inset += (parseFloat(style.paddingBottom) || 0)
            + (parseFloat(style.borderBottomWidth) || 0)
            + (parseFloat(style.marginBottom) || 0);
        node = node.parentElement;
    }
    return inset;
}

function measureSize(el: HTMLElement, minHeight: number, offset: number): FillSpaceSize | null {
    if (!el.getClientRects().length) {
        return null;
    }

    const elRect = el.getBoundingClientRect();
    const container = findScrollParent(el);
    let available: number;

    if (container) {
        const containerRect = container.getBoundingClientRect();
        const containerStyle = window.getComputedStyle(container);
        const top = elRect.top - containerRect.top
            - (parseFloat(containerStyle.borderTopWidth) || 0)
            + (container.scrollTop || 0);
        available = container.clientHeight - top
            - (parseFloat(containerStyle.paddingBottom) || 0)
            - getInsetBelow(el, container);
    } else {
        available = (window.innerHeight || 0) - elRect.top - getInsetBelow(el, null);
    }

    return {
        height: Math.max(minHeight, Math.floor(available - offset)),
        width: el.clientWidth,
    };
}

export const FillSpace: React.FC<FillSpaceProps> = ({
    minHeight = DEFAULT_MIN_HEIGHT,
    offset = 0,
    children,
    style,
    ...rest
}) => {
    const elRef = useRef<HTMLDivElement>(null);
    const [size, setSize] = useState<FillSpaceSize>({ height: minHeight, width: 0 });

    const measure = useCallback(() => {
        const el = elRef.current;
        if (!el) {
            return;
        }
        const next = measureSize(el, minHeight, offset);
        if (!next) {
            return;
        }
        setSize((prev) => {
            if (Math.abs(next.height - prev.height) <= 1 && Math.abs(next.width - prev.width) <= 1) {
                return prev;
            }
            return next;
        });
    }, [minHeight, offset]);

    useLayoutEffect(() => {
        measure();
    });

    useEffect(() => {
        window.addEventListener("resize", measure);
        const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
        if (observer) {
            const el = elRef.current;
            const container = el ? findScrollParent(el) : null;
            if (container) {
                // border-box：页面出现 / 消失竖向滚动条时容器的外框尺寸不变，不会触发，避免测量环路
                observer.observe(container, { box: "border-box" });
            }
            if (el) {
                observer.observe(el);
            }
        }
        return () => {
            window.removeEventListener("resize", measure);
            observer?.disconnect();
        };
    }, [measure]);

    return (
        <div
            {...rest}
            ref={elRef}
            style={{ width: "100%", boxSizing: "border-box", minHeight: size.height, ...style }}
        >
            {typeof children === "function" ? children(size) : children}
        </div>
    );
};

export default FillSpace;
