import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

/** 可用空间不足时的保底高度：窗口很矮时也不至于只剩一条缝 */
const DEFAULT_MIN_HEIGHT = 360;

export interface FillSpaceSize {
    height: number;
    width: number;
}

export interface FillSpaceProps extends Omit<React.HTMLAttributes<HTMLDivElement>, "children"> {
    /** 可用空间不足时的保底高度，默认 360 */
    minHeight?: number;
    /** 额外扣减的高度，默认 0 */
    offset?: number;
    /** 需要像素尺寸的子组件用渲染函数拿 {height, width} */
    children?: React.ReactNode | ((size: FillSpaceSize) => React.ReactNode);
}

/** 最近的可滚动祖先；没有时返回 null，按视口底部计算 */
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

/**
 * 自身到容器之间各层盒子在下方占掉的 padding / border / margin 之和。
 * 卡片内边距、页签卡边框、页面留白都在这里面，不必逐层手算。
 */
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

/** 测量容器剩余高度；没有布局盒时返回 null（未激活的页签、收起的抽屉） */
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
        // 自身顶部在容器内容坐标里的位置：加上当前滚动量，滚动前后量出来一致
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

/**
 * 填满父级滚动容器的剩余区域（fill the remaining space）：宽度 100%，高度 = 容器可视区的剩余高度。
 *
 * 内容比剩余空间短时正好撑满（不留空白），比剩余空间长时自然增高、由页面统一滚动，
 * 不会产生内层滚动条。需要像素尺寸的子组件（日志、终端、CodeMirror、canvas）用渲染函数
 * 拿 `{height, width}`；只做布局容器，不是页面骨架，一个页面 / 页签里只放一个。
 *
 * 可滚动祖先按 `overflow-y: auto | scroll` 向上查找，可命中 `.oa-page` 与 `.ant-drawer-body`；
 * 找不到时退回视口底部。
 */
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

    // 父级数据刷新、头部卡片变高、页签条换行之后按新布局再量一次；
    // 差值不足 1px 时不会 setState，因此这里不会形成循环。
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
            // 自身：捕捉竖向滚动条出现、侧栏收起等只影响宽度、不会引起父级重渲染的变化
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
