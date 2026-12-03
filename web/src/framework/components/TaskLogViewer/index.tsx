import React from "react";
import { LazyLog, ScrollFollow } from "@melloware/react-logviewer";
import { UrlUtils } from "../../utils";

export type TaskLogTransport = "http" | "ws" | "auto";

export interface TaskLogViewerProps {
    logId?: string;
    transport?: TaskLogTransport;
    logKey?: string;
    url?: string;
    wsUrl?: string;
    running?: boolean;
    pollInterval?: number;
    height?: number;
    autoFollow?: boolean;
    emptyText?: React.ReactNode;
    onEnd?: () => void;
    className?: string;
    style?: React.CSSProperties;
}

export class TaskLogViewer extends React.Component<TaskLogViewerProps> {
    static defaultProps = {
        transport: "http" as TaskLogTransport,
        autoFollow: true,
    };

    private resolveMode(): "http" | "ws" {
        const { transport = "http", running } = this.props;
        if (transport === "http") return "http";
        if (transport === "ws") return "ws";
        if (running && this.buildWsUrl()) return "ws";
        return "http";
    }

    private buildWsUrl(): string | null {
        const { wsUrl } = this.props;
        if (!wsUrl) return null;
        let url = wsUrl;
        if (!url.startsWith("ws://") && !url.startsWith("wss://") && !url.startsWith("http://") && !url.startsWith("https://")) {
            url = UrlUtils.getWebsocketBaseUrl() + UrlUtils.contextPath(url);
        } else if (url.startsWith("http://")) {
            url = "ws://" + url.substring(7);
        } else if (url.startsWith("https://")) {
            url = "wss://" + url.substring(8);
        }
        return url;
    }

    private getHttpUrl(): string | null {
        const { url, logKey, logId } = this.props;
        if (url) return url;
        const resolvedLogKey = logKey || (logId ? "task/" + logId : undefined);
        if (!resolvedLogKey) return null;
        return UrlUtils.contextPath("/admin/sys/log/raw/" + resolvedLogKey);
    }

    render() {
        const { height = 500, running, onEnd, className, style, autoFollow = true } = this.props;
        const mode = this.resolveMode();
        const isWs = mode === "ws";
        const url = isWs ? this.buildWsUrl() : this.getHttpUrl();
        const follow = autoFollow && !!running;

        if (!url) {
            return <div className={className} style={{ height, ...style }} />;
        }

        const key = `${mode}:${url}`;

        return (
            <div className={className} style={{ height, ...style }}>
                <ScrollFollow startFollowing={follow} render={({ follow: following, onScroll }: { follow: boolean; onScroll: () => void }) => (
                    <LazyLog
                        key={key}
                        url={url}
                        height={height}
                        follow={following}
                        enableSearch
                        selectableLines
                        extraLines={1}
                        fetchOptions={isWs ? undefined : { credentials: "include" }}
                        websocket={isWs}
                        websocketOptions={isWs ? { onClose: onEnd } : undefined}
                        onScroll={onScroll}
                    />
                )} />
            </div>
        );
    }
}

export default TaskLogViewer;
